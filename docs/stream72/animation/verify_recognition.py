import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent


def require(ok, field):
    if not ok:
        raise ValueError(field)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def scores(logits):
    values = np.exp(logits-np.max(logits))
    return values/np.sum(values)


def check_raw(directory, task):
    dump = directory/"readback.hex"
    layer = task["layer"]
    prefix = f"layer{layer:02d}_"
    require(digest(directory/(prefix+"x.hex"))==task["input_sha256"], "packed input")
    require(digest(dump)==task["sram_sha256"]==digest(directory/(prefix+"y.hex")), "readback")
    require(len(dump.read_bytes().splitlines())==12672, "length")
    with (directory/"readback.csv").open(newline="") as stream:
        row, = list(csv.DictReader(stream))
    require(all(int(v)==task[k] for k,v in row.items()), "recorded times")
    require("STREAM_PASS tasks=1" in (directory/"sim.log").read_text(), "simulation")


def compare_run(directory, report):
    candidate = json.loads((directory / "recognition.json").read_bytes())
    require(candidate.keys() == report.keys(), "report fields")
    for key in report.keys() - {"runs"}:
        require(candidate[key] == report[key], key)
    require(candidate["runs"].keys() == report["runs"].keys(), "run names")
    for name, reference in report["runs"].items():
        actual = candidate["runs"][name]
        require(actual.keys() == reference.keys(), name)
        for key in ("tasks", "prediction"):
            require(actual[key] == reference[key], f"{name}.{key}")
        for key in ("logits", "softmax", "max_abs_logit_difference"):
            np.testing.assert_allclose(actual[key], reference[key], rtol=0., atol=2e-6,
                                       err_msg=f"{name}.{key}")
    with np.load(directory / "recognition.npz", allow_pickle=False) as new, \
            np.load(HERE / "recognition.npz", allow_pickle=False) as saved:
        require(set(new.files) == set(saved.files), "recorded tensors")
        for key in saved.files:
            require(new[key].shape == saved[key].shape and new[key].dtype == saved[key].dtype, key)
            np.testing.assert_allclose(new[key], saved[key], rtol=1e-6, atol=2e-6, err_msg=key)
        print("CHECKED", len(new.files), "arrays and all three predictions against the new run")


def check(directory=None):
    report=json.loads((HERE/"recognition.json").read_bytes())
    root=HERE.parents[2]
    ref=json.loads((root/"analysis/stream72/accuracy.json").read_bytes())
    build=json.loads((root/"analysis/stream72/implementation.json").read_bytes())
    require(report["firmware_sha256"]==build["firmware_binary_sha256"],"firmware")
    require(report["trace_sha256"]==digest(HERE/"trace.npz"),"trace")
    labels=(root/"reference/kwt/models_data_v2_12_labels/kwt1/labels.txt").read_text().splitlines()
    require(labels==report["classes"],"class order")
    with np.load(HERE/"recognition.npz",allow_pickle=False) as a, np.load(HERE/"trace.npz",allow_pickle=False) as trace:
        require(all(np.isfinite(a[k]).all() for k in a.files),"finite tensors")
        require(a["features"].shape==(98,40) and a["envelope"].shape==(320,), "audio features")
        require(a["x"].shape==a["hidden"].shape==a["fc2"].shape==(99,64),"state shapes")
        require(a["cls"].shape==(13,64) and np.array_equal(a["cls"][3],a["hidden"][0]),"class token")
        ordered=trace["store"][np.argsort(trace["store"][:,1])]
        np.testing.assert_array_equal(ordered[:,1],0xa0018000+np.arange(12672)*4)
        y=ordered[:,2].astype("<u4").view("<i2").reshape(99,256)
        np.testing.assert_array_equal(y,trace["y"])
        values=y.astype("f8")/2048
        phi=np.array([.5*(1.+math.erf(v/math.sqrt(2.))) for v in values.ravel()]).reshape(y.shape)
        np.testing.assert_allclose(a["gelu"],values*phi,atol=6e-7,rtol=1e-6)
        projected=a["gelu"].astype("f8") @ a["fc2_kernel"]+a["fc2_bias"]
        np.testing.assert_allclose(projected,a["fc2"],atol=2e-6,rtol=0.)
        np.testing.assert_array_equal(a["fc2"]+a["x"],a["residual"])
        summed=a["residual"].astype("f8")
        centered=summed-summed.mean(axis=1,keepdims=True)
        norm=centered/np.sqrt((centered**2).mean(axis=1,keepdims=True)+a["epsilon"])
        np.testing.assert_allclose(norm*a["gamma"]+a["beta"],a["hidden"],atol=2e-6,rtol=0.)
        final=a["cls"][-1].astype("f8") @ a["head_kernel"].astype("f8")+a["head_bias"]
        np.testing.assert_allclose(final,report["runs"]["one"]["logits"],atol=2e-6,rtol=0.)
        require((int(y[0,0]),int(y[0,1]))==(40,9),"first two results")
        print("CHECKED readback=12672 gelu=25344 fc2=6336 residual=6336 norm=6336 logits=12")
    tasks=report["runs"]["one"]["tasks"]
    require(len(tasks)==1 and tasks[0]["layer"]==2 and tasks[0]["cycles"]==44971,"layer 2")
    require(tasks[0]["sram_sha256"]==ref["validation_tasks"][2]["sha256"]["y"],"original FC1 result")
    require(set(report["runs"])=={"float","one","all"},"three recorded experiments")
    for name,run in report["runs"].items():
        arr=np.asarray(run["logits"])
        require(arr.shape==(12,) and np.isfinite(arr).all(),"classifier")
        np.testing.assert_allclose(scores(arr),run["softmax"],rtol=2e-6,atol=1e-7)
        winner=int(np.argmax(arr))
        require(labels[winner]==run["prediction"]==report["input_label"],"prediction")
        error=np.max(np.abs(arr-report["runs"]["float"]["logits"]))
        require(abs(error-run["max_abs_logit_difference"])<1.e-7,"logit difference")
        print(name, labels[winner], f"{run['softmax'][winner]:.6%}")
    all_tasks=report["runs"]["all"]["tasks"]
    require([r["layer"] for r in all_tasks]==list(range(12)),"twelve layers")
    require(all(r["reads"]==r["loads"] and r["writes"]==12672 for r in all_tasks),"transfers")
    require(all_tasks[2]["sram_sha256"]!=tasks[0]["sram_sha256"],"distinguish the two layer 2 inputs")
    if directory is not None:
        compare_run(directory, report)
        for r in all_tasks:
            check_raw(directory/f"fc1_{r['layer']:02d}",r)
        print("CHECKED twelve sets of raw inputs, timing records and complete SRAM images")
    print("SUM OF FC1 WINDOWS",sum(r["cycles"] for r in all_tasks),
          "cycles",sum(r["writes"] for r in all_tasks),"words")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--raw",type=Path,help="local output of continue_kwt.py --all-layers")
    check(p.parse_args().raw)
