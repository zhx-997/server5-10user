import csv
import json
import math
from pathlib import Path
import re

import numpy as np

from objects import block, blocks, emission, entity, film, frame, path, softbox, surface, text, tube


GEOM=Path(__file__).resolve().parents[1]/"geometry"
SIDE=3.48
TOP=6.4
FACE=7.36


def placements():
    meta=json.loads((GEOM/"macros.json").read_bytes())
    if meta["gds_sha256"]!="fefd0b03ffe6dedcd4d5a9baae90b9bf30fefed8e98d876d2541770eae3ec973":
        raise ValueError("routed die")
    gx,gy,gw,gh=meta["bridge"]
    result={}
    cols=[]
    for local,name in enumerate(("kwt_e203_soc_top","fc1_bridge")):
        with (GEOM/(name+".tsv")).open(newline="") as f:
            for rec in csv.DictReader(f,delimiter="\t"):
                instance=rec["instance"].replace(chr(92),"")
                x,y,w,h=[float(rec[k]) for k in ("x","y","width","height")]
                ids=[int(s) for s in re.findall(r"\[(\d+)\]",instance)]
                if local:
                    if rec["cell"]=="fc1_column":
                        key=("col",ids[0])
                        cols.append([x,y,w,h])
                    elif ".stripe" in instance:
                        key=("x",ids[0])
                    elif "weights" in instance:
                        key=("w",ids[0]*16+ids[1])
                    elif "outputs" in instance:
                        key=("y",ids[0]*16+ids[1])
                    else:
                        raise ValueError(instance)
                    x+=gx
                    y+=gy
                elif rec["cell"]=="fc1_bridge":
                    if [x,y,w,h]!=meta["bridge"]:
                        raise ValueError("bridge mismatch")
                    key=("core",0)
                elif "u_shared_sram" in instance:
                    key=("shared",ids[0])
                elif "itcm" in instance:
                    key=("itcm",2*ids[0]+ids[1])
                elif "dtcm" in instance:
                    key=("dtcm",ids[0])
                else:
                    raise ValueError(instance)
                if key in result:
                    raise ValueError(key)
                result[key]=((x+w/2)/1000-SIDE/2,(y+h/2)/1000-SIDE/2,w/1000,h/1000)
    if len(result)!=345 or not np.allclose(sorted(cols),meta["columns"],atol=.001,rtol=0):
        raise ValueError("macro geometry")
    return result


def rim(items,x,y,w,h,z,a,b):
    items.extend([(x,y-h/2,z,w+a,a,b),(x,y+h/2,z,w+a,a,b),
                  (x-w/2,y,z,a,h-a,b),(x+w/2,y,z,a,h-a,b)])


