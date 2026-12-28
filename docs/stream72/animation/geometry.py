import argparse
import hashlib
import json
from pathlib import Path

import klayout.db as db
import klayout.lay as lay
import numpy as np


GDS_HASH = "fefd0b03ffe6dedcd4d5a9baae90b9bf30fefed8e98d876d2541770eae3ec973"
# Bottom elevations and metal thicknesses in micrometres, from
# NangateOpenCellLibrary.tech.lef. Vias occupy the intervening gaps.
METALS = [(0.37,0.13),(0.62,0.14),(0.88,0.14),(1.14,0.28),(1.71,0.28),(2.28,0.28)]


def die_box(obj):
    b = obj.dbbox()
    return [round(v,5) for v in (b.left,b.bottom,b.width(),b.height())]


def cutout(layout,top,pin,number,dest):
    u=layout.dbu
    x,y=pin
    clip=db.DBox(x-11,y-8,x+11,y+8).to_itype(u)
    region=db.Region(clip)
    levels=[]
    for j,(z,h) in enumerate(METALS):
        levels.append((z,h))
        if j+1<len(METALS):
            levels.append((z+h,METALS[j+1][0]-z-h))
    shapes=[]
    for k in range(len(levels)):
        index=layout.layer(11+k,0)
        local=db.Region(top.begin_shapes_rec_overlapping(index,clip)) & region
        shapes.append(local.merged())

    # Trace only conductors connected inside this crop. Do not bridge gaps
    # on adjacent metals unless the GDS also has a via at that point.
    active=[db.Region() for _ in shapes]
    contact=db.Region(db.DBox(x-.015,y-.015,x+.015,y+.015).to_itype(u))
    active[number-11]=shapes[number-11].interacting(contact)
    if active[number-11].is_empty():
        raise ValueError(("pin missing",pin))
    while True:
        areas=[r.area() for r in active]
        for i,metal in enumerate(shapes):
            adjacent=db.Region()
            if i:
                adjacent+=active[i-1]
            if i+1<len(shapes):
                adjacent+=active[i+1]
            active[i]=(active[i]+metal.overlapping(adjacent)).merged()
        if areas==[r.area() for r in active]:
            break
    rects=[]
    for i,(all_shapes,selected) in enumerate(zip(shapes,active,strict=True)):
        z,h=levels[i]
        for state,data in enumerate((all_shapes-selected, selected)):
            parts=data.decompose_trapezoids_to_region()
            parts.merged_semantics=False
            area=0
            for shape in parts.each():
                if not shape.is_box():
                    raise ValueError(("non-Manhattan shape",i))
                q=shape.bbox()
                area+=q.area()
                rects.append([q.left*u-x,q.bottom*u-y,z,q.width()*u,q.height()*u,h,i,state])
            if area!=data.area():
                raise ValueError("cutout area mismatch")
    values=np.asarray(rects,dtype="<f4")
    np.savez_compressed(dest, boxes=values, center=np.asarray(pin,dtype="f8"))
    print("CROP",dest.name,pin,len(rects),"selected",int(values[:,7].sum()),
          "layers",[n+11 for n,r in enumerate(active) if not r.is_empty()],flush=True)


def main(gds,palette,out):
    with gds.open("rb") as stream:
        if hashlib.file_digest(stream,"sha256").hexdigest()!=GDS_HASH:
            raise ValueError("The coordinates belong to the published routed top-level GDS.")
    out.mkdir(exist_ok=True,parents=True)
    view=lay.LayoutView()
    for k,v in (("grid-visible","false"),("text-visible","false"),
                ("ghost-cells-visible","false"),("min-inst-label-size","10000")):
        view.set_config(k,v)
    ident=view.load_layout(str(gds))
    layout=view.active_cellview().layout()
    top=layout.top_cell()
    if top.name!="kwt_e203_soc_top":
        raise ValueError(top.name)
    tile,=[m for m in top.each_inst() if m.cell.name=="fc1_bridge"]
    bx,by,bw,bh=die_box(tile)
    columns=[m for m in tile.cell.each_inst() if m.cell.name=="fc1_column"]
    banks=[m for m in tile.cell.each_inst() if m.cell.name.startswith("fakeram45_")]
    system=[m for m in top.each_inst() if m.cell.name=="fakeram45_1024x32"]
    if (len(columns),len(banks),len(system))!=(16,72,256):
        raise ValueError("unexpected macro population")
    # SRAM names are present but their cell definitions have no polygons.
    # Their physical rectangles come from placement.tcl, not the empty cells.
    macro=dict(bridge=die_box(tile),columns=sorted(map(die_box,columns)),
               banks=len(banks),system=len(system))
    macro["unit"]="um"
    macro["gds_sha256"]=GDS_HASH
    (out/"macros.json").write_text(json.dumps(macro,indent=2)+"\n")
    print("TOP",macro["bridge"],len(columns),len(banks),len(system),flush=True)
    # Centers of metal5 c_data[1] and metal6 m_data[3] in fc1_bridge.lef.
    cutout(layout,top,(bx+.07,by+923.51),19,out/"command.npz")
    cutout(layout,top,(bx+197.775,by+1479.93),21,out/"write.npz")
    view.select_cell(top.cell_index(),ident)
    view.max_hier()
    view.load_layer_props(str(palette),False)

    def render(name,box,numbers,size):
        found=set()
        for entry in view.each_layer():
            entry.visible=entry.source_datatype==0 and entry.source_layer in numbers
            if entry.visible:
                found.add(entry.source_layer)
        if set(numbers)!=found:
            raise ValueError((name,numbers,found))
        region=db.DBox(*box)
        view.resize(size,size)
        view.zoom_box(region)
        view.save_image_with_options(str(out/f"{name}.png"),size,size,1,3,1.,region,False)
        print("KLAYOUT",name,size,region,flush=True)

    render("die",(0,0,3480,3480),[13,15,19],4096)
    render("core",(bx,by,bx+bw,by+bh),[13,15,19],3072)
    render("upper",(0,0,3480,3480),[21,23,25,27,29],3072)
    x,y,w,h=sorted(map(die_box,columns),key=lambda b:(b[1],b[0]))[0]
    render("column",(bx+x,by+y,bx+x+w,by+y+h),[11,13,15,17,19],2048)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("gds",type=Path)
    p.add_argument("palette",type=Path)
    p.add_argument("out",type=Path)
    a=p.parse_args()
    main(a.gds,a.palette,a.out)
