import csv
import json
import math
from pathlib import Path

from check import FREQ, HERE, ROOT, check, require, sha
import column_results
from study import verify

RESULTS = HERE/"results"


def read_json(name):
    return json.loads((RESULTS/name).read_bytes())


def read_csv(name):
    with (RESULTS/name).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def macro_ports():
    report = read_json("contest_macros.json")
    expected = {"RAMSP1024X16": 8, "RAMSP128X16": 16, "RAMSP8KX32": 24, "RAMSP4KX64": 8}
    module, = report["modules"].values()
    for entry in (module, report["design"]):
        cells = entry["num_cells_by_type"]
        require({k:n for k,n in cells.items() if k.startswith("RAMSP")} == expected, "contest SRAMs")
        require(entry["num_memories"] == entry["num_processes"] == 0, "unmapped RTL")
        require(sum(cells.values()) == entry["num_cells"], "cell count")
    print("CONTEST_MACROS_PASS", expected)


def precision(name):
    info = read_json(name)
    require(info["samples"] == 600 and info["real_wavs"] == 550 and info["silence"] == 50, name)
    require(info["bits"] == 14 and info["fraction"] == 10 and info["words_per_result"] == 11088, name)
    baseline = json.loads((HERE.parent/"stream72/accuracy.json").read_bytes())
    require(info["weights_sha256"] == baseline["weights_data_sha256"], "checkpoint")
    require(info["reference_squares"] == baseline["reference_squares"], "different reference")
    require(info["qualification_sha256"] == sha(ROOT/"soc/stream24/qualify.py"), "qualification")
    require(info["vectors_sha256"] == sha(ROOT/"soc/stream24/vectors.py"), "quantizer")
    require(info["weight_config_sha256"] == sha(ROOT/"soc/stream24/weights.py"), "weight packing")
    require(info["profile_sha256"] == sha(ROOT/"reference/py/profile42.json"), "layer shifts")
    for t, old in zip(info["validation_tasks"], baseline["validation_tasks"], strict=True):
        require(t["layer"] == old["layer"] == t["sample_id"], t["layer"])
        require(all(t["sha256"][k] == old["sha256"][k] for k in ("x", "b")), t["layer"])
    values = [math.sqrt(error/ref) for error, ref in
              zip(info["error_squares"], info["reference_squares"], strict=True)]
    require(len(values) == 12 and all(math.isclose(a,b,rel_tol=1e-12) for a,b in
                                      zip(values, info["layer_nrmse"], strict=True)), "pooled NRMSE")
    require(math.isclose(max(values), info["max_layer_nrmse"]) and
            max(values) <= info["max_single_nrmse"] <= .03, "accuracy")
    require(len(info["validation_tasks"]) == 12 and max(t["nrmse"] for t in info["validation_tasks"]) ==
            info["max_timing_task_nrmse"], "performance samples")
    print("PRECISION_PASS", name, f"{max(values):.6%}")
    return info


def check_predictions(info):
    cases = read_json("cases.json")
    require(len(cases) == 600, "sample count")
    for n, row in enumerate(cases):
        require(row["sample"] == n and row["truth"] == n % 12, n)
        require(len(row["nrmse"]) == 12 and 0 <= min(row["nrmse"]) <= max(row["nrmse"]) <= .03, n)
    require(max(max(r["nrmse"]) for r in cases) == info["max_single_nrmse"], "worst case")
    for field, label in (("floating", "floating_correct"), ("stream24", "mixed_correct")):
        require(sum(r[field] == r["truth"] for r in cases) == info[label], label)
    require(sum(r["floating"] != r["stream24"] for r in cases) == info["changed_classes"], "agreement")
    for t in info["validation_tasks"]:
        require(t["nrmse"] == cases[t["sample_id"]]["nrmse"][t["layer"]], t)
    print("PREDICTION_PASS", info["floating_correct"], info["mixed_correct"], info["changed_classes"])