def layout(m,region,assets):
    # Coordinates in this view are millimetres. Only the macro outlines are
    # available for the abstract SRAMs. They have no invented bit-cell detail.
    from objects import printed
    places=placements()
    base=surface("Silicon side",(.072,.083,.098),.83,.145)
    block("Die",(0,0,FACE-.146),(SIDE,SIDE,.291),base,.009)
    for i in range(3):
        frame("Die edge",(0,0,FACE-.011-.012*i),(SIDE+.001,SIDE+.001),(SIDE-.019,SIDE-.019),
              .003,m["satin"] if i!=1 else m["gold"],.0004)
    large=region in ("die","array","memory","package","bonds","stripes","buffers")
    bg=printed("GDS M2 M3 M5",GEOM/"die.png",.35,(.014,.026,.047),.75,.31,relief=.00075)
    film("Top routing",(0,0,FACE),SIDE,SIDE,bg)
    bx,by,bw,bh=places["core",0]
    if large:
        fg=printed("Bridge routing",GEOM/"core.png",.30,(.005,.014,.028),.78,.28,relief=.00045)
        film("FC1 interconnect",(bx,by,FACE+.0007),bw,bh,fg)
    if region in ("array","buffers"):
        column=printed("Column routing",GEOM/"column.png",.27,(.005,.014,.029),.72,.21,relief=.00025)
    edge=surface("Integrated metal",(.33,.58,.68),.74,.18,(.13,.34,.54),.30)
    outline=surface("Compute aperture",(.88,.64,.34),.86,.22,(1.,.49,.11),.8)
    pulse=surface("Decode",(.46,.71,.76),.73,.23,(.20,.98,1.),.2)
    assets["compute"]=outline
    assets["decode"]=pulse
    assets["banks"]={}
    pads=[]
    steel=[]
    decode=[]
    compute=[]
    for (kind,i),(x,y,w,h) in places.items():
        if kind=="core":
            rim(steel,x,y,w,h,FACE+.00155,.0048,.0011)
        elif kind=="col":
            if region in ("array","buffers"):
                film(f"Column {i}",(x,y,FACE+.00185),w,h,column)
            rim(compute,x,y,w,h,FACE+.0029,.0038,.0016)
        else:
            if (region=="stripes" and kind=="x") or (region=="buffers" and kind in ("w","y")):
                # Each outline is tied to one ODB memory boundary.
                bank=surface(f"Bank {kind} {i}",(.26,.15,.046),.81,.19,(1.,.48,.085),.02)
                frame(f"Bank rim {kind} {i}",(x,y,FACE+.0031),(w,h),(w-.010,h-.010),
                      .0025,bank,.0004)
                assets["banks"][kind,i]=bank
            elif kind=="x" or (kind=="w" and i<16):
                rim(decode,x,y,w,h,FACE+.00235,.003,.0014)
            elif region=="memory" and kind=="shared" and 24<=i<=36:
                selected=surface(f"Output bank {i}",(.56,.29,.08),.84,.24,(1.,.52,.13),.04)
                frame(f"Y destination {i}",(x,y,FACE+.0032),(w,h),(w-.011,h-.011),
                      .0025,selected,.0003)
                assets["banks"][i]=selected
            else:
                rim(steel,x,y,w,h,FACE+.0024,.0019,.001)
            pads.append((x,y,FACE+.0014,w-.003,h-.003,.0011))
    for name,items,metal in (("Macro outlines",steel,edge),("FC1 columns",compute,outline),
                             ("Input and W",decode,pulse)):
        blocks(name,items,metal)
    blocks("Memory footprints",pads,surface("Memory roof",(.024,.065,.096),.74,.20))
    if large:
        upper=printed("Upper metal",GEOM/"upper.png",.23,(.001,.001,.001),.8,.27)
        tree=upper.node_tree
        bs=tree.nodes["Principled BSDF"]
        img=next(n for n in tree.nodes if n.type=="TEX_IMAGE")
        trans=tree.nodes.new("ShaderNodeBsdfTransparent")
        mix=tree.nodes.new("ShaderNodeMixShader")
        low=tree.nodes.new("ShaderNodeMath")
        low.operation="MULTIPLY"
        low.inputs[1].default_value=.57
        tree.links.new(img.outputs["Color"],low.inputs[0])
        tree.links.new(low.outputs[0],mix.inputs[0])
        tree.links.new(trans.outputs[0],mix.inputs[1])
        tree.links.new(bs.outputs[0],mix.inputs[2])
        tree.links.new(mix.outputs[0],tree.nodes["Material Output"].inputs["Surface"])
        film("Upper layers",(0,0,FACE+.0048),SIDE,SIDE,upper)
    with np.load(GEOM.parent/"trace.npz",allow_pickle=False) as trace:
        assets["writes"]=trace["store"].astype("i8")
        if region=="stripes":
            assets["emit"]=trace["x_emit"][0].astype("i8")
        if region=="buffers":
            for field in ("compute","dma","result"):
                assets[field+"_events"]=trace[field].astype("i8")
    assets["points"]=places


