import argparse
import csv
import itertools
from pathlib import Path
from runpy import run_path

# Most significant field first, matching the three bind instances.
pins = {
    "kwt_nice_core": [
        ("nice_rst_n",1), ("nice_req_valid",1), ("nice_req_inst",32), ("nice_req_rs1",32),
        ("nice_req_rs2",32), ("nice_rsp_ready",1), ("nice_icb_cmd_ready",1),
        ("nice_icb_rsp_valid",1), ("nice_icb_rsp_rdata",32), ("nice_icb_rsp_err",1)],
    "kwt_system_ingress": [
        ("rst_n",1), ("host_valid",1), ("host_read",1), ("host_take",1),
        ("host_addr",32), ("host_data",32), ("host_mask",4), ("cpu_valid",1),
        ("cpu_read",1), ("cpu_take",1), ("cpu_addr",32), ("cpu_data",32),
        ("cpu_mask",4), ("bus_ready",1), ("bus_rsp",1), ("bus_err",1), ("bus_result",32)],
    "kwt_shared_sram": [
        ("rst_n",1), ("cmd_valid",1), ("cmd_read",1), ("cmd_addr",32),
        ("cmd_wdata",32), ("cmd_wmask",4), ("rsp_ready",1)]}


def counts(stream, layer, length, width):
    # One byte column per 8 signals. Count bits for each within-byte offset.
    size = (width+7)//8
    buf = bytearray()
    for expected in range(length):
        record = next(stream)
        tag, cycle, vector = record.split()
        if int(tag)!=layer or int(cycle)!=expected:
            raise ValueError(f"bad interval at {layer}/{expected}: {record}")
        buf.extend(int(vector,16).to_bytes(size,"little"))
    mask = int.from_bytes(b"\x01"*length,"little")
    for i in range(size):
        levels = int.from_bytes(buf[i::size],"little")
        edges = (levels ^ (levels>>8)) & ((1<<(8*(length-1)))-1)
        for j in range(min(8, width-8*i)):
            yield ((levels & (mask<<j)).bit_count(), (edges & (mask<<j)).bit_count())


def summarize(path, block, fields, tasks):
    names = [f"{name}[{k}]" if w!=1 else name for name,w in reversed(fields) for k in range(w)]
    width = len(names)
    ones, flips, cycles = [0]*width,[0]*width,0
    for label in ("worst","base"):
        with (path/f"{label}-{block}.samples").open("rb") as src:
            groups = itertools.groupby(src, key=lambda row:int(row.split(maxsplit=1)[0]))
            for layer, length in enumerate(tasks[label][0]):
                idx, stream = next(groups)
                if idx!=layer:
                    raise ValueError(f"missing layer {layer}")
                for i,(high,changes) in enumerate(counts(stream,layer,length,width)):
                    ones[i]+=high
                    flips[i]+=changes
                cycles+=length
            if next(groups,None) is not None:
                raise ValueError("extra layer")
    if not any(flips) or ones[-1]!=cycles:
        raise ValueError(f"invalid activity {block}")
    with (path/f"{block}.csv").open("w",newline="") as stream:
        writer=csv.writer(stream,lineterminator="\n")
        writer.writerow(("port","cycles","high","edges"))
        writer.writerows((n,cycles,h,e) for n,h,e in zip(names,ones,flips))
    with (path/f"{block}.tcl").open("w") as out:
        print(f"# {block} samples={cycles} tasks=24 ports={width}",file=out)
        for name,high,edges in zip(names,ones,flips):
            print(f"set_power_activity -input_ports [get_ports {{{name}}}] "
                  f"-activity {edges/cycles:.10g} -duty {high/cycles:.10g}",file=out)
    print("FC1_ACTIVITY",block,"cycles",cycles,"bits",width,"toggles",sum(flips))
    print("FC1_COUNTS",block,cycles,",".join(f"{a}/{b}" for a,b in zip(ones,flips)))


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("log",type=Path)
    cli.add_argument("samples",type=Path)
    args=cli.parse_args()
    tasks=run_path(str(Path(__file__).resolve().parents[1]/"fc1/compare.py"))["parse"](args.log)
    for block,fields in pins.items():
        summarize(args.samples,block,fields,tasks)
