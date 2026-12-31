import argparse
import json
from pathlib import Path

import numpy as np

from column_scales import REF, decode, load, matrix, parameters, rescale
from qualify import MODEL, forward, load_model, signal, tf
from vectors import ROOT, encode, encode14, require, sha, write_sample
from weights import load_profiles
from precision_metrics import nrmse_from_sums
from rice import codes


def propagate(model, audio, frozen, table):
    feature, = [m for m in model.layers if m.__class__.__name__ == "SpeechFeatures"]
    encoder, = [m for m in model.layers if hasattr(m, "enc_layers")]
    base = encoder.patch_proj(feature(audio))
    state = tf.concat([tf.broadcast_to(encoder.class_emb, [1, 1, 64]), base], axis=1) + encoder.pos_emb
    for i, block in enumerate(encoder.enc_layers):
        attention, _ = block.att(state)
        x = block.layernorm1(state + block.dropout1(attention, training=False))
        w, b, shift = frozen[i]
        qx = codes(encode(x.numpy()[0], 16, 11)[0], shift) << shift
        y, _ = encode14(qx @ w + b)
        value = tf.constant(decode(y, table[i])[None,:,:], dtype=tf.float32)
        for step in block.ffn.layers[1:]:
            value = step(value)
        state = block.layernorm2(x + block.dropout2(value, training=False))
    logits = model.layers[-1](state[:,0]).numpy()
    require(logits.shape == (1,12) and np.isfinite(logits).all(), "classifier")
    return int(np.argmax(logits))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("data", type=Path)
    p.add_argument("vectors", type=Path)
    p.add_argument("dest", type=Path)
    args = p.parse_args()
    records = ROOT/"analysis/stream24/results"
    previous = json.loads((records/"accuracy.json").read_bytes())
    old_cases = json.loads((records/"cases.json").read_bytes())
    inputs = json.loads((REF/"accuracy_provenance.json").read_bytes())
    valid = set((args.data/"validation_list.txt").read_text().splitlines())
    test = set((args.data/"testing_list.txt").read_text().splitlines())
    audio_files = [case["path"] for case in inputs if case["class_id"]]
    require(len(inputs) == 600 and len(set(audio_files)) == len(audio_files) == 550, "input count")
    require(set(audio_files) <= valid-test, "validation split")
    require(sha(MODEL/"best_weights.data-00000-of-00001") == previous["weights_sha256"], "model")
    model = load_model()
    profiles = load_profiles(11)
    table = load(args.vectors/"scales.npy")
    weights = [parameters(i) for i in range(12)]
    frozen = [(*rescale(*weights[i], table[i]), profiles[i]["shifts"][0]) for i in range(12)]
    args.dest.mkdir(parents=True)
    errors, energy = np.zeros(12), np.zeros(12)
    saturated = 0
    cases, tasks = [], []
    for n, case in enumerate(inputs):
        require(case["id"] == n and case["class_id"] == n%12, n)
        signal_in = signal(args.data, case)
        logits, layers = forward(model, signal_in, profiles, False)
        prediction = propagate(model, signal_in, frozen, table)
        require(len(layers) == 12 and int(np.argmax(logits)) == old_cases[n]["floating"], n)
        row = dict(sample=n, truth=case["class_id"], floating=int(np.argmax(logits)),
                   stream24=prediction, nrmse=[])
        folder = args.dest/"rtl"/f"sample{n:03d}"
        folder.mkdir(parents=True)
        transactions = []
        for i, (x,w,b,reference) in enumerate(layers):
            wi,bi = weights[i]
            if n == 0:
                require(np.array_equal(encode(w,16,16)[0], wi) and np.array_equal(encode(b,32,27)[0],bi), i)
            xi = encode(x,16,11)[0]
            payload, y, sat = matrix(xi,wi,bi,profiles[i],table[i])
            wc,bc,sx = frozen[i]
            raw = (codes(xi,sx)<<sx) @ wc + bc
            rounded = np.clip(np.rint(raw / 131072.),-8192,8191)
            require(np.array_equal(y, rounded/(1024.-2.*table[i].astype(np.float64))), (n,i))
            e, s = float(np.sum((reference-y)**2)), float(np.sum(reference**2))
            score = nrmse_from_sums(e,s,reference.size)
            require(score <= .03, (n,i,score))
            row["nrmse"].append(score)
            errors[i] += e
            energy[i] += s
            saturated += int(sat)
            checks = write_sample(folder,i,payload)
            count = int(payload["x"][::1024].sum()+36+payload["w"][::256].sum()+128+256)
            transactions.append(dict(layer=i, words=count, sha256=checks))
            if n == i:
                for key,value in checks.items():
                    require(sha(args.vectors/"audio"/f"layer{i:02d}_{key}.hex") == value, (n,i,key))
                tasks.append(dict(layer=i, sample_id=n, nrmse=score, sha256=checks))
        cases.append(row)
        with (folder/"transactions.json").open("x") as f:
            json.dump(dict(sample_id=n, transactions=transactions),f,indent=2)
            f.write("\n")
        if n == 0 or (n+1)%25 == 0:
            print("COLUMN_INPUTS", n+1, "of", len(inputs), flush=True)
    require(energy.tolist() == previous["reference_squares"] and len(tasks)==12, "float reference")
    pooled = [nrmse_from_sums(d,e,len(inputs)*99*256) for d,e in zip(errors,energy)]
    result = dict(samples=len(inputs), real_wavs=len(audio_files), silence=len(inputs)-len(audio_files),
                  bits=14, fraction=10, words_per_result=11088, weight_bits=11,
                  layer_nrmse=pooled, max_layer_nrmse=max(pooled), error_squares=errors.tolist(),
                  reference_squares=energy.tolist(), saturated=saturated, validation_tasks=tasks,
                  max_single_nrmse=max(max(row["nrmse"]) for row in cases),
                  max_timing_task_nrmse=max(t["nrmse"] for t in tasks),
                  floating_correct=sum(r["floating"]==r["truth"] for r in cases),
                  mixed_correct=sum(r["stream24"]==r["truth"] for r in cases),
                  changed_classes=sum(r["floating"]!=r["stream24"] for r in cases),
                  scales_sha256=sha(args.vectors/"scales.npy"),
                  calibration_sha256=sha(ROOT/"soc/stream24/column_scales.py"),
                  weights_sha256=previous["weights_sha256"], qualification_sha256=sha(Path(__file__)))
    for name, data in (("cases",cases),("accuracy",result)):
        with (args.dest/(name+".json")).open("x") as f:
            json.dump(data,f,indent=2,allow_nan=False)
            f.write("\n")
    print("COLUMN_PASS", result["max_layer_nrmse"], result["max_single_nrmse"], result["mixed_correct"])


if __name__ == "__main__":
    main()
