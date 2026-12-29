import math
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector


UP = (0, 0, 1)
FRONT = (0, -1, 0)


def entity(name, data, pos=(0, 0, 0), parent=None, material=None):
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent
    obj.location = pos
    if material is not None:
        data.materials.append(material)
    return obj


def surface(name, color, metal=.0, rough=.34, glow=None, power=0., grain=0.):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    graph = mat.node_tree
    bsdf = graph.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Roughness"].default_value = rough
    if glow is not None:
        bsdf.inputs["Emission Color"].default_value = (*glow, 1)
        bsdf.inputs["Emission Strength"].default_value = power
    if grain:
        tex = graph.nodes.new("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value = grain
        tex.inputs["Detail"].default_value = 1.8
        tex.inputs["Roughness"].default_value = .62
        bump = graph.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = .20
        bump.inputs["Distance"].default_value = .012
        graph.links.new(tex.outputs["Fac"], bump.inputs["Height"])
        graph.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def emission(mat, strength):
    mat.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = strength


def printed(name, image_path, light, tint, metal=.5, rough=.28, frames=0, relief=0.):
    path = Path(image_path)
    if not path.is_file():
        raise FileNotFoundError(path)
    mat = surface(name, (.01,.01,.01), metal, rough, (0,0,0), light)
    tree = mat.node_tree
    bs = tree.nodes["Principled BSDF"]
    tex = tree.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(path), check_existing=True)
    tex.interpolation = "Linear"
    tex.extension = "EXTEND"
    if frames:
        tex.image.source = "SEQUENCE"
        tex.image_user.frame_start = 1
        tex.image_user.frame_duration = frames
        tex.image_user.use_auto_refresh = True
    mix = tree.nodes.new("ShaderNodeMixRGB")
    mix.blend_type = "ADD"
    mix.inputs[0].default_value = 1
    mix.inputs[2].default_value = (*tint,1)
    tree.links.new(tex.outputs["Color"],mix.inputs[1])
    tree.links.new(mix.outputs[0],bs.inputs["Base Color"])
    tree.links.new(tex.outputs["Color"],bs.inputs["Emission Color"])
    if relief:
        bump = tree.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = .16
        bump.inputs["Distance"].default_value = relief
        tree.links.new(tex.outputs["Color"],bump.inputs["Height"])
        tree.links.new(bump.outputs["Normal"],bs.inputs["Normal"])
    return mat


def library():
    return dict(
        frame=surface("Graphite anodized",(.045,.057,.068),.87,.29,grain=160),
        black=surface("Black polymer",(.012,.015,.020),.11,.47,grain=104),
        gasket=surface("Elastomer",(.006,.007,.009),.04,.61),
        cavity=surface("Blackened cavity",(.001,.002,.003),.35,.61),
        steel=surface("Machined steel",(.47,.52,.59),.95,.22),
        satin=surface("Brushed titanium",(.30,.33,.36),.89,.31,grain=220),
        copper=surface("Copper",(.80,.36,.13),.94,.20),
        gold=surface("Gold finish",(.92,.58,.214),.945,.20),
        tin=surface("Solder",(.47,.52,.55),.93,.32),
        cap=surface("Black ceramic",(.032,.037,.049),.28,.38,grain=150),
        pcb=surface("Solder mask",(.009,.034,.039),.32,.33,grain=235),
        track=surface("Traces beneath mask",(.016,.071,.076),.52,.32),
        paint=surface("Ink",(.70,.73,.73),.18,.45),
        etched=surface("Laser marking",(.51,.54,.54),.49,.35),
        diode=surface("Ready",(.013,.27,.23),.42,.24,(.12,.95,.78),3.6),
        lens=surface("Window edge",(.018,.035,.052),.8,.12),
        white=surface("Display",(.86,.89,.91),.3,.30),
    )


def geometry(name, verts, faces, mat, parent=None):
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts, [], faces)
    data.update()
    return entity(name, data, parent=parent, material=mat)


def soften(obj, width, steps=3):
    if width>0.:
        mod=obj.modifiers.new("Edge radii","BEVEL")
        mod.width=width
        mod.segments=steps
        mod.limit_method="ANGLE"
        mod.harden_normals=True
        mod.use_clamp_overlap=True
        weight=obj.modifiers.new("Face normals","WEIGHTED_NORMAL")
        weight.keep_sharp=True
    return obj


