import argparse
import csv
import hashlib
import json
import os
import subprocess
import sys
import wave
from pathlib import Path
from types import SimpleNamespace

import numpy as np

root = Path(__file__).resolve().parents[2]
kwt = root/"01_核心参考/keyword-transformer-master"
sys.path.insert(0, str(root/"v4.3/py"))
sys.path.insert(0, str(kwt))
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

import tensorflow as tf
import tensorflow_addons as tfa
from kws_streaming.models import models, kws_transformer
from make_vectors43 import emit, pairs
from numeric_model import encode
from precision_metrics import nrmse_from_sums
from streams43 import frame
from mgpr_soc import mgpr_commit, require


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audio(data, item):
    samples = np.zeros(16000, np.float32)
    if item["class_id"] == 0:
        return samples
    with wave.open(str(data/"validation"/item["path"]), "rb") as wav:
        require((wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) == (16000, 1, 2), "PCM format")
        pcm = np.frombuffer(wav.readframes(16000), dtype="<i2")
        samples[:len(pcm)] = pcm.astype(np.float32)/32768.
    return samples


def capture(model, samples, layer):
    feature, = [x for x in model.layers if x.__class__.__name__ == "SpeechFeatures"]
    transformer, = [x for x in model.layers if hasattr(x, "enc_layers")]
    signal = tf.constant(samples[None, :])
    original = model(signal, training=False)
    if isinstance(original, (list, tuple)):
        original = original[0]
    state = transformer.patch_proj(feature(signal))
    state = tf.concat([tf.broadcast_to(transformer.class_emb, [1, 1, 64]), state], axis=1) + transformer.pos_emb
    for i, block in enumerate(transformer.enc_layers):
        require(not block.prenorm, "encoder normalization")
        attn, _ = block.att(state)
        x = block.layernorm1(state + block.dropout1(attn, training=False))
        if i == layer:
            dense = block.ffn.layers[0]
            w, b = dense.get_weights()
            operands = (x.numpy()[0], w, b, dense(x).numpy()[0].astype(np.float64))
        state = block.layernorm2(x + block.dropout2(block.ffn(x), training=False))
    replay = model.layers[-1](state[:, 0])
    require(np.array_equal(original.numpy(), replay.numpy()), "KWT-1 replay")
    return operands


def error(value, ref):
    require(value.shape == ref.shape == (99, 256), "FC1 shape")
    return nrmse_from_sums(np.sum((value-ref)**2), np.sum(ref**2), ref.size)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("mgpr", type=Path)
    p.add_argument("data", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    commit = subprocess.check_output(["git", "-C", args.mgpr, "rev-parse", "HEAD"], text=True).strip()
    require(commit == mgpr_commit, "MGPR version")
    sys.path.insert(0, str(args.mgpr.resolve()/"numeric"))
    from convert import convert
    if not tf.executing_eagerly():
        tf.compat.v1.enable_eager_execution()
    tf.config.threading.set_intra_op_parallelism_threads(4)
    tf.config.threading.set_inter_op_parallelism_threads(2)
    source = kwt/"models_data_v2_12_labels/kwt1"
    evidence = json.loads((root/"analysis/stream72/accuracy.json").read_bytes())
    require(digest(source/"best_weights.data-00000-of-00001") == evidence["weights_data_sha256"], "weights")
    require(digest(source/"best_weights.index") == evidence["weights_index_sha256"], "index")
    flags = json.loads((source/"flags.json").read_bytes())
    flags.update(training=False, batch_size=1, train=0, use_spec_augment=0,
                 use_spec_cutout=0, resample=0., sp_resample=0., volume_resample=0.,
                 time_shift_ms=0., sp_time_shift_ms=0., prenorm=False,
                 approximate_gelu=False, distill_teacher_json="")
    model = kws_transformer.model(SimpleNamespace(**flags))
    status = model.load_weights(str(source/"best_weights"))
    status.assert_existing_objects_matched()
    status.expect_partial()
    require(len(model.weights) == evidence["checkpoint_tensors"], "checkpoint")
    cases = json.loads((root/"v4.3/results/accuracy_provenance.json").read_bytes())
    profiles = json.loads((root/"v4.3/py/profile42.json").read_bytes())["profiles"]
    validation = set((args.data/"validation_list.txt").read_text().splitlines())
    records = []
    require(len(evidence["validation_tasks"]) == 12, "task count")
    for i, task in enumerate(evidence["validation_tasks"]):
        sample = cases[task["sample_id"]]
        require(i == sample["id"] == sample["class_id"] == task["layer"], "sample order")
        require(i == 0 or sample["path"] in validation, "validation split")
        x, weight, bias, target = capture(model, audio(args.data, sample), i)
        path = args.out/"audio"/f"layer{i:02d}"
        path.mkdir(parents=True)
        # Recreate all four Stream72 files before passing the same float operands to MGPR.
        px, pw, pb, _, y = frame(encode(x, 16, 11)[0], encode(weight, 16, 16)[0],
                                 encode(bias, 32, 27)[0], profiles[i])[:5]
        for name, data in (("x", px), ("w", pw), ("b", pb), ("y", pairs(y))):
            check = path/("stream72_"+name+".hex")
            emit(check, data)
            require(digest(check) == task["sha256"][name], (i, name))
        stream_error = error(y.astype(np.float64)/2048., target)
        require(stream_error == task["nrmse"], "Stream72 reference")
        np.savez(path/"fc1.npz", input=x, weight=weight, bias=bias)
        convert(path/"fc1.npz", path, i)
        mgpr_error = error(np.load(path/"output_decoded.npy", allow_pickle=False), target)
        addr = np.loadtxt(path/"addresses.hex", dtype=np.uint32, converters={0: lambda x: int(x, 16)})
        inputs = int(np.count_nonzero(addr < 32768))
        require(len(np.unique(addr)) == len(addr) == int((path/"count.hex").read_text(), 16), "load addresses")
        require(set(addr[addr < 32768]) == set(range(inputs)), "input stream")
        require(set(addr[addr >= 32768]) == set(range(32768, 32768+len(addr)-inputs)), "parameters")
        records.append(dict(layer=i, x_words=inputs, param_words=len(addr)-inputs,
                            mgpr_nrmse=mgpr_error, stream72_nrmse=stream_error))
        print(f"FC1_AUDIO layer={i} words={len(addr)} x={inputs} mgpr={mgpr_error:.6%} stream72={stream_error:.6%}",
              flush=True)
    with (args.out/"audio.csv").open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


if __name__ == "__main__":
    main()
