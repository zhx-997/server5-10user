import argparse
import csv
import json
import math
from pathlib import Path

from check import FREQ, ROOT, get_case, require, save_json, sha


def read(path):
    return json.loads(path.read_bytes())


def table(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def cases(run, source, name):
    tasks, events = get_case(run/(name+".log"), 5, 14, 3)
    rows = []
    for task, event in zip(tasks,events,strict=True):
        i = task["layer"]
        digests = {k:sha(source/name/f"layer{i:02d}_{k}.hex") for k in ("x","w","b","y")}
        rows.append(dict(**task, bus_cycles=event["occupancy"], launch=event["first_mac"],
                         start_gap=event["start_gap"], wipe=event["wipe"], sha256=digests))
    return rows


def collect():
    p = argparse.ArgumentParser()
    for field in ("rtl", "vectors", "run", "validation", "batch", "power", "output"):
        p.add_argument(field,type=Path)
    args = p.parse_args()
    ids = (args.run/"identities.txt").read_text().splitlines()
    require(ids == [sha(f) for f in (args.rtl/"sim",args.rtl/"stream.bin",args.rtl/"fw.hex",
                                   args.vectors/"scales.npy")], "program or tables changed")
    profile = read(args.validation/"accuracy.json")
    speech = read(args.batch/"speech.json")
    require(speech["simulator_sha256"] == ids[0] and speech["firmware_sha256"] == ids[1], "batch build")
    require(speech["validation_sha256"] == sha(args.validation/"accuracy.json"), "batch inputs")
    require(profile["scales_sha256"] == ids[3], "calibration")
    jobs = {k:cases(args.run,args.vectors,k) for k in ("audio","q128","worst","base")}
    peer = read(args.run/"pair/matched.json")
    require(peer["stream_log_sha256"] == sha(args.run/"q128.log"), "public cases")
    for row, true in zip(profile["validation_tasks"], jobs["audio"], strict=True):
        require(row["layer"] == true["layer"] and row["sha256"] == true["sha256"], "audio identity")
    windows = {}
    for suite in ("audio","q128","intervals"):
        observation = read(args.power/("columns_"+suite+".json"))
        stimulus = "audio" if suite == "intervals" else suite
        require(observation["rtl_log_sha256"] == sha(args.run/(stimulus+".log")), "gate vs RTL")
        windows[suite] = observation
    control = args.run/"rounding"
    rounding = read(control/"report.json")
    rounding["rtl"] = cases(control,control,"audio")
    require([r["sha256"] for r in rounding["rtl"]] ==
            [r["sha256"] for r in rounding["validation_tasks"]], "round-to-even inputs")
    summary = dict(firmware_sha256=ids[1], hex_sha256=ids[2], simulator_sha256=ids[0],
                   accuracy=profile, speech=speech, tasks=jobs, gates=windows, matched=peer, rounding=rounding,
                   matched_precision=read(args.run/"pair/precision.json"),
                   cases_sha256=sha(args.validation/"cases.json"))
    require(summary["accuracy"]["scales_sha256"] == summary["matched_precision"]["scales_sha256"],
            "Q128 scale table")
    save_json(args.output,summary)
    print("COLUMNS_RECORDED", speech["tasks"], speech["cycles"], speech["throughput"])


def validate(folder, ppa, pair, verify_activity):
    data = read(folder/"columns.json")
    model = data["accuracy"]
    old = read(folder/"accuracy.json")
    control = data["rounding"]
    require(control["source_sha256"] == sha(ROOT/"analysis/stream24/rounding.py"), "rounding program")
    require(control["reference_squares"] == old["reference_squares"] and control["samples"] == 600,
            "round-to-even reference")
    for i,(task, original) in enumerate(zip(control["rtl"],old["validation_tasks"],strict=True)):
        require(task["layer"] == i and task["sha256"] == control["validation_tasks"][i]["sha256"], i)
        require(all(task["sha256"][k] == original["sha256"][k] for k in ("x","b")), i)
        require(math.isclose(control["layer_nrmse"][i],
                math.sqrt(control["error_squares"][i]/control["reference_squares"][i])), i)
    require(sum(t["words"] for t in control["rtl"]) == ppa["evidence"]["tasks"]["audio"]["input_words"],
            "rounding-only transport length")
    require(model["scales_sha256"] == sha(ROOT/"reference/stream24_scales.npy"), "scales")
    require(model["calibration_sha256"] == sha(ROOT/"soc/stream24/column_scales.py"), "calibration")
    require(model["qualification_sha256"] == sha(ROOT/"soc/stream24/verify_columns.py"), "verification")
    require(model["weights_sha256"] == old["weights_sha256"] and
            model["reference_squares"] == old["reference_squares"], "frozen reference")
    require(model["weight_bits"] == 11 and model["bits"] == 14 and model["samples"] == 600, "format")
    require(model["real_wavs"] == 550 and model["silence"] == 50, "examples")
    values = [math.sqrt(x/y) for x,y in zip(model["error_squares"],model["reference_squares"],strict=True)]
    require(len(values)==12 and all(math.isclose(a,b,rel_tol=1e-12) for a,b in
            zip(values,model["layer_nrmse"],strict=True)), "pooled error")
    require(math.isclose(max(values),model["max_layer_nrmse"]) and max(values) <= .03, "error limit")
    require(sha(folder/"column_cases.json") == data["cases_sha256"], "predictions")
    decisions = read(folder/"column_cases.json")
    base = read(folder/"cases.json")
    for i,(entry,raw) in enumerate(zip(decisions,base,strict=True)):
        require(entry["sample"] == i and entry["truth"] == i%12 and entry["floating"] == raw["floating"], i)
        require(len(entry["nrmse"]) == 12 and 0 <= min(entry["nrmse"]) <= max(entry["nrmse"]) <= .03, i)
    require(max(max(r["nrmse"]) for r in decisions) == model["max_single_nrmse"], "peak error")
    require(sum(r["truth"] == r["stream24"] for r in decisions) == model["mixed_correct"], "predictions")
    require(sum(r["floating"] != r["stream24"] for r in decisions) == model["changed_classes"], "classes")
    require(max(decisions[i]["nrmse"][i] for i in range(12)) == model["max_timing_task_nrmse"], "timing error")
    increased = sum(new_error > old_error for new,original in zip(decisions,base,strict=True)
                    for new_error,old_error in zip(new["nrmse"],original["nrmse"],strict=True))
    for label,entry in (("fixed",old),("round-to-even",control),("columns",model)):
        total_error = math.sqrt(math.fsum(entry["error_squares"])/math.fsum(entry["reference_squares"]))
        print("ERROR_SCOPE", label, "pooled", f"{total_error:.6%}", "max layer", f"{max(entry['layer_nrmse']):.6%}")
    print("COLUMNS_HIGHER_ERROR", increased, "of", len(decisions)*12)
    require(data["firmware_sha256"] == ppa["firmware_sha256"] and data["hex_sha256"] == ppa["hex_sha256"],
            "same firmware")
    for suite, items in data["tasks"].items():
        require([r["layer"] for r in items] == list(range(12)), suite)
        for i,r in enumerate(items):
            require(r["words"] == r["reads"] and r["writes"] == 11088, suite)
            require(r["bus_cycles"] == 3*r["reads"]+11088 <= r["cycles"], suite)
            require(r["first_read"] < r["launch"] < r["cycles"], suite)
            if i:
                require(r["start_gap"] == items[i-1]["cycles"]+r["wipe"]+84, suite)
            if suite == "audio":
                require(r["sha256"] == model["validation_tasks"][i]["sha256"], "timed payloads")
                require(r["sha256"]["x"] == old["validation_tasks"][i]["sha256"]["x"], "original X")
    for name in ("audio", "q128", "intervals"):
        window = data["gates"][name]
        require(window["mapped_sha256"] == ppa["power"]["mapped_soc_sha256"], "same hardware")
        require(window["database_sha256"] == ppa["power"]["timing_database_sha256"], "same timing")
        require(window["hex_sha256"] == data["hex_sha256"], "gate firmware")
        require(window["firmware_sha256"] == data["firmware_sha256"], "gate program")
        intervals = name == "intervals"
        require(window["profile"] == ("intervals" if intervals else "wfi"), name)
        items = data["tasks"]["audio" if intervals else name]
        total = sum(r["start_gap" if intervals else "cycles"] for r in items)
        verify_activity(window["power"], window["pin_coverage"], window["blocks_W"], 11 if intervals else 12, total)
        print("COLUMNS_GATE", name, total, window["power"]["throughput"], window["power"]["energy_uJ"])
    other = data["matched"]
    peer_rows = table(folder/"matched.csv")
    tasks = data["tasks"]["q128"]
    require(other["q128_commit"] == pair["q128_commit"] and other["q128_cycles"] == pair["q128_cycles"],
            "comparison source")
    require(sum(r["cycles"] for r in tasks) == other["stream_cycles"], "comparison time")
    require(other["q128_log_sha256"] == pair["q128_log_sha256"] and
            other["stream_log_sha256"] == data["gates"]["q128"]["rtl_log_sha256"], "comparison logs")
    require(sum(r["words"] for r in tasks) == other["stream_inputs"] and
            other["q128_inputs"] == pair["q128_inputs"], "comparison payloads")
    require(math.isclose(other["stream_throughput"], 12*FREQ/other["stream_cycles"]) and
            math.isclose(other["ratio"], other["q128_cycles"]/other["stream_cycles"]), "relative rate")
    require(sum(r["cycles"] < float(q["q128_cycles"]) for r,q in zip(tasks,peer_rows,strict=True)) ==
            other["faster"], "comparison count")
    errors = data["matched_precision"]
    require(errors["scales_sha256"] == model["scales_sha256"], "precision profile")
    source_errors = read(folder/"matched_precision.json")
    require(all(errors[k] == source_errors[k] for k in
            ("q128_max", "audio_list_sha256", "changed_x", "sample_count")), "peer precision")
    for ref, result in zip(source_errors["layers"],errors["layers"],strict=True):
        require(all(ref[k] == result[k] for k in ("layer","different_inputs","max_input_code_difference",
                "q128_nrmse","q128_error_to_common_fixed")), "different peer data")
    require(max(r["stream_nrmse"] for r in errors["layers"]) == errors["stream_max"] <= .03, "peer cases")
    archive = folder/"column_tasks.csv"
    speech = data["speech"]
    require(speech["csv_sha256"] == sha(archive) and speech["tasks"] == 7200, "transaction archive")
    rows = table(archive)
    previous = table(folder/"tasks.csv")
    baseline = table(folder/"stream72_tasks.csv")
    original_words = read(folder/"study.json")["W11"]["payload"]
    gaps, clocks, fixed_delta, baseline_delta = [], [], [], []
    writes, reads, wfi = 0, 0, 0
    for j,(entry,orig,legacy) in enumerate(zip(rows,previous,baseline,strict=True)):
        sample, layer = divmod(j,12)
        r = {key:int(number) for key,number in entry.items()}
        require((r["sample"],r["layer"]) == (sample,layer), j)
        require(all((int(t["sample"]),int(t["layer"])) == (sample,layer) for t in (orig,legacy)), "pairing")
        require((r["mode"],r["period"],r["rows"]) == (3,3,5), j)
        require(r["acks"] == 2*(16+r["stripes"])-1, j)
        require(r["reads"] == r["words"] and r["writes"] == 11088, j)
        require(r["reads"]-int(orig["reads"]) == data["tasks"]["audio"][layer]["reads"] -
                original_words[layer], "static weight length")
        require(3*r["words"]+r["writes"] <= r["cycles"] and 0 < r["first_mac"] < r["cycles"], j)
        if r["start_gap"]:
            require(j > 0 and r["start_gap"] == int(rows[j-1]["cycles"])+r["wipe"]+84, j)
            gaps.append(r["start_gap"])
        else:
            require(r["wipe"] == 37128, "batch start")
        if sample == layer:
            require(r["cycles"] == data["tasks"]["audio"][layer]["cycles"], "performance cases")
        clocks.append(r["cycles"])
        fixed_delta.append(int(orig["cycles"])-r["cycles"])
        baseline_delta.append(int(legacy["cycles"])-r["cycles"])
        writes += r["writes"]
        reads += r["reads"]
        wfi += r["wfi"]
    cycles = sum(clocks)
    require(reads == speech["reads"] and wfi == speech["wfi_cycles"], "reads and WFI counts")
    require(speech["per_layer_cycles"] == [sum(clocks[i::12]) for i in range(12)], "layer counts")
    require(speech["matched_elements"] == 7200*99*256, "matrix count")
    require(len(gaps) == 7150 and writes == speech["total_words"] == 7200*11088, "completion")
    require(cycles == speech["cycles"] and math.isclose(speech["throughput"],7200*FREQ/cycles), "rate")
    print("COLUMNS_PASS", len(rows), "NRMSE", max(values), "rate", speech["throughput"],
          "including erase", FREQ*len(gaps)/sum(gaps))
    print("COLUMNS_CYCLES_SAVED", "Stream72", min(baseline_delta), max(baseline_delta),
          "fixed", min(fixed_delta), max(fixed_delta))


if __name__ == "__main__":
    collect()
