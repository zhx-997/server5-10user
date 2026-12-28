import csv
import json
from pathlib import Path
import re

import moderngl as gl
import numpy as np
from PIL import Image

from plate import count

here=Path(__file__).resolve().parent


def normal(v):
    return v/np.linalg.norm(v)


def look(pos,center):
    back=normal(pos-center)
    right=normal(np.cross([0,0,1],back))
    up=np.cross(back,right)
    m=np.eye(4)
    m[:3,:3]=[right,up,back]
    m[:3,3] = -m[:3,:3] @ pos
    return m


def camera(center,span,azimuth,elevation,atx,aty):
    a,b=np.radians([azimuth,elevation])
    center=np.asarray(center)
    radius=span*2.35
    pos=center+radius*np.array([np.sin(a)*np.cos(b),-np.cos(a)*np.cos(b),np.sin(b)])
    near,far=radius*.15,radius*3
    m=np.zeros((4,4))
    m[0,0]=2*radius/span*9/16
    m[1,1]=2*radius/span
    m[0,2]=1-atx/800
    m[1,2]=aty/450-1
    m[2,2]=-(far+near)/(far-near)
    m[2,3]=-2*far*near/(far-near)
    m[3,2]=-1
    return m @ look(pos,center),pos


def project(vp,xyz):
    a = vp @ np.array([*xyz,1.])
    x,y=a[:2]/a[3]
    return (800*(x+1),450*(1-y))


def cube():
    vertices=[]
    for i in range(3):
        for l in (0,1):
            n=[0,0,0]
            n[i]=l*2-1
            for x,y in ((0,0),(1,0),(1,1),(1,1),(0,1),(0,0)):
                coords=[0,0,0]
                coords[i]=l
                coords[(i+1)%3]=x if l else y
                coords[(i+2)%3]=y if l else x
                vertices.append(coords+n)
    return np.asarray(vertices,dtype="f4")


def placements(folder):
    meta=json.loads((folder/"macros.json").read_bytes())
    if meta["gds_sha256"]!="fefd0b03ffe6dedcd4d5a9baae90b9bf30fefed8e98d876d2541770eae3ec973":
        raise ValueError("Unexpected layout version")
    bridge=meta["bridge"]
    boxes=[[0,0,-100,3480,3480,100,0,0]]
    points={}
    columns=[]
    for sub,name in enumerate(("kwt_e203_soc_top","fc1_bridge")):
        with (folder/(name+".tsv")).open(newline="") as f:
            for rec in csv.DictReader(f,delimiter="\t"):
                cell=rec["cell"]
                label=rec["instance"].replace(chr(92),"")
                x,y,w,h=(float(rec[key]) for key in ("x","y","width","height"))
                if cell=="fc1_bridge":
                    if not np.allclose(bridge,[x,y,w,h],atol=.001,rtol=0):
                        raise ValueError("bridge bounds")
                    continue
                digits=[int(k) for k in re.findall(r"\[(\d+)\]",label)]
                if sub:
                    if cell=="fc1_column":
                        kind,idx=7,digits[0]
                        columns.append([x,y,w,h])
                    elif "stripe" in label:
                        kind,idx=4,digits[0]
                    elif "weights" in label:
                        kind,idx=5,digits[0]
                    elif "outputs" in label:
                        kind,idx=6,digits[0]
                    else:
                        raise ValueError(label)
                    x+=bridge[0]
                    y+=bridge[1]
                elif "u_shared_sram" in label:
                    kind,idx=1,digits[0]
                elif "itcm" in label:
                    kind,idx=2,digits[0]*2+digits[1]
                elif "dtcm" in label:
                    kind,idx=3,digits[0]
                else:
                    raise ValueError(label)
                boxes.append([x,y,0,w,h,1.3,kind,idx])
                points.setdefault((kind,idx),(x+.5*w,y+.5*h,1.3))
    if len(boxes)!=345 or not np.allclose(sorted(columns),meta["columns"],atol=.001,rtol=0):
        raise ValueError("GDS and ODB placements disagree")
    first=sorted(columns,key=lambda c:(c[1],c[0]))[0]
    first[0]+=bridge[0]
    first[1]+=bridge[1]
    return np.asarray(boxes,dtype="f4"),bridge,first,points


