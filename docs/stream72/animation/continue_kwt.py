import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
import wave

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
REF = ROOT / "reference"
MODEL = REF / "kwt/models_data_v2_12_labels/kwt1"
sys.path.insert(0, str(REF / "py"))
sys.path.insert(0, str(REF / "kwt"))
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "2"
import tensorflow as tf
import tensorflow_addons as tfa
from kws_streaming.models import models, kws_transformer
from numeric_model import encode
from streams43 import frame
from vector_io import emit, pairs


def check(ok, what):
    if not ok:
        raise ValueError(what)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audio_input(folder):
    sample = json.loads((REF / "accuracy_provenance.json").read_bytes())[2]
    check(sample["id"] == 2 and sample["label"] == "yes", "sample ID")
    key = sample["path"]
    check(key in (folder / "validation_list.txt").read_text().splitlines(), "validation split")
    check(key not in (folder / "testing_list.txt").read_text().splitlines(), "test split")
    with wave.open(str(folder / "validation" / key), "rb") as f:
        check((f.getnchannels(), f.getframerate(), f.getsampwidth()) == (1, 16000, 2), "PCM")
        pcm = np.frombuffer(f.readframes(16000), dtype="<i2")
    signal = np.zeros(16000, np.float32)
    signal[:len(pcm)] = pcm.astype(np.float32) / 32768.
    return signal


def check_parameters(model):
    # Match variables by their semantic checkpoint paths, including both FFN projections.
    reader = tf.train.load_checkpoint(str(MODEL/"best_weights"))
    enc, = [m for m in model.layers if hasattr(m,"enc_layers")]
    visited = set()

    def verify(name, var):
        stored = reader.get_tensor(name+"/.ATTRIBUTES/VARIABLE_VALUE")
        check(np.isfinite(stored).all() and np.array_equal(stored, var.numpy()), name)
        visited.add(id(var))

    def dense(name, layer):
        verify(name+"/kernel", layer.kernel)
        if layer.use_bias:
            verify(name+"/bias", layer.bias)

    base = "layer_with_weights-0"
    verify(base+"/pos_emb", enc.pos_emb)
    verify(base+"/class_emb", enc.class_emb)
    dense(base+"/patch_proj", enc.patch_proj)
    for i, layer in enumerate(enc.enc_layers):
        prefix = f"{base}/enc_layers/{i}"
        for name in ("query_dense","key_dense","value_dense","combine_heads"):
            dense(prefix+"/att/"+name, getattr(layer.att,name))
        for j in range(2):
            dense(f"{prefix}/ffn/layer_with_weights-{j}", layer.ffn.layers[2*j])
        for name in ("layernorm1","layernorm2"):
            for param in ("gamma","beta"):
                verify(f"{prefix}/{name}/{param}", getattr(getattr(layer,name),param))
    dense("layer_with_weights-1/layer_with_weights-0",model.layers[-1].layers[0])
    check(visited == {id(v) for v in model.weights} and len(visited)==162,"weight coverage")
    print("CHECKPOINT_PASS",len(visited),flush=True)


def load_model():
    if not tf.executing_eagerly():
        tf.compat.v1.enable_eager_execution()
    tf.config.threading.set_intra_op_parallelism_threads(4)
    tf.config.threading.set_inter_op_parallelism_threads(2)
    flags = json.loads((MODEL / "flags.json").read_bytes())
    check(not flags["return_softmax"] and flags["num_layers"] == 12, "model configuration")
    flags.update(training=False, train=0, batch_size=1, use_spec_augment=0, use_spec_cutout=0,
                 resample=0., sp_resample=0., volume_resample=0., time_shift_ms=0.,
                 sp_time_shift_ms=0., prenorm=False, approximate_gelu=False, distill_teacher_json="")
    model = kws_transformer.model(SimpleNamespace(**flags))
    status = model.load_weights(str(MODEL / "best_weights"))
    status.assert_existing_objects_matched()
    status.expect_partial()
    check_parameters(model)
    return model


def transactions(x, block, profile):
    w, b = block.ffn.layers[0].get_weights()
    xi = encode(x.numpy()[0], 16, 11)[0]
    wi = encode(w, 16, 16)[0]
    bi = encode(b, 32, 27)[0]
    result = frame(xi, wi, bi, profile)
    return dict(x=result[0], w=result[1], b=result[2], y=pairs(result[4]))


def read_sram(stem, expected, layer):
    with stem.with_suffix(".csv").open(newline="") as f:
        row, = list(csv.DictReader(f))
    stats = {k: int(v) for k, v in row.items()}
    check(stats["layer"] == layer and stats["writes"] == 12672, "readback length")
    check(stats["loads"] == stats["reads"] and
          0 < stats["dispatch"] < stats["first_read"] < stats["load_end"] < stats["cycles"], "timing")
    path = stem.with_suffix(".hex")
    words = np.loadtxt(path, dtype="<u4", converters={0: lambda text: int(text, 16)})
    check(np.array_equal(words, expected), "SRAM data differs from the integer reference")
    stats["sram_sha256"] = digest(path)
    # Even column in the low half, odd column in the high half.
    values = words.view("<i2").reshape(1, 99, 256).astype(np.float32) / 2048.
    return tf.constant(values), stats


