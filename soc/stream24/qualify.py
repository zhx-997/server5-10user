import argparse
import json
from pathlib import Path
import sys
import wave

import numpy as np

from vectors import ROOT, encode14, from_operands, require, sha, write_sample
from weights import load_profiles
from numeric_model import encode
from precision_metrics import nrmse_from_sums
from rice import math_layer

sys.path.insert(0, str(ROOT / "docs/stream72/animation"))
from continue_kwt import MODEL, load_model, tf


def signal(data, sample):
    audio = np.zeros(16000, dtype=np.float32)
    if sample["class_id"] != 0:
        with wave.open(str(data / "validation" / sample["path"]), "rb") as wav:
            require((wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) ==
                    (16000, 1, 2), "validation WAV")
            pcm = np.frombuffer(wav.readframes(16000), dtype="<i2")
        audio[:len(pcm)] = pcm.astype(np.float32)/32768.
    return tf.constant(audio[None, :])


def forward(model, audio, profiles, quantized):
    feature, = [layer for layer in model.layers if layer.__class__.__name__ == "SpeechFeatures"]
    transformer, = [layer for layer in model.layers if hasattr(layer, "enc_layers")]
    embedded = transformer.patch_proj(feature(audio))
    state = tf.concat([tf.broadcast_to(transformer.class_emb, [1, 1, 64]), embedded], axis=1)
    state = state + transformer.pos_emb
    matrices = []
    for i, block in enumerate(transformer.enc_layers):
        require(not block.prenorm, "PostNorm")
        attn, _ = block.att(state)
        x = block.layernorm1(state + block.dropout1(attn, training=False))
        dense = block.ffn.layers[0]
        w, b = dense.get_weights()
        inputs = x.numpy()[0]
        if quantized:
            # Closed-loop software check. Errors propagate through all 12 layers.
            args = (encode(inputs, 16, 11)[0], encode(w, 16, 16)[0], encode(b, 32, 27)[0])
            acc = math_layer(*args, *profiles[i]["shifts"])[2]
            y, _ = encode14(acc)
            projection = tf.constant((y.astype(np.float32)/1024.)[None, :, :])
            for step in block.ffn.layers[1:]:
                projection = step(projection)
        else:
            matrices.append((inputs, w, b, dense(x).numpy()[0].astype(np.float64)))
            projection = block.ffn(x)
        state = block.layernorm2(x + block.dropout2(projection, training=False))
    logits = model.layers[-1](state[:, 0]).numpy()
    require(np.isfinite(logits).all(), "nonfinite classifier")
    return logits, matrices


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--export-rtl", action="store_true")
    parser.add_argument("--weight-bits", type=int, choices=(11,12))
    args = parser.parse_args()
    ref = ROOT / "reference"
    old = json.loads((ROOT / "analysis/stream72/accuracy.json").read_bytes())
    profiles_path = ref / "py/profile42.json"
    profiles = load_profiles(args.weight_bits)
    cases = json.loads((ref / "accuracy_provenance.json").read_bytes())
    require(len(cases) == 600 and sha(profiles_path) == old["profile_sha256"], "frozen configuration")
    require(sha(MODEL / "best_weights.data-00000-of-00001") == old["weights_data_sha256"], "weights")
    validation = set((args.data / "validation_list.txt").read_text().splitlines())
    test = set((args.data / "testing_list.txt").read_text().splitlines())
    files = [r["path"] for r in cases if r["class_id"] != 0]
    require(len(files) == len(set(files)) == 550 and set(files) <= validation and
            not set(files).intersection(test), "sample split")
    model = load_model()
    target = args.out / "tasks"
    target.mkdir(parents=True, exist_ok=False)
    errors, energies, worst, saturated = [np.zeros(12) for _ in range(4)]
    predictions, tasks = [], []
    for n, case in enumerate(cases):
        require(case["id"] == n and case["class_id"] == n % 12, "class order")
        audio = signal(args.data, case)
        expected = model(audio, training=False)
        if isinstance(expected, (tuple, list)):
            expected = expected[0]
        fp, layers = forward(model, audio, profiles, False)
        require(len(layers) == 12 and np.array_equal(expected.numpy(), fp), "KWT float replay")
        q, _ = forward(model, audio, profiles, True)
        row = dict(sample=n, truth=n % 12, floating=int(np.argmax(fp)), stream24=int(np.argmax(q)),
                   nrmse=[])
        predictions.append(row)
        if args.export_rtl:
            folder = args.out / "rtl" / f"sample{n:03d}"
            folder.mkdir(parents=True)
            transactions = []
        for i, (x, w, b, reference) in enumerate(layers):
            payload, y, sat, _ = from_operands(x, w, b, profiles[i])
            energy = float(np.sum(reference**2))
            error = float(np.sum((y/1024.-reference)**2))
            score = nrmse_from_sums(error, energy, reference.size)
            require(score <= 0.03, (n, i, score))
            errors[i] += error
            energies[i] += energy
            worst[i] = max(worst[i], score)
            saturated[i] += sat
            row["nrmse"].append(score)
            if n == i:
                digests = write_sample(target, i, payload)
                original = old["validation_tasks"][i]["sha256"]
                unchanged = ("x", "w", "b") if args.weight_bits is None else ("x", "b")
                require(all(digests[k] == original[k] for k in unchanged), ("input", i))
                with np.load(ref/"raw/weights"/f"layer{i:02d}.npz") as checkpoint:
                    require(np.array_equal(w, checkpoint["w_float"]) and
                            np.array_equal(b, checkpoint["b_float"]), ("parameters", i))
                tasks.append(dict(layer=i, sample_id=n, nrmse=score, sha256=digests))
            if args.export_rtl:
                counts = int(payload["x"][::1024].sum()+36+payload["w"][::256].sum()+128+256)
                transactions.append(dict(layer=i, words=counts, sha256=write_sample(folder, i, payload)))
        if args.export_rtl:
            (folder / "transactions.json").write_text(json.dumps(
                dict(sample_id=n, transactions=transactions), indent=2) + "\n")
        if n == 0 or (n+1) % 25 == 0:
            print("SPEECH14", n+1, "of", len(cases), flush=True)
    require(np.array_equal(energies, old["reference_squares"]), "reference energy changed")
    pooled = [nrmse_from_sums(e, s, len(cases)*99*256) for e, s in zip(errors, energies)]
    report = dict(samples=len(cases), real_wavs=len(files), silence=len(cases)-len(files),
                  bits=14, fraction=10, words_per_result=11088, layer_nrmse=pooled,
                  weight_bits=args.weight_bits, shifts=[p["shifts"] for p in profiles],
                  max_layer_nrmse=max(pooled), max_single_nrmse=float(worst.max()),
                  max_timing_task_nrmse=max(t["nrmse"] for t in tasks),
                  saturated=int(saturated.sum()), error_squares=errors.tolist(),
                  reference_squares=energies.tolist(), validation_tasks=tasks,
                  floating_correct=sum(r["truth"] == r["floating"] for r in predictions),
                  mixed_correct=sum(r["truth"] == r["stream24"] for r in predictions),
                  changed_classes=sum(r["floating"] != r["stream24"] for r in predictions),
                  profile_sha256=sha(profiles_path), vectors_sha256=sha(ROOT/"soc/stream24/vectors.py"),
                  weight_config_sha256=sha(ROOT/"soc/stream24/weights.py"),
                  weights_sha256=old["weights_data_sha256"], qualification_sha256=sha(Path(__file__)))
    require(len(tasks) == 12 and max(pooled) <= 0.03, "incomplete or inaccurate")
    for key, result in (("accuracy", report), ("cases", predictions)):
        (args.out / (key+".json")).write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print("ACCURACY14_PASS", max(pooled), report["max_single_nrmse"], report["mixed_correct"])


if __name__ == "__main__":
    main()
