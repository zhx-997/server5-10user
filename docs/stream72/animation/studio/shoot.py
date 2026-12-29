import argparse
import math
from pathlib import Path
import sys
import time

import bpy
from mathutils import Vector

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from objects import entity, emission, softbox
from silicon import interconnect, animate_regions, FACE
from timing import FPS, SCREENS, TAKES

WINDOWS=("control","write","c_ready","p_valid","m_ready","c_rsp")


def init(size,samples,device,threads):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    s.render.engine="CYCLES"
    if device=="OPTIX":
        opts=bpy.context.preferences.addons["cycles"].preferences
        opts.compute_device_type="OPTIX"
        opts.refresh_devices()
        for dev in opts.devices:
            dev.use=dev.type=="OPTIX"
        if not any(d.use for d in opts.devices):
            raise RuntimeError("An OptiX device must be enabled")
    s.cycles.device="GPU" if device=="OPTIX" else "CPU"
    s.cycles.samples=samples
    s.cycles.use_denoising=True
    s.cycles.denoiser="OPENIMAGEDENOISE"
    s.cycles.denoising_use_gpu=device=="OPTIX"
    s.cycles.use_adaptive_sampling=True
    s.cycles.adaptive_threshold=.023
    s.cycles.max_bounces=6
    s.cycles.glossy_bounces=4
    s.cycles.diffuse_bounces=2
    s.cycles.transparent_max_bounces=5
    s.cycles.sample_clamp_indirect=4
    s.cycles.caustics_reflective=False
    s.cycles.caustics_refractive=False
    s.render.threads_mode="FIXED"
    s.render.threads=threads
    s.render.resolution_x=size
    s.render.resolution_y=size*9//16
    s.render.resolution_percentage=100
    s.render.fps=FPS
    s.render.use_persistent_data=True
    s.render.image_settings.file_format="PNG"
    s.render.image_settings.color_mode="RGB"
    s.render.image_settings.color_depth="8"
    s.render.image_settings.compression=12
    s.render.use_stamp=False
    s.render.use_overwrite=True
    s.render.use_file_extension=True
    s.view_settings.view_transform="AgX"
    s.view_settings.look="AgX - Medium High Contrast"
    s.world=bpy.data.worlds.new("Dark studio")
    s.world.use_nodes=True
    s.world.node_tree.nodes["Background"].inputs[0].default_value=(.043,.056,.081,1)
    lens=bpy.data.cameras.new("Objective")
    lens.clip_start=.001
    lens.clip_end=1600.
    lens.dof.use_dof=True
    lens.dof.aperture_blades=9
    lens.sensor_width=36.
    s.camera=entity("Camera",lens)
    return s


def point(camera,pos,aim,focal,fstop,focus=None):
    camera.location=pos
    camera.rotation_euler=(Vector(aim)-Vector(pos)).to_track_quat("-Z","Y").to_euler()
    camera.data.lens=focal
    camera.data.dof.aperture_fstop=fstop
    camera.data.dof.focus_distance=(Vector(aim if focus is None else focus)-Vector(pos)).length


def orbit(camera,target,span,yaw,elevation,lens,aperture,focus=None):
    phase,angle=math.radians(yaw),math.radians(elevation)
    ray=Vector((math.sin(phase)*math.cos(angle),-math.cos(phase)*math.cos(angle),math.sin(angle)))
    point(camera,Vector(target)+ray*(span*lens/36.),target,lens,aperture,focus)


