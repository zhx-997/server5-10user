import argparse
from collections import defaultdict
import csv
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

here = Path(__file__).resolve().parent
root = here.parents[2]
sys.path.insert(0, str(root / "reference/py"))
from rice import delta, pack, zigzag


def require(condition, subject):
    if not condition:
        raise ValueError(subject)


def load_events(path):
    rows = defaultdict(list)
    with path.open(newline="") as stream:
        for line in csv.DictReader(stream):
            rows[line["event"]].append([int(line[k]) for k in ("cycle","a","b","c","d")])
    return {name: np.asarray(values, dtype="<u8") for name, values in rows.items()}


def signed16(values):
    return np.ascontiguousarray(values, dtype="<u8").view("<i2").reshape(-1, 4)


def words32(values):
    return np.ascontiguousarray(values, dtype="<u4")


def pinned(path, digest):
    require(hashlib.sha256(path.read_bytes()).hexdigest() == digest, path)
    return np.loadtxt(path, dtype="<u4", converters=lambda field: int(field, 16))


def validate_bus(events, vectors):
    bus, replies = events["bus"], events["response"]
    read = bus[:,2] == 1
    load = ~read & (bus[:,1] < 0xa0018000)
    store = ~read & ~load
    bridge,retire=events["bridge"],events["retire"]
    require(np.array_equal(bridge[:,1:3],bus[:,1:3]),"ICB command order")
    require(np.array_equal(bridge[~read,3],bus[~read,3]) and np.all(bridge[~read,4]==15),
            "word write through the bridge")
    require(np.all(bridge[:,0]<bus[:,0]) and np.array_equal(retire[:,0],replies[:,0]+1),
            "bridge request and response timing")
    require(np.array_equal(retire[read,1],replies[read,1]) and not retire[:,2].any(),"read response order")
    require(bridge[store][0].tolist()==[17953,0xa0018000,0,0x00090028,15],"first result at bridge")
    require(len(bus)==len(replies) and not replies[:,2].any(), "SRAM responses")
    require(np.array_equal(replies[:,0], bus[:,0]+read), "ICB latency")
    require(np.array_equal(bus[:,4], ~read), "write response")
    require(len(set(bus[load,1]))==load.sum()==read.sum()==6932, "loaded words")
    memory = dict(zip(bus[load,1],bus[load,3]))
    written = dict(zip(bus[load,1],bus[load,0]))
    for q,r in zip(bus[read],replies[read],strict=True):
        require(written[q[1]] < q[0] and memory[q[1]]==r[1], "read data")
    for region, address in (("x",0xa0001000),("w",0xa0005000),("b",0xa0016000)):
        data = vectors[region]
        for i,v in enumerate(data):
            require(memory.get(address+4*i,0) == v, (region,i))
    offsets = np.arange(12672)
    expected = 0xa0018000 + 32*(offsets//792) + 512*((offsets//8)%99) + 4*(offsets%8)
    require(np.array_equal(bus[store,1],expected),"writeback order")
    ywords = words32(bus[store,3])[np.argsort(expected)]
    require(np.array_equal(ywords,vectors["y"]), "output mismatch")
    return {
        "load": words32(bus[load,:][:,[0,1,3]]),
        "read": words32(np.column_stack([bus[read,0],bus[read,1],replies[read,1]])),
        "store": words32(bus[store,:][:,[0,1,3]]),
        "bridge_store": words32(bridge[store,0]),
        "retire_store": words32(retire[store,0]),
        "bridge_load": words32(bridge[load,0]),
        "bridge_read": words32(bridge[read,0]),
        "y": ywords.view("<i2").reshape(99,256),
    }


def validate_compute(e, y):
    x, w, b = e["x"], e["w"], e["b"]
    require([len(x),len(w),len(b)]==[1600,4096,256], "bank write counts")
    require(np.array_equal(x[:,1],np.tile(np.arange(25),64)) and
            np.array_equal(x[:,2],np.repeat(np.arange(64),25)), "X bank order")
    xin = signed16(x[:,3]).reshape(64,100).T
    require(not xin[99].any(),"padded row")
    wi = np.empty((64,256),dtype="<i2")
    require(len(set(map(tuple,w[:,1:4])))==4096, "weight addresses")
    for (_,group,k,quad,_),value in zip(w,signed16(w[:,4]),strict=True):
        col = 16*int(group) + 4*int(quad)
        wi[k,col:col+4] = value
    require(np.array_equal(16*b[:,1]+b[:,2],np.arange(256)), "bias addresses")
    bias = words32(b[:,3]).view("<i4")
    pairs = e["broadcast"]
    require(np.array_equal(signed16(pairs[:,1]),xin.reshape(25,4,64).transpose(0,2,1).reshape(-1,4)),
            "four X lanes")
    require(np.array_equal(signed16(pairs[:,2]), np.tile(wi[:,:4],(25,1))), "weight broadcast")
    require(np.array_equal(signed16(pairs[:,3]), np.tile(wi[:,4:8],(25,1))), "weight broadcast")
    prod = words32(e["product"][:,1]).view("<i4")
    require(np.array_equal(prod, (xin[::4].astype("i8")*wi[:,0]).ravel()), "multiplier")
    acc = xin[:99].astype("i8") @ wi.astype("i8") + bias
    reference = np.clip(np.rint(acc/65536.),-32768,32767).astype("<i2")
    require(np.array_equal(reference,y),"25,344 fixed-point results")
    results = e["result"]
    require(np.array_equal(results[:,1]*99+results[:,2],np.arange(1584)), "tile order")
    require(np.array_equal(results[:,4],acc[:,::16].T.ravel() & ((1<<40)-1)), "40-bit sums")
    require(np.array_equal(words32(results[:,3]).view("<i2").reshape(16,99,2),
                           y.reshape(99,16,16).transpose(1,0,2)[:,:,:2]),"committed lanes")
    operand = e["operand"]
    order = np.arange(25600)
    require(np.array_equal(operand[:,1],order//1600) and
            np.array_equal(operand[:,2],4*((order//64)%25)) and
            np.array_equal(operand[:,3],order%64),"array schedule")
    return dict(x=xin[:99],w=wi,b=bias,products=prod[:64],broadcast=words32(pairs[:64,0]),
                multiply=words32(e["product"][:64,0]),operand=words32(operand[:,0].reshape(16,25,64)),
                result=words32(results[:,0].reshape(16,99)),x_emit=words32(x[:,0].reshape(64,25)),
                w_emit=words32(w[:,0].reshape(16,64,4)),compute=words32(e["compute"][:,0]))


def validate_packets(events, trace, vectors):
    words = trace["load"]
    ck = events["check"]
    ready = events["release"]
    require(len(ck)==len(ready)==17 and np.array_equal(ck[:,1],ck[:,2]),"packet checksum")
    require(np.all(ck[:,0]<ready[:,0]),"release barrier")
    ends = np.searchsorted(words[:,0],ready[:,0])
    start = 0
    for i,end in enumerate(ends):
        signature=0x5163d924
        for value in words[start:end,2]:
            signature=((signature<<5)&0xffffffff | signature>>27)^int(value)
        require(signature==ck[i,1],("signature",i))
        start=end
    require(start==len(words),"final packet")
    xpack = vectors["x"].reshape(4,1024)
    # Re-encode the first feature and all following ones to verify the cursors.
    sx=2
    padded=np.vstack((trace["x"],np.zeros((1,64),dtype=np.int16))).astype("i8")>>sx
    widths=[]
    for lane,row in enumerate(xpack):
        vals=padded[lane::4]
        key=np.array([(int(row[1+k//8])>>(4*(k%8)))&15 for k in range(64)])
        res=delta(vals)
        encoded=pack(vals.T,res.T,key[:,None],sx)
        require(np.array_equal(row[9:9+int(row[0])],encoded),("Rice payload",lane))
        q=zigzag(res[:,0])>>key[0]
        widths.append(np.where(q<4,1+q+key[0],20-sx))
    gpio=events["gpio"]
    require(len(gpio[gpio[:,2]==1])==len(words)+17,"GPIO data")
    require(len(gpio[gpio[:,2]==0])==33,"GPIO acknowledgments")
    return dict(check=words32(ck[:,:4]),release=words32(ready[:,0]),ends=words32(ends),
                gpio=words32(gpio[:,:5]),widths=np.array(widths,dtype="u1"),
                codes=xpack[:,9:25],keys=xpack[:,1]&15)


def extract(events, tasks, output):
    e = load_events(events)
    ref = json.loads((root/"analysis/stream72/accuracy.json").read_bytes())["validation_tasks"][2]
    label=json.loads((root/"reference/accuracy_provenance.json").read_bytes())[ref["sample_id"]]["label"]
    require(ref["sample_id"]==ref["layer"]==2 and label=="yes","task selection")
    vectors={k:pinned(tasks/f"layer02_{k}.hex",v) for k,v in ref["sha256"].items()}
    trace=validate_bus(e,vectors)
    trace.update(validate_compute(e,trace["y"]))
    trace.update(validate_packets(e,trace,vectors))
    require(e["launch"].tolist()==[[53,0xa0080000,0x052322c2,15,1]],"command")
    require(e["start"].tolist()==[[54,0x052322c2,0,0,0]],"engine start")
    require(np.array_equal(e["reply"][1:,0],e["poll"][:,0]+1) and
            np.array_equal(e["reply"][1:,1],e["poll"][:,1]),"CPU status")
    require(e["reply"][-1].tolist()==[44981,0,0,0,0],"CPU receipt")
    require(e["cpu_gpio"][-1].tolist()==[44991,0x10040008,1024,0,0],"completion pin")
    require(e["done"].tolist()==[[44974,0,0,1,0]], "core status")
    trace.update({k:words32(e[k]) for k in ("launch","start","poll","reply","done","cpu_gpio")})
    trace["dma"]=words32(np.column_stack([e["transfer"],e["transferred"][:,0]]))
    require(len(trace["dma"])==33 and not e["transferred"][:,2].any(),"DMA transactions")
    with (root/"analysis/stream72/gate.csv").open(newline="") as f:
        row,=[r for r in csv.DictReader(f) if r["suite"]=="audio" and r["layer"]=="2"]
    for key,v in dict(rows=4,mode=3,period=5,dispatch=e["launch"][0,0],words=len(trace["load"]),
                      first_read=trace["read"][0,0],reads=len(trace["read"]),writes=len(trace["store"]),
                      load_end=trace["load"][-1,0],cycles=trace["store"][-1,0],acks=33).items():
        require(int(row[key])==v,key)
    np.savez_compressed(output,**trace)
    print("Stream72: 53 -> 10286 -> 34990 -> 44971, status 44981, GPIO 44991.")
    print("Verified 17 packets, 26536 SRAM requests, 25600 array issues, 25344 INT16 results.")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("events",type=Path)
    p.add_argument("tasks",type=Path)
    p.add_argument("output",type=Path)
    args=p.parse_args()
    extract(args.events,args.tasks,args.output)