def check_speech(ppa, info):
    summary = read_json("speech.json")
    require(summary["validation_sha256"] == sha(RESULTS/"accuracy.json"), "speech profile")
    require(summary["csv_sha256"] == sha(RESULTS/"tasks.csv"), "speech transactions")
    require(summary["firmware_sha256"] == ppa["firmware_sha256"], "different firmware")
    require(summary["weight_bits"] == info["weight_bits"] == 11, "weight precision")
    require(summary["rows"] == ppa["rows"] == 5 and summary["period"] == ppa["period"] == 3, "configuration")
    rows = [{k:int(v) for k,v in row.items()} for row in read_csv("tasks.csv")]
    require(len(rows) == summary["tasks"] == 7200, "matrix count")
    baseline = json.loads((HERE.parent/"stream72/paired.json").read_bytes())["commit"]
    require(sha(RESULTS/"stream72_tasks.csv") == baseline["csv_sha256"], "baseline transactions")
    old = [{k:int(v) for k,v in row.items()} for row in read_csv("stream72_tasks.csv")]
    require(len(old) == len(rows) and sum(r["cycles"] for r in old) == baseline["cycles"], "baseline total")
    saved = []
    timed = [r for r in read_csv("gate.csv") if r["suite"] == "audio"]
    aggregate = [0]*12
    for n, row in enumerate(rows):
        s, i = divmod(n, 12)
        require((row["sample"], row["layer"]) == (s,i), n)
        require((old[n]["sample"],old[n]["layer"]) == (s,i), "unpaired task")
        saved.append(old[n]["cycles"]-row["cycles"])
        require((row["mode"],row["rows"],row["period"]) == (3,5,3), n)
        require(row["reads"] == row["words"] and row["writes"] == 11088, n)
        require(3*row["words"]+row["writes"] <= row["cycles"], n)
        require(row["acks"] == 2*(16+row["stripes"])-1, n)
        require(row["first_read"] < row["first_mac"] < row["cycles"], n)
        if row["start_gap"]:
            require(n > 0 and row["start_gap"] == rows[n-1]["cycles"] + row["wipe"] + 84, n)
        else:
            require(row["wipe"] == 37128, "cold start")
        if s == i:
            require(all(row[k] == int(v) for k,v in timed[i].items() if k != "suite"), n)
        aggregate[i] += row["cycles"]
    require(summary["per_layer_cycles"] == aggregate and sum(aggregate) == summary["cycles"], "timing")
    require(sum(r["writes"] for r in rows) == summary["total_words"], "write count")
    require(sum(r["reads"] for r in rows) == summary["reads"], "read count")
    require(sum(r["wfi"] for r in rows) == summary["wfi_cycles"], "WFI")
    require(summary["matched_elements"] == 7200*99*256, "result count")
    require(math.isclose(summary["throughput"], FREQ*len(rows)/sum(aggregate)), "throughput")
    valid = [r for r in rows if r["start_gap"]]
    require(len(valid) == 7150 and min(saved)>0, "paired outcomes")
    rate = len(valid)*FREQ/sum(r["start_gap"] for r in valid)
    slots = 3*summary["reads"]+summary["total_words"]
    exact_clear = [r["wipe"]-rows[n-1]["words"]-rows[n-1]["writes"]-8
                   for n,r in enumerate(rows) if r["start_gap"]]
    require(min(exact_clear) >= 0, "clear coverage")
    reduced = sum(r["start_gap"] for r in valid)-sum(exact_clear)
    print("BUS_BOUND", slots, f"{slots/summary['cycles']:.4%}", f"{len(rows)*FREQ/slots:.2f}/s")
    print("CLEAR_BOUND", sum(exact_clear), f"{len(valid)*FREQ/reduced:.2f}/s")
    print("PAIRED_RTL", len(saved), "savings", min(saved), max(saved), "start rate", f"{rate:.2f}/s")
    print("SPEECH_PASS", len(rows), summary["matched_elements"], f"{summary['throughput']:.2f}/s")


def check_peer():
    info = read_json("matched.json")
    rows = read_csv("matched.csv")
    require([int(row["layer"]) for row in rows] == list(range(12)), "matched layers")
    for key in ("stream", "q128"):
        cycles = sum(float(row[key+"_cycles"]) for row in rows)
        require(info[key+"_cycles"] == cycles, key)
        require(sum(int(row[key+"_inputs"]) for row in rows)==info[key+"_inputs"], key)
        require(math.isclose(12*FREQ/cycles, info[key+"_throughput"]), key)
    require(sum(float(r["stream_cycles"]) < float(r["q128_cycles"]) for r in rows) == info["faster"], "wins")
    require(math.isclose(info["q128_cycles"]/info["stream_cycles"], info["ratio"]), "ratio")
    for row in rows:
        q = {k:int(v) for k,v in row.items() if k != "q128_cycles"}
        require(q["q128_edges"] == float(row["q128_cycles"])+.5, "Q128 rising edges")
        require(q["q128_fs"] == (q["q128_edges"]-1)*6666667+3333333, "Q128 timing")
        require(q["q128_edges"] == sum(q["q128_"+k] for k in
                ("cpu", "host", "inputs", "outputs", "no_accept")), "Q128 bus")
        require(q["q128_edges"] == sum(q["q128_"+k] for k in
                ("idle", "load", "control", "run")), "Q128 phases")
        require(q["q128_wait_x"] == 0 and 0 < q["q128_overlaps"] <= q["q128_inputs"], "Q128 overlap")
        require(q["q128_outputs"] == 12672 and q["stream_outputs"] == 11088, "output formats")
        require(q["stream_bus_cycles"] == 3*q["stream_inputs"]+q["stream_outputs"], "shared SRAM slots")
        require(q["stream_first_read"] < q["stream_first_mac"] < q["stream_load_end"] <
                q["stream_cycles"], "streaming launch")
    edges = sum(int(r["q128_edges"]) for r in rows)
    occupancy = 1-sum(int(r["q128_no_accept"]) for r in rows)/edges
    print("Q128_BUS", edges, "accepted", f"{occupancy:.2%}")
    errors = read_json("matched_precision.json")
    require(len(errors["layers"]) == 12 and errors["changed_x"] == sum(r["different_inputs"] for r in errors["layers"]),
            "input reconstruction")
    for key in ("stream", "q128"):
        require(max(r[key+"_nrmse"] for r in errors["layers"]) == errors[key+"_max"] <= .03, key)
    print("PAIRED_PASS", info["stream_cycles"], info["q128_cycles"], f"{info['ratio']-1:.4%}")
    return info


