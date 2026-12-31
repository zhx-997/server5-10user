import argparse
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/"soc/stream24"))
from column_scales import REF, load, parameters
from qualify import forward, load_model, signal
from vectors import encode, encode14, frame, pack14, require, sha, write_sample
from weights import load_profiles
from precision_metrics import nrmse_from_sums
from rice import codes


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("data", type=Path)
    cli.add_argument("out", type=Path)
    args = cli.parse_args()
    target = args.out/"audio"
    target.mkdir(parents=True)
    previous = json.loads((ROOT/"analysis/stream24/results/accuracy.json").read_bytes())
    samples = json.loads((REF/"accuracy_provenance.json").read_bytes())
    valid = set((args.data/"validation_list.txt").read_text().splitlines())
    require(len(samples)==600 and all(s["class_id"]==0 or s["path"] in valid for s in samples), "inputs")
    table = load(REF/"stream24_scales.npy")
    profiles = load_profiles(11)
    weights, changed = [], []
    for i in range(12):
        w,b = parameters(i)
        # Keep unit scale and change only the midpoint rule for W.
        even = np.rint(w/32.).astype(np.int64)
        require(np.all((-1024 <= even) & (even <= 1023)), "W11 range")
        diff = even != codes(w,5)
        require(np.all((w[diff] % 32) == 16), "non-midpoint changed")
        changed.append(dict(layer=i, changed=int(diff.sum()), unit_columns=int((table[i]==0).sum()),
                            changed_in_unit_columns=int(diff[:,table[i]==0].sum())))
        weights.append((even<<5,b))
    model = load_model()
    errors, energy = np.zeros(12), np.zeros(12)
    tasks = []
    maximum, saturation = 0., 0
    for n, case in enumerate(samples):
        require(case["id"]==n, n)
        _,layers = forward(model,signal(args.data,case),profiles,False)
        require(len(layers)==12,n)
        for i,(x,w,b,ref) in enumerate(layers):
            xi = encode(x,16,11)[0]
            wc,bc = weights[i]
            sx = profiles[i]["shifts"][0]
            y,sat = encode14((codes(xi,sx)<<sx) @ wc + bc)
            e = float(np.sum((y/1024.-ref)**2))
            s = float(np.sum(ref**2))
            score = nrmse_from_sums(e,s,ref.size)
            require(score <= .03, (n,i,score))
            errors[i] += e
            energy[i] += s
            maximum = max(maximum,score)
            saturation += int(sat)
            if n == i:
                px,pw,pb,raw = frame(xi,wc,bc,profiles[i])[:4]
                require(np.array_equal(encode14(raw)[0],y), i)
                hashes = write_sample(target,i,dict(x=px,w=pw,b=pb,y=pack14(y)))
                old = previous["validation_tasks"][i]["sha256"]
                require(all(hashes[k] == old[k] for k in ("x","b")), "input or bias changed")
                tasks.append(dict(layer=i,nrmse=score,sha256=hashes))
        if n == 0 or (n+1)%50 == 0:
            print("ROUNDING_INPUTS",n+1,flush=True)
    require(energy.tolist()==previous["reference_squares"] and len(tasks)==12, "float reference")
    result = dict(samples=len(samples), weight_changes=changed, saturated=saturation,
                  reference_squares=energy.tolist(), error_squares=errors.tolist(),
                  layer_nrmse=[nrmse_from_sums(a,b,len(samples)*99*256) for a,b in zip(errors,energy)],
                  max_single_nrmse=maximum, validation_tasks=tasks, source_sha256=sha(Path(__file__)))
    with (args.out/"report.json").open("x") as f:
        json.dump(result,f,indent=2,allow_nan=False)
        f.write("\n")
    print("ROUNDING_PASS",max(result["layer_nrmse"]),maximum,sum(r["changed"] for r in changed))


if __name__ == "__main__":
    main()
