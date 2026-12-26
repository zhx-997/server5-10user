import argparse
import hashlib
import json
import math
from pathlib import Path

here = Path(__file__).resolve().parent
root = here.parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--report", type=Path, default=here / "accuracy.json")
parser.add_argument("--tasks", type=Path)
parser.add_argument("--cases", type=Path)
a = parser.parse_args()


def verify(ok, label):
    if not ok:
        raise ValueError(label)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


data = json.loads(a.report.read_text())
weights = root / "01_核心参考/keyword-transformer-master/models_data_v2_12_labels/kwt1"
for name, path in {
    "weights_data": weights / "best_weights.data-00000-of-00001",
    "weights_index": weights / "best_weights.index",
    "profile": root / "v4.3/py/profile42.json",
    "rice": root / "v4.3/py/rice.py",
    "metric": root / "v4.3/py/precision_metrics.py",
    "qualification_script": root / "soc/stream72/accuracy.py",
}.items():
    verify(digest(path) == data[f"{name}_sha256"], name)
verify(data["samples"] == 600 and data["real_distinct_wavs"] == 550 and
       data["silence_copies"] == 50 and data["checkpoint_tensors"] == 162 and
       data["audio_checks"] == 550 and data["native_logits_replays"] == 600, "sample count")
verify(data["elements_per_layer"] == [600*99*256]*12, "matrix dimensions")
verify(len(data["validation_tasks"]) == len(data["layers"]) == 12, "layer count")
peaks = []
for i, (layer, nrmse, worst) in enumerate(data["layers"]):
    size = data["elements_per_layer"][i]
    numerator = math.sqrt(data["error_squares"][i] / size)
    denom = max(1e-8, math.sqrt(data["reference_squares"][i] / size))
    verify(i == layer and math.isclose(numerator / denom, nrmse, abs_tol=1e-14), i)
    verify(0 <= nrmse <= worst <= 0.03, i)
    peaks.append((nrmse, i))
    task = data["validation_tasks"][i]
    verify(task["sample_id"] == task["layer"] == i and 0 <= task["nrmse"] <= worst, task)
    if a.tasks:
        for key in ("x", "w", "b", "y"):
            path = a.tasks / f"layer{i:02}_{key}.hex"
            verify(digest(path) == task["sha256"][key], path)
peak, index = max(peaks)
verify(peak == data["max_layer_nrmse"] and data["cases_over_3_percent"] == 0, "limits")
verify(data["max_single_nrmse"] == max(row[2] for row in data["layers"]), "single max")
if a.cases:
    cases = json.loads(a.cases.read_text())
    verify([c["sample_id"] for c in cases] == list(range(600)), "case ordinals")
    for i, _, worst in data["layers"]:
        values = [c["layer_nrmse"][i] for c in cases]
        verify(all(0 <= v <= 0.03 for v in values) and max(values) == worst, i)
        verify(values[i] == data["validation_tasks"][i]["nrmse"], i)
print(f'INT16_F11_PASS matrices=7200 peak_layer={index} max={peak:.9%} single={data["max_single_nrmse"]:.9%}')