def verify_activity(power, pins, blocks, count, cycles, peer=False):
    require(power["tasks"] == count and power["cycles"] == cycles, "power time window")
    require(power["watts"] > 0 and math.isclose(power["watts"], math.fsum(blocks.values())), "power total")
    leaf = power["leaf_sum"]
    require(leaf["watts"] == power["watts"] and math.isclose(math.fsum(leaf["components_W"]), power["watts"]),
            "component sum")
    require(math.isclose(power["energy_uJ"], power["watts"]*cycles*1e6/(FREQ*count)), "task energy")
    require(math.isclose(power["throughput"], FREQ*count/cycles), "task rate")
    require(pins["inputs"] == pins["inputs_direct"] == (74 if peer else 136), "inputs")
    require(pins["flip_flops"] == pins["flip_flops_with_q_or_qn"] > 0, "state outputs")
    require(pins["groups"]["memory"] == dict(saif=23000 if peer else 30472, unannotated=0), "SRAM pins")
    require(pins["memory_pins"]["clk"] == dict(saif=212 if peer else 280, unannotated=0), "SRAM clocks")
    require(pins["groups"]["clock_gate"] == dict(saif=180 if peer else 510, unannotated=0), "clock gates")
    for origin, total in pins["pins"].items():
        require(sum(v[origin] for v in pins["groups"].values()) == total, "pin classes")
    require(len(power["saif_sha256"]) == 64 and set(power["memory_W"]) == {"private","shared","itcm","dtcm"},
            "activity source")


def extra_windows(ppa, groups, pair):
    main = groups["W11"]
    audio = ppa["power"]["suites"]["audio"]
    verify_activity(audio, ppa["coverage"], audio["blocks_W"], 12, main["cycles"])
    require(main["firmware_sha256"] == ppa["firmware_sha256"], "base firmware")
    require(main["log_sha256"] == ppa["evidence"]["tasks"]["audio"]["rtl_sha256"], "base counters")
    for name, profile, tasks, cycles, rtl in (
        ("matched_power", "wfi", 12, pair["stream_cycles"], pair["stream_log_sha256"]),
        ("poll", "poll", 12, groups["poll"]["cycles"], groups["poll"]["log_sha256"]),
        ("intervals", "intervals", 11, main["eleven_start_intervals"], main["log_sha256"]),
    ):
        record = read_json(name+".json")
        require(record["profile"] == profile and record["rtl_log_sha256"] == rtl, name)
        require(record["mapped_sha256"] == ppa["power"]["mapped_soc_sha256"], name)
        require(record["database_sha256"] == ppa["power"]["timing_database_sha256"], name)
        require(record["firmware_sha256"] == groups["poll" if profile == "poll" else "W11"]["firmware_sha256"],
                name)
        require((record["hex_sha256"] == ppa["hex_sha256"]) == (profile != "poll"), name)
        power = record["power"]
        require(power["pins"] == record["pin_coverage"]["pins"], "activity counts")
        require(power["macro_counts"] == audio["macro_counts"], "memory configuration")
        verify_activity(power, record["pin_coverage"], record["blocks_W"], tasks, cycles)
        print("GATE_WINDOW", name, cycles, f"{1000*power['watts']:.3f} mW", f"{power['energy_uJ']:.3f} uJ")