def package(m,region,assets):
    # A cutaway carrier, lid and bond wires illustrate scale. These are
    # presentation geometry rather than an I/O pad plan or packaging drawing.
    block("Ceramic base",(0,0,6.695),(10.6,10.6,.49),m["cap"],.085)
    block("Die attach",(0,0,7.0025),(3.80,3.80,.125),m["satin"],.022)
    frame("Carrier shelf",(0,0,7.043),(10.58,10.58),(4.12,4.12),.25,m["frame"],.027)
    frame("Seal band",(0,0,7.365),(10.47,10.47),(9.27,9.27),.465,m["steel"],.027)
    frame("Seal ring",(0,0,7.593),(10.25,10.25),(9.44,9.44),.012,m["gold"],.002)
    frame("Wire land",(0,0,7.19),(4.11,4.11),(3.565,3.565),.27,m["cap"],.018)
    frame("Guard ring",(0,0,7.328),(4.06,4.06),(4.01,4.01),.007,m["gold"],.001)
    layout(m,region,assets)
    lands=[]
    contacts=[]
    leads=[]
    wires=[]
    for side in range(4):
        def point(x,y,z):
            for _ in range(side):
                x,y=-y,x
            return (x,y,z)
        def strip(x,y,z,w,h,d):
            return (*point(x,y,z),*((h,w) if side%2 else (w,h)),d)
        for i in range(24):
            x=(i-11.5)*.147
            xo=(i-11.5)*.282
            lands.append(strip(x,-1.886,7.331,.081,.123,.017))
            lands.append(strip(x,-1.788,7.334,.033,.110,.010))
            lands.append(strip(xo,-3.84,7.179,.158,.92,.021))
            wires.append([point(x,-1.887,7.34),point(x,-1.91,7.414),
                          point(.88*x+.12*xo,-2.12,7.526),
                          point(.51*x+.49*xo,-2.805,7.433),
                          point(xo,-3.71,7.190)])
        for i in range(16):
            x=(i-7.5)*.612
            contacts.append(strip(x,-5.395,6.428,.377,.93,.051))
            leads.append(strip(x,-5.385,6.516,.305,.638,.112))
    blocks("Bond pads",lands,m["gold"],.004,steps=2)
    blocks("Land pattern",contacts,m["gold"],.017,steps=2)
    blocks("Castellations",leads,m["tin"],.031,steps=3)
    for pts in wires:
        path("Gold wire",pts,.0102,m["gold"],segments=3)
        if region in ("bonds","die","package"):
            tube("Bond foot",pts[0],.026,.031,m["gold"],edge=.007,steps=24)
            heel=block("Wedge",pts[-1],(.052,.092,.016),m["gold"],.004)
            if abs(pts[-1][0])>abs(pts[-1][1]):
                heel.rotation_euler.z=math.pi/2
    lid=entity("Removable lid",None,(0,0,7.60))
    assets["lid"]=lid
    block("Cap",(0,0,.217),(10.44,10.44,.434),m["cap"],.094,lid)
    frame("Cap chamfer",(0,0,.14),(10.46,10.46),(10.37,10.37),.066,m["satin"],.009,lid)
    frame("Cap marking",(0,0,.435),(9.56,9.56),(9.515,9.515),.004,m["etched"],.001,lid)
    tube("Index dot",(-4,-3.99,.438),.225,.01,m["etched"],edge=.004,parent=lid)
    text("Part name","Stream72",(0,.735,.439),1.29,m["etched"],lid)
    text("Architecture","KWT-1   /   E203",(0,-.51,.439),.526,m["etched"],lid)
    text("Function","FC1     4 x 16",(0,-1.42,.439),.423,m["etched"],lid)


