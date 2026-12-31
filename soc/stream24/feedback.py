import argparse
import json
from pathlib import Path
import subprocess

import numpy as np

from qualify import MODEL, forward, load_model, signal, tf
from vectors import ROOT, from_operands, require, sha, unpack14, write_sample
from weights import load_profiles
from column_scales import decode, load, matrix, parameters, rescale
from numeric_model import encode
from rice import codes


def hardware(rtl, folder, x, dense, layer, profile, table):
    w, b = dense.get_weights()
    if table is None:
        inputs, expected, clipped, _ = from_operands(x.numpy()[0], w, b, profile)
    else:
        xi = encode(x.numpy()[0],16,11)[0]
        wi, bi = encode(w,16,16)[0], encode(b,32,27)[0]
        inputs, expected, clipped = matrix(xi,wi,bi,profile,table[layer])
    folder.mkdir()
    hashes = write_sample(folder, layer, inputs)
    output = folder/"readback.hex"
    log = folder/"sim.log"
    with log.open("x") as stream:
        subprocess.run([rtl/"sim", f"+VEC={folder}", f"+FW={rtl}/fw.hex", f"+FIRST={layer}",
                        "+LAYERS=1", "+MODE=3", "+PERIOD=3", f"+READBACK={output}"],
                       stdout=stream, stderr=subprocess.STDOUT, check=True)
    lines = log.read_text().splitlines()
    require(lines.count("SRAM_EXPORT words=11088") == 1 and
            sum(s.startswith("STREAM_PASS tasks=1 ") for s in lines) == 1, log)
    record, = [s for s in lines if s.startswith("STREAM_TASK ")]
    task = dict(field.split("=") for field in record.split()[1:])
    require(int(task["layer"]) == layer and int(task["writes"]) == 11088 and
            int(task["rows"]) == 5 and int(task["period"]) == 3 and int(task["mode"]) == 3, log)
    words = np.loadtxt(output, dtype="<u4", converters={0:lambda v:int(v,16)})
    observed = unpack14(words)
    require(np.array_equal(words, inputs["y"]), output)
    if table is None:
        require(np.array_equal(observed, expected), output)
        values = observed.astype(np.float32)/1024
    else:
        values = decode(observed,table[layer])
        require(np.array_equal(values, expected), output)
    trace = dict(layer=layer, cycles=int(task["cycles"]), words=int(task["words"]),
                 clipped=int(clipped), readback_sha256=sha(output), expected_sha256=hashes["y"],
                 input_sha256=hashes["x"], log_sha256=sha(log))
    return tf.constant(values[None,:,:], dtype=tf.float32), trace


def recognize(model, audio, projection):
    feature, = [m for m in model.layers if m.__class__.__name__ == "SpeechFeatures"]
    encoder, = [m for m in model.layers if hasattr(m, "enc_layers")]
    embedded = encoder.patch_proj(feature(audio))
    state = tf.concat([tf.broadcast_to(encoder.class_emb, [1, 1, 64]), embedded], axis=1) + encoder.pos_emb
    for layer, block in enumerate(encoder.enc_layers):
        require(not block.prenorm, "expected PostNorm")
        attn, _ = block.att(state)
        x = block.layernorm1(state + block.dropout1(attn, training=False))
        y = projection(x, block.ffn.layers[0], layer)
        for step in block.ffn.layers[1:]:
            y = step(y)
        state = block.layernorm2(x + block.dropout2(y, training=False))
    logits = model.layers[-1](state[:, 0]).numpy()
    require(logits.shape == (1,12) and np.isfinite(logits).all(), "inference")
    return logits


def run_sample(model, audio, profiles, rtl, folder, table):
    folder.mkdir()
    tasks = []

    def device(x, dense, i):
        y, task = hardware(rtl, folder/f"layer{i:02d}",x,dense,i,profiles[i],table)
        tasks.append(task)
        return y

    def scaled(x, dense, i):
        w,b = rescale(*parameters(i),table[i])
        sx = profiles[i]["shifts"][0]
        qx = codes(encode(x.numpy()[0],16,11)[0],sx)<<sx
        qy = np.clip(np.rint((qx @ w+b)/131072.),-8192,8191)
        return tf.constant(decode(qy,table[i])[None,:,:], dtype=tf.float32)

    if table is None:
        reference, _ = forward(model, audio, profiles, True)
    else:
        reference = recognize(model, audio, scaled)
    result = recognize(model, audio, device)
    require(len(tasks)==12 and np.array_equal(result,reference), "software and RTL feedback differ")
    return result, reference, tasks


def main():
    p = argparse.ArgumentParser()
    p.add_argument("rtl", type=Path)
    p.add_argument("data", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--scales", type=Path)
    args = p.parse_args()
    rtl, data, out = args.rtl.resolve(strict=True), args.data.resolve(strict=True), args.out.resolve()
    records = ROOT/"analysis/stream24/results"
    ppa = json.loads((records/"ppa.json").read_bytes())
    require(sha(rtl/"stream.bin") == ppa["firmware_sha256"] and sha(rtl/"fw.hex") == ppa["hex_sha256"],
            "Stream24 firmware mismatch")
    samples = json.loads((ROOT/"reference/accuracy_provenance.json").read_bytes())[:12]
    previous = json.loads((records/"cases.json").read_bytes())[:12]
    valid = set((data/"validation_list.txt").read_text().splitlines())
    test = set((data/"testing_list.txt").read_text().splitlines())
    labels = (MODEL/"labels.txt").read_text().splitlines()
    require(len(labels) == len(samples) == 12, "class count")
    model = load_model()
    profiles = load_profiles(11)
    table = load(args.scales) if args.scales else None
    out.mkdir(parents=True, exist_ok=False)
    cases = []
    for n, entry in enumerate(samples):
        require(entry["id"] == entry["class_id"] == n and entry["label"] == labels[n], n)
        if n:
            require(entry["path"] in valid-test, "audio split")
        audio = signal(data, entry)
        logits, mixed, tasks = run_sample(model, audio, profiles, rtl, out/f"sample{n:02d}", table)
        idx = int(logits.argmax())
        if table is None:
            require(idx == previous[n]["stream24"], "prediction changed")
        probability = float(tf.nn.softmax(logits).numpy()[0,idx])
        cases.append(dict(sample=n, truth=labels[n], prediction=labels[idx], probability=probability,
                          logits=logits[0].tolist(), software_logits=mixed[0].tolist(), tasks=tasks))
        print("FEEDBACK", n, labels[n], labels[idx], probability, flush=True)
    result = dict(firmware_sha256=sha(rtl/"stream.bin"), binary_sha256=sha(rtl/"sim"),
                  checkpoint_sha256=sha(MODEL/"best_weights.data-00000-of-00001"), labels=labels,
                  samples=cases, matched_words=len(cases)*12*11088, matched_values=len(cases)*12*99*256)
    if args.scales:
        result["scales_sha256"] = sha(args.scales)
    with (out/"feedback.json").open("x") as f:
        json.dump(result, f, indent=2, allow_nan=False)
        f.write("\n")
    print("FEEDBACK_PASS", len(cases), result["matched_values"])


if __name__ == "__main__":
    main()