def peer_power(ppa, pair):
    design = read_json("q128_ppa.json")
    require(design["process"] == ppa["process"] and design["clock_MHz"] == ppa["clock_MHz"], "library")
    require(design["tcm_KiB"] == [64,64] and design["shared_KiB"] == 512, "Q128 platform")
    require(all(v >= 0 for v in design["timing_ns"].values()), "Q128 timing")
    ram = 16*16406.082+36*3295.740
    added = ram + math.fsum(v["standard_um2"] for k,v in design["blocks"].items() if k != "cpu")
    require(math.isclose(added/1e6, design["area_mm2"]), "Q128 area")
    power = design["power"]
    verify_activity(power, power["pin_coverage"], power["blocks_W"], 12, pair["q128_cycles"], peer=True)
    require(power["measured_fs"] == sum(int(r["q128_fs"]) for r in read_csv("matched.csv")), "Q128 events")
    print("Q128_GATE", design["area_mm2"], f"{1000*power['watts']:.3f} mW", f"{power['energy_uJ']:.3f} uJ")


def finals(ppa):
    data = read_json("finals30248.json")
    require(data["peer_engine_cases"] == 14 and data["peer_engine_elements"] == 14*99*256, "30248 engine")
    require(data["stream_firmware_sha256"] == ppa["firmware_sha256"], "30248 replay firmware")
    mapping = data["public_mapping"]
    require(mapping["process"] == ppa["process"], "library")
    require(math.isclose(mapping["private_um2"], 7*16406.082+24*3295.740), "30248 memory")
    require(math.isclose(mapping["added_mm2"]*1e6, mapping["private_um2"]+math.fsum(mapping["standard_um2"].values())),
            "30248 mapped area")
    samples = data["samples"]
    require([r["layer"] for r in samples] == list(range(12)), "30248 cases")
    require(all(0 <= r[k] <= .03 for k in ("peer_nrmse","stream_nrmse") for r in samples), "30248 errors")
    require(all(r["writes"] == 11088 and r["occupancy"] == 3*r["words"]+11088 <= r["cycles"]
                for r in samples), "30248 bus")
    require(sum(r["cycles"] for r in samples) == data["stream_cycles"], "30248 cycles")
    require(math.isclose(data["stream_tasks_per_s"], 12*FREQ/data["stream_cycles"]), "30248 throughput")
    print("FINALS30248", data["stream_cycles"], "cycles", mapping["added_mm2"], "mm2")


def feedback(ppa, accuracy, scaled=False):
    data = read_json("column_feedback.json" if scaled else "feedback.json")
    require(data["firmware_sha256"] == ppa["firmware_sha256"], "feedback firmware")
    require(data["checkpoint_sha256"] == accuracy["weights_sha256"], "feedback weights")
    expected = read_json("column_cases.json" if scaled else "cases.json")[:12]
    if scaled:
        require(data["scales_sha256"] == accuracy["scales_sha256"], "feedback scale table")
    labels = data["labels"]
    require(len(set(labels)) == len(labels) == len(data["samples"]) == 12, "class coverage")
    for n, (sample, ref) in enumerate(zip(data["samples"], expected, strict=True)):
        require(sample["sample"] == n and sample["truth"] == labels[n], "sample order")
        logits = sample["logits"]
        require(logits == sample["software_logits"] and len(logits) == 12, "feedback logits")
        k = max(range(12), key=logits.__getitem__)
        require(k == ref["stream24"] and labels[k] == sample["prediction"], "feedback label")
        probability = 1/math.fsum(math.exp(score-logits[k]) for score in logits)
        require(math.isclose(probability, sample["probability"], rel_tol=1e-6), "softmax")
        require([t["layer"] for t in sample["tasks"]] == list(range(12)), "layer order")
        for t in sample["tasks"]:
            require(t["readback_sha256"] == t["expected_sha256"] and len(t["readback_sha256"]) == 64,
                    "SRAM export")
            require(3*t["words"] + 11088 <= t["cycles"], "feedback timing")
    require(data["matched_words"] == 144*11088 and data["matched_values"] == 144*99*256,
            "feedback output coverage")
    print("FEEDBACK_PASS", len(data["samples"]), "samples", data["matched_values"], "values")


if __name__ == "__main__":
    check(RESULTS)
    macro_ports()
    ppa = read_json("ppa.json")
    groups = verify(RESULTS)
    require(ppa["power"]["suites"]["audio"]["cycles"] == groups["W11"]["cycles"], "RTL and gates")
    w11 = precision("accuracy.json")
    require(precision("accuracy_w12.json")["weight_bits"] == 12, "W12")
    require(precision("accuracy_original_weights.json")["weight_bits"] is None, "per-layer weights")
    check_predictions(w11)
    check_speech(ppa, w11)
    feedback(ppa, w11)
    finals(ppa)
    paired = check_peer()
    extra_windows(ppa, groups, paired)
    peer_power(ppa, paired)
    column_results.validate(RESULTS, ppa, paired, verify_activity)
    feedback(ppa, read_json("columns.json")["accuracy"], scaled=True)