class Chip:
    def __init__(self,folder,width,height,trace,samples=4):
        self.w,self.h=width,height
        self.d=trace
        boxes,self.bridge,self.column,self.points=placements(folder)
        c=self.ctx=gl.create_standalone_context(require=330)
        c.enable(gl.CULL_FACE|gl.DEPTH_TEST)
        c.depth_func="<="
        self.ms=c.framebuffer([c.renderbuffer((width,height),4,samples=samples)],
                              c.depth_renderbuffer((width,height),samples=samples))
        self.color=c.texture((width,height),4)
        self.color.repeat_x=False
        self.color.repeat_y=False
        self.fb=c.framebuffer([self.color])
        self.display=c.simple_framebuffer((width,height))
        self.finish=c.program(vertex_shader="""#version 330
            out vec2 uv;
            void main(){
                uv=vec2((gl_VertexID << 1) & 2,gl_VertexID & 2);
                gl_Position=vec4(uv*2.-1.,0.,1.);
            }""",fragment_shader=(here/"finish.frag").read_text(encoding="utf-8"))
        self.fullscreen=c.vertex_array(self.finish,[])
        self.program=c.program(vertex_shader=(here/"solid.vert").read_text(encoding="utf-8"),
                               fragment_shader=(here/"solid.frag").read_text(encoding="utf-8"))
        self.depth=c.program(vertex_shader="""#version 330
            in vec3 corner; in vec3 origin; in vec3 extent;
            uniform mat4 lightVP;
            void main(){ gl_Position=lightVP*vec4(origin+corner*extent,1.); }
            """,fragment_shader="""#version 330
            void main() {}
            """)
        self.mesh=[]
        self.positions=[]
        vbo=c.buffer(cube().tobytes())
        local=[]
        for name,limit in (("command",8),("write",10)):
            with np.load(folder/(name+".npz"),allow_pickle=False) as items:
                geometry=items["boxes"]
                self.positions.append(items["center"])
            values=geometry[geometry[:,6]<=limit]
            local.append(np.vstack([[-11,-8,.25,22,16,.11,-1,0],values]))
        for array in (boxes,*local):
            instances=c.buffer(np.asarray(array,dtype="f4").tobytes())
            main=c.vertex_array(self.program,[(vbo,"3f 3f","corner","side"),
                      (instances,"3f 3f 2f /i","origin","extent","identity")])
            shadow=c.vertex_array(self.depth,[(vbo,"3f 12x","corner"),
                      (instances,"3f 3f 8x /i","origin","extent")])
            self.mesh.append((main,shadow,len(array)))
        self.maps=[]
        for i,name in enumerate(("die","core","upper","column")):
            with Image.open(folder/f"{name}.png") as im:
                pixels=im.convert("RGB").transpose(Image.Transpose.FLIP_TOP_BOTTOM)
            tex=c.texture(pixels.size,3,pixels.tobytes())
            tex.build_mipmaps()
            tex.repeat_x=False
            tex.repeat_y=False
            tex.filter=(gl.LINEAR_MIPMAP_LINEAR,gl.LINEAR)
            tex.anisotropy=4
            tex.use(i)
            self.program[("dieMap","coreMap","highMap","colMap")[i]].value=i
            self.maps.append(tex)
        self.program["core"].value=tuple(self.bridge)
        self.program["column0"].value=tuple(self.column)
        self.program["shadeMap"].value=4
        self.shadows=[]
        for i in (1,2):
            shadow=c.depth_texture((2048,2048))
            shadow.repeat_x=False
            shadow.repeat_y=False
            shadow.compare_func="<="
            buf=c.framebuffer(depth_attachment=shadow)
            eye=np.array([-15.,-12.,30.])
            vp=np.diag([1/14.,1/14.,-1/28.,1.])
            vp[2,3]=-np.linalg.norm(eye)/28.
            vp = vp @ look(eye,np.zeros(3))
            self.depth["lightVP"].write(vp.T.astype("f4").tobytes())
            self.program["lightVP"].write(vp.T.astype("f4").tobytes())
            buf.use()
            buf.clear(depth=1.)
            self.mesh[i][1].render(vertices=36,instances=self.mesh[i][2])
            self.shadows.append(shadow)

    def draw(self,view,t,cycle,center,span,yaw,tilt,x,y,pulse):
        vp,eye=camera(center,span,yaw,tilt,x,y)
        self.vp=vp
        prog=self.program
        prog["view"].value=view
        prog["vp"].write(vp.T.astype("f4").tobytes())
        prog["eye"].value=tuple(eye)
        prog["clock"].value=float(t)
        prog["phase"].value=float(pulse)
        d=self.d
        def bank(a):
            n=count(a[:,0],cycle)-1
            return int(a[n,1]>>12)&127 if n>=0 and cycle-int(a[n,0])<=28 else -1
        prog["marks"].value=(bank(d.load),bank(d.read),bank(d.store),.64 if cycle<=53 else .0)
        group=count(d.compute,cycle)-1
        page=group%2 if group>=0 else 0
        on=group>=0 and cycle<=d.result[group,-1]
        activity=[0.]*4
        for idx in range(16):
            if d.w_emit[idx,0,0]<=cycle<=d.w_emit[idx,-1,-1]:
                activity[idx%2]=.78
            if d.writes[idx,0]<=cycle<=d.writes[idx,-1]:
                activity[2+idx%2]=.90
        if on:
            if cycle<=d.operand[group,-1,-1]:
                activity[page]=1.
            if cycle>=d.result[group,0]:
                activity[page+2]=.72
        prog["pages"].value=tuple(activity)
        prog["clockState"].value=(float(10477<=cycle<=15471 or on),
            float(15527<=cycle<=44162),float(on and cycle>=16408),float(on))
        self.shadows[max(0,view-1)].use(4)
        for i,tex in enumerate(self.maps):
            tex.use(i)
        self.ctx.enable(gl.DEPTH_TEST|gl.CULL_FACE)
        self.ms.use()
        self.ms.clear(.025,.045,.073,1.)
        self.mesh[view][0].render(vertices=36,instances=self.mesh[view][2])
        self.ctx.copy_framebuffer(self.fb,self.ms)
        self.ctx.disable(gl.DEPTH_TEST|gl.CULL_FACE)
        self.color.build_mipmaps(max_level=6)
        self.color.use(0)
        self.finish["original"].value=0
        self.finish["closeup"].value=view
        self.finish["focus"].value=(x/1600.,1.-y/900.)
        self.display.use()
        self.fullscreen.render(vertices=3)
        a=self.display.read(components=4,alignment=1)
        return np.frombuffer(a,dtype="u1").reshape(self.h,self.w,4)[::-1].copy()