def move(camera,shot,assets,t):
    u=t*t*(3-2*t)
    if shot in WINDOWS:
        key=assets["strip"]
        key.location=(10*u-.8,7,5)
        key.rotation_euler=(Vector((0,0,1))-key.location).to_track_quat("-Z","Y").to_euler()
        emission(assets["pin"],.045+.138*math.sin(math.pi*u)**2)
        if shot=="control":
            orbit(camera,(-.12+2.67*u,-.1,1.5),11.4-8.7*u,-42+33*u,42-21*u,64,.32,(2.48,-.18,1.43))
        elif shot=="write":
            orbit(camera,(-.15+.25*u,-.28,2.05),2.95+7.5*u,-24-31*u,20+32*u,63,.30,(0,-.34,2.13))
        elif shot=="c_ready":
            target=(.68-.41*u,-.69-5.4*u,2.08-.48*u)
            orbit(camera,target,5.1-.53*u,21-36*u,51-32*u,69,.37)
        elif shot=="p_valid":
            target=(.28-.28*u,.35-1.1*u,2.13-.47*u)
            orbit(camera,target,6.75-2.95*u,-52+28*u,39-22*u,75,.38,
                  (0,-.57-.24*u,1.66))
        elif shot=="m_ready":
            target=(-.38-9.22*u,-.34,2.04-.69*u)
            orbit(camera,target,5.75-2.15*u,22-54*u,32-15*u,67,.41)
        elif shot=="c_rsp":
            target=(-.64+.89*u,-.07,1.25+.23*u)
            orbit(camera,target,2.97+4.7*u,-22-28*u,16+32*u,72,.4,(-.7,0,1.34))
        return
    animate_regions(assets,shot,t)
    if shot=="package":
        orbit(camera,(-.3*(1-u),.06*u,7.9-.54*u),27.-19.8*u,-18.+29*u,40+23*u,71,.14+.26*u)
    elif shot=="bonds":
        target=(-.72+1.37*u,-2.23+.4*u,7.437)
        orbit(camera,target,2.76+1.28*u,-42.+13*u,15+10*u,73,.21,
              (target[0],-2.32+.45*u,7.44))
    elif shot=="die":
        orbit(camera,(.56*u,.06,FACE),7.2-3.7*u,11.-28*u,63+8*u,72,.38)
    elif shot=="array":
        x,y,w,h=assets["points"]["col",0]
        target=(.83*(1-u)+x*u,.03*(1-u)+y*u,FACE)
        orbit(camera,target,3.15-2.55*u,-14-16*u,70-18*u,79,1.10)
    elif shot=="memory":
        x,y,_,_=assets["points"]["shared",24]
        target=(x*(1-u),y*(1-u),FACE)
        orbit(camera,target,1.14+6.6*u,6+20*u,75-28*u,69,.39)
    elif shot=="stripes":
        x,y,_,_=assets["points"]["x",0]
        dy=assets["points"]["x",7][1]-y
        target=(x,y+dy*(.42+.12*math.sin(math.pi*u)-.16*u),FACE)
        orbit(camera,target,1.82-.75*u,-86-12*u,46+14*u,77,.83)
    elif shot=="buffers":
        x,y,_,_=assets["points"]["col",0]
        target=(x+.252*(1-u),y-.012,FACE)
        orbit(camera,target,1.27-.46*u,-18+35*u,58+14*u,76,.79)
    elif shot=="bench":
        f=min(1.,max(0.,(t-.16)/.60))
        f=f*f*(3-2*f)
        focus=(-61+74*f,-7+44*f,42-8*f)
        point(camera,(-67+87*u,-168+23*u,88-15*u),(-9,6,22),37.5-1.5*u,.013+.015*f,focus)
    elif shot=="features":
        point(camera,(24-17*u,-62+11*u,66-10*u),(14.5,37,34),38+2*u,.11)
    elif shot=="tail":
        point(camera,(39-36*u,-68+16*u,58+4*u),(14.5,37,34),38,.15)
    elif shot=="readout":
        point(camera,(-8+19*u,-68+11*u,60-6*u),(14,37,34),37.5,.16)
    elif shot=="fc2view":
        point(camera,(13+18*u,-59-8*u,56+6*u),(14.5,37,34),40.5,.14)
    elif shot=="chainview":
        point(camera,(39-30*u,-77+19*u,55+4*u),(14.5,37,34),38.8,.14)
    elif shot=="result":
        v=max(0.,(t-.58)/.42)
        v=v*v*(3-2*v)
        slide=min(1.,t/.58)
        slide=slide*slide*(3-2*slide)
        point(camera,(3+9*slide-79*v,-52+3*slide-119*v,62-6*slide+32*v),
              (14.5-23.5*v,37-31*v,34-12*v),38.-2*slide+1.5*v,.11-.088*v,(13,37,34))
    else:
        raise ValueError(shot)


def shoot(a,shot):
    s=init(a.size,a.samples,a.device,a.threads)
    assets={}
    if shot in WINDOWS:
        interconnect(shot,assets)
    else:
        from apparatus import build
        build(shot,assets,a.screens)
    folder=a.dest/shot
    folder.mkdir(parents=True,exist_ok=True)
    total=round(FPS*TAKES[shot])
    if a.stills:
        indices=[round(t*(total-1)) for t in a.stills]
    else:
        indices=range(a.first,min(a.stop,total))
    if shot=="package" or shot in SCREENS:
        s.render.use_motion_blur=True
        s.render.motion_blur_shutter=.38
        for i in range(total):
            move(s.camera,shot,assets,i/(total-1))
            s.camera.keyframe_insert(data_path="location",frame=i+1)
            s.camera.keyframe_insert(data_path="rotation_euler",frame=i+1)
            s.camera.data.keyframe_insert(data_path="lens",frame=i+1)
            if shot=="package":
                assets["lid"].keyframe_insert(data_path="location",frame=i+1)
                assets["lid"].keyframe_insert(data_path="rotation_euler",frame=i+1)
    start=time.monotonic()
    for seq,i in enumerate(indices):
        if i<0 or i>=total:
            raise ValueError(i)
        target=folder/f"{i:04d}.png"
        s.frame_set(i+1)
        move(s.camera,shot,assets,i/(total-1))
        s.render.filepath=str(target)
        bpy.ops.render.render(write_still=True)
        if seq%8==0 or seq+1==len(indices):
            print("RENDERED",shot,i+1,total,round(time.monotonic()-start,2),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--dest",type=Path,required=True)
    p.add_argument("--screens",type=Path,required=True)
    p.add_argument("--size",type=int,default=1920)
    p.add_argument("--samples",type=int,default=24)
    p.add_argument("--threads",type=int,default=4)
    p.add_argument("--device",choices=("OPTIX","CPU"),default="OPTIX")
    p.add_argument("--shots",nargs="+",choices=list(TAKES),required=True)
    p.add_argument("--stills",nargs="+",type=float)
    p.add_argument("--first",type=int,default=0)
    p.add_argument("--stop",type=int,default=10000)
    arg=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    for name in arg.shots:
        shoot(arg,name)