def blocks(name, items, mat, bevel=0., parent=None, steps=3):
    # Each item is centre X, Y, Z and full width, depth and height.
    source=np.asarray(items,dtype=float)
    if not len(source) or source.shape[1]!=6 or np.any(source[:,3:]<=0):
        raise ValueError(name)
    corners=np.asarray([(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),
                        (-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)])*.5
    sides=np.asarray([(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
    points=source[:,None,:3]+source[:,None,3:]*corners
    faces=sides[None,:,:]+np.arange(len(items))[:,None,None]*8
    obj=geometry(name,points.reshape(-1,3).tolist(),faces.reshape(-1,4).tolist(),mat,parent)
    return soften(obj,bevel,steps)


def block(name, pos, size, mat, bevel=0., parent=None):
    obj=blocks(name,[(0,0,0,*size)],mat,bevel,parent)
    obj.location=pos
    return obj


def frame(name, pos, outer, inner, depth, mat, bevel=.03, parent=None):
    # One contiguous ring avoids corner seams on the package and display bezel.
    verts=[]
    for z in (-depth/2,depth/2):
        for w,h in (outer,inner):
            verts.extend([(sx*w/2,sy*h/2,z) for sx,sy in ((-1,-1),(1,-1),(1,1),(-1,1))])
    faces=[]
    for k in range(4):
        j=(k+1)%4
        faces.extend([(k,j,j+8,k+8),(4+j,4+k,12+k,12+j),
                      (k+8,j+8,j+12,k+12),(k+4,j+4,j,k)])
    obj=geometry(name,verts,faces,mat,parent)
    obj.location=pos
    return soften(obj,bevel)


def revolved(name,profile,mat,pos=(0,0,0),axis=UP,steps=64,parent=None,teeth=0):
    # Profile points are (radius, height), in order around a closed section.
    verts=[]
    faces=[]
    m=len(profile)
    for i in range(steps):
        a=math.tau*i/steps
        for j,(radius,height) in enumerate(profile):
            radius+=teeth*(i%2)
            verts.append((radius*math.cos(a),radius*math.sin(a),height))
            p=i*m+j
            q=(i+1)%steps*m+j
            faces.append((p,q,(i+1)%steps*m+(j+1)%m,i*m+(j+1)%m))
    obj=geometry(name,verts,faces,mat,parent)
    obj.location=pos
    obj.rotation_mode="QUATERNION"
    obj.rotation_quaternion=Vector(axis).to_track_quat("Z","Y")
    if not teeth and steps>12:
        for k,f in enumerate(obj.data.polygons):
            a,b=profile[k%m],profile[(k+1)%m]
            f.use_smooth=abs(a[0]-b[0])<abs(a[1]-b[1])*.25
    return obj


def tube(name, pos, r, h, mat, inner=0.,edge=.025,axis=UP,steps=64,parent=None,teeth=0):
    e=min(edge,h*.23,(r-inner)*.30)
    section=[(r-e,-h/2),(r,-h/2+e),(r,h/2-e),(r-e,h/2),
             (max(inner,.0001)+e,h/2),(max(inner,.0001),h/2-e),
             (max(inner,.0001),-h/2+e),(max(inner,.0001)+e,-h/2)]
    return revolved(name,section,mat,pos,axis,steps,parent,teeth)


def path(name, coords, radius, mat, parent=None, smooth=True, segments=4):
    data=bpy.data.curves.new(name,"CURVE")
    data.dimensions="3D"
    data.resolution_u=15
    data.bevel_depth=radius
    data.bevel_resolution=segments
    data.use_fill_caps=True
    spline=data.splines.new("BEZIER" if smooth else "POLY")
    seq=spline.bezier_points if smooth else spline.points
    seq.add(len(coords)-1)
    for p,co in zip(seq,coords):
        if smooth:
            p.co=co
            p.handle_left_type=p.handle_right_type="AUTO"
        else:
            p.co=(*co,1)
    return entity(name,data,parent=parent,material=mat)


def text(name, string, pos, size, mat, parent=None, angle=0, font=None):
    lettering=bpy.data.curves.new(name,"FONT")
    lettering.body=string
    lettering.size=size
    lettering.align_x="CENTER"
    lettering.align_y="CENTER"
    lettering.space_character=1.06
    lettering.resolution_u=8
    if font is not None:
        lettering.font=font
    obj=entity(name,lettering,pos,parent,mat)
    obj.rotation_euler.z=angle
    return obj


def film(name,pos,w,h,mat,parent=None):
    obj=geometry(name,[(-w/2,-h/2,0),(w/2,-h/2,0),(w/2,h/2,0),(-w/2,h/2,0)],
                 [(0,1,2,3)],mat,parent)
    obj.location=pos
    uv=obj.data.uv_layers.new(name="Surface")
    for p,pair in zip(uv.data,[(0,0),(1,0),(1,1),(0,1)]):
        p.uv=pair
    return obj


def softbox(name, pos, aim, color, power, width, length):
    lamp=bpy.data.lights.new(name,"AREA")
    lamp.energy=power
    lamp.color=color
    lamp.shape="RECTANGLE"
    lamp.size=width
    lamp.size_y=length
    obj=entity(name,lamp,pos)
    obj.rotation_euler=(Vector(aim)-Vector(pos)).to_track_quat("-Z","Y").to_euler()
    return obj