def rtl_step(run, folder, layer, payload):
    folder.mkdir(parents=True, exist_ok=False)
    for name, value in payload.items():
        emit(folder / f"layer{layer:02d}_{name}.hex", value)
    output = folder / "readback"
    with (folder / "sim.log").open("w") as f:
        subprocess.run([run / "run", f"+VEC={folder}", f"+FW={run}/fw.hex", "+MODE=3", "+PERIOD=5",
                        f"+FIRST={layer}", "+LAYERS=1", f"+READBACK={output}"],
                       stdout=f, stderr=subprocess.STDOUT, check=True)
    check("STREAM_PASS tasks=1" in (folder / "sim.log").read_text(), "RTL completion")
    result, summary = read_sram(output, payload["y"], layer)
    summary["input_sha256"] = digest(folder / f"layer{layer:02d}_x.hex")
    return result, summary


def infer(model, audio, run, out, mode, visual):
    feature, = [m for m in model.layers if m.__class__.__name__ == "SpeechFeatures"]
    encoder, = [m for m in model.layers if hasattr(m, "enc_layers")]
    head = model.layers[-1]
    profiles = json.loads((REF / "py/profile42.json").read_bytes())["profiles"]
    features = feature(audio)
    check(tuple(features.shape) == (1, 98, 40), "feature map")
    state = tf.concat([tf.broadcast_to(encoder.class_emb, [1,1,64]),
                       encoder.patch_proj(features)], axis=1) + encoder.pos_emb
    tasks = []
    tokens = [state.numpy()[0,0]]
    for layer, block in enumerate(encoder.enc_layers):
        check(not block.prenorm and len(block.ffn.layers)==3, "unexpected encoder block")
        attention, _ = block.att(state)
        x = block.layernorm1(state + block.dropout1(attention, training=False))
        if mode=="all" or (mode=="one" and layer==2):
            payload = transactions(x, block, profiles[layer])
            if mode=="one":
                y, timing = read_sram(run / "layer02", payload["y"], layer)
                with np.load(HERE / "trace.npz", allow_pickle=False) as trace:
                    check(np.array_equal(y.numpy()[0]*2048, trace["y"]), "trace and SRAM")
                    check(timing["cycles"]==trace["store"][-1,0]==44971, "timing reference")
            else:
                y, timing = rtl_step(run, out / f"fc1_{layer:02d}", layer, payload)
            tasks.append(timing)
            print("SRAM",mode,layer,timing["cycles"],timing["sram_sha256"][:12],flush=True)
        else:
            y = block.ffn.layers[0](x)
        activation = block.ffn.layers[1](y)
        projected = block.ffn.layers[2](activation)
        residual = x + block.dropout2(projected, training=False)
        state = block.layernorm2(residual)
        tokens.append(state.numpy()[0,0])
        if mode=="one" and layer==2:
            for name, value in (("features",features),("x",x),("gelu",activation),
                                ("fc2",projected),("residual",residual),("hidden",state)):
                visual[name] = value.numpy()[0]
            visual["fc2_kernel"],visual["fc2_bias"] = block.ffn.layers[2].get_weights()
            visual["gamma"],visual["beta"] = block.layernorm2.get_weights()
            visual["epsilon"] = np.asarray(block.layernorm2.epsilon,dtype=np.float64)
    scores = head(state[:,0]).numpy()[0]
    check(np.isfinite(scores).all() and scores.shape==(12,), "classification")
    if mode=="one":
        visual["cls"] = np.stack(tokens)
        kernel, bias = head.layers[0].get_weights()
        visual["head_kernel"], visual["head_bias"] = kernel, bias
    return scores, tasks


def main():
    p=argparse.ArgumentParser(description="Continue KWT-1 classification from simulated SRAM.")
    p.add_argument("data",type=Path)
    p.add_argument("simulator",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--all-layers",action="store_true")
    a=p.parse_args()
    out=a.output.resolve()
    out.mkdir(parents=True,exist_ok=False)
    run=a.simulator.resolve(strict=True)
    proof=json.loads((ROOT/"analysis/stream72/accuracy.json").read_bytes())
    check(digest(MODEL/"best_weights.index")==proof["weights_index_sha256"],"checkpoint index")
    check(digest(MODEL/"best_weights.data-00000-of-00001")==proof["weights_data_sha256"],"checkpoint data")
    check(digest(run/"layer02.hex")==proof["validation_tasks"][2]["sha256"]["y"],"pinned layer 2")
    labels=(MODEL/"labels.txt").read_text().splitlines()
    samples=audio_input(a.data)
    model=load_model()
    audio=tf.constant(samples[None,:])
    native=model(audio,training=False)
    if isinstance(native,(tuple,list)):
        native=native[0]
    fp, _ = infer(model,audio,run,out,"float",{})
    check(np.array_equal(native.numpy()[0], fp),"native KWT-1 differs from block-by-block replay")
    # Only a downsampled envelope is used for display.
    visual={"envelope":np.abs(samples.reshape(320,50)).max(axis=1)}
    report={"sample_id":2,"input_label":"yes","classes":labels,"firmware_sha256":digest(run/"stream.bin"),
            "trace_sha256":digest(HERE/"trace.npz"),"runs":{}}
    paths=["float","one"]+(["all"] if a.all_layers else [])
    for key in paths:
        scores,tasks=(fp,[]) if key=="float" else infer(model,audio,run,out,key,visual)
        order=np.argsort(-scores)
        probabilities=tf.nn.softmax(scores).numpy()
        report["runs"][key]={"logits":scores.tolist(),"softmax":probabilities.tolist(),
            "prediction":labels[int(order[0])],"tasks":tasks,
            "max_abs_logit_difference":float(np.max(np.abs(scores-fp)))}
        print("KEYWORD",key,[(labels[int(i)],float(scores[i]),float(probabilities[i]))
                             for i in order[:3]],flush=True)
        (out/"recognition.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
        if key=="one":
            np.savez_compressed(out/"recognition.npz",**visual)


if __name__=="__main__":
    main()