def animate_regions(assets,region,u):
    if region=="package":
        w=min(1,max(0,(u-.155)/.71))
        w=w*w*(3-2*w)
        lid=assets["lid"]
        lid.location=(.35*w,11*w*w,7.60+9.7*w)
        lid.rotation_euler=(.18*w,-.14*w,.064*w)
    elif region not in ("bench","features"):
        for part in assets["lid"].children:
            part.hide_render=True
    glow=.065
    if region=="array":
        glow=.18+.45*math.sin(math.pi*u)**2
    emission(assets["compute"],glow)
    emission(assets["decode"],.1+.52*math.sin(math.pi*u)**2 if region=="die" else .08)
    if region=="memory":
        writes=assets["writes"]
        clock=np.interp(u,[0,.43,.96,1.],[writes[0,0],writes[791,0],writes[-1,0],writes[-1,0]])
        n=np.searchsorted(writes[:,0],clock,side="right")
        for j,mat in assets["banks"].items():
            # A bank remains marked after its first write in this view.
            touched=(((writes[:n,1]>>12)&127)==j).any()
            emission(mat,.70 if touched else .04)
    if region=="stripes":
        # Hold the first two and last writes of k=0 to expose the lane mask.
        event=assets["emit"]
        index=0 if u<.33 else 1 if u<.66 else 24
        if not event[0]<event[1]<event[24]:
            raise ValueError("Input write order")
        for (_,j),mat in assets["banks"].items():
            on=(j//4==index%2 and (index!=24 or j<3))
            emission(mat,1.3 if on else .018)
    if region=="buffers":
        clock=np.interp(u,[0,.15,.40,.69,.86,1.],[16335,17188,17949,18940,19797,20600])
        group=int(np.searchsorted(assets["compute_events"],clock,side="right"))-1
        if not 0<=group<=2:
            raise ValueError(group)
        result=assets["result_events"][group]
        dma=assets["dma_events"]
        for (kind,i),mat in assets["banks"].items():
            page=i//16
            calc=page==group%2 and clock<=result[-1] and (kind=="w" or clock>=result[0])
            transfer=any(start<=clock<=end and params and pg%2==page and write==(kind=="y")
                         for start,write,params,pg,_,end in dma)
            emission(mat,1.15 if transfer else .56 if calc else .018)


def interconnect(region,assets):
    name="command" if region=="control" else region
    with np.load(GEOM/f"{name}.npz",allow_pickle=False) as data:
        rects=data["boxes"]
    # Local coordinates are micrometres. Render an open cross-section with
    # overlying levels removed above the pin layer.
    cap=8 if region in ("control","c_rsp") else 10
    rects=rects[rects[:,6]<=cap]
    # On the exposed cuts, retain the selected interconnect above the cut plane.
    background={"c_ready":4,"p_valid":4,"m_ready":6}.get(region,cap)
    rects=rects[(rects[:,6]<=background)|(rects[:,7]==1)]
    palette=[(.27,.28,.31),(.63,.36,.18),(.27,.30,.33),(.54,.31,.18),
             (.36,.41,.44),(.68,.40,.21),(.54,.55,.56),(.65,.38,.14),
             (.32,.38,.46),(.72,.45,.27),(.52,.56,.60)]
    selected=[]
    for lev in range(cap+1):
        vals=rects[rects[:,6]==lev]
        mesh=[]
        for x,y,z,w,h,d,layer,highlight in vals:
            (selected if highlight else mesh).append((x+w/2,y+h/2,z+d/2,w,h,d))
        if mesh:
            mat=surface(f"Interconnect {lev}",palette[lev],.88,.21 if lev%2 else .29,grain=210)
            blocks(f"Conductors {lev}",mesh,mat,.008 if lev<5 else .014,steps=5)
    gold=surface("Selected conductor",(.93,.49,.175),.92,.21,(1.,.34,.052),.08,grain=130)
    bump=next(n for n in gold.node_tree.nodes if n.type=="BUMP")
    bump.inputs["Distance"].default_value=.003
    assets["pin"]=gold
    blocks("Selected net",selected,gold,.008,steps=4)
    block("Cross-section",(0,0,.19),(22,16,.30),surface("Base",(.01,.019,.044),.54,.32),.013)
    softbox("Pearl",(-3,4.3,7.8),(0,0,.8),(1,.97,.90),394,10.,2.8)
    softbox("Silver",(9,-4,4.2),(0,0,1.4),(.56,.81,1.),460,2.2,9.6)
    softbox("Rim",(-8,0,3),(0,0,1.5),(.50,.73,1.),390,.76,10.)
    softbox("Overhead",(-.3,-.7,12),(0,0,0),(.94,.96,1.),352,10.,10.)
    softbox("Fill",(-.1,-5,.5),(0,0,1.),(1.,.96,.86),88,7.,1.65)
    assets["strip"]=softbox("Scan",(0,7,5),(0,0,1.),(1.,.92,.78),127,1.6,10.)
