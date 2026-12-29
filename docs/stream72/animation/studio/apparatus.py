import math

import bpy
from mathutils import Vector

from objects import block, blocks, entity, film, frame, geometry, library, path, printed, softbox, surface, text, tube
from silicon import TOP, package
from timing import FPS, SCREENS, TAKES


def screw(m,x,y,z,r=1.4,parent=None):
    tube("Washer",(x,y,z+.045),r*1.28,.09,m["satin"],edge=.035,parent=parent)
    tube("Socket head",(x,y,z+.31),r,.48,m["steel"],inner=r*.43,edge=.072,parent=parent)
    tube("Hex socket",(x,y,z+.498),r*.53,.12,m["cavity"],steps=6,edge=.015,parent=parent)


def bench(m):
    metal=surface("Table",(.125,.134,.144),.62,.40,grain=420)
    block("Base plate",(0,0,-4),(500,395,7),m["black"],1)
    # Machined countersinks have a rim, a cylindrical throat and a dark bottom.
    verts=[]
    faces=[]
    pitch=12.5
    sides=32
    for j in range(-9,11):
        for i in range(-13,14):
            ox,oy=pitch*i,pitch*j
            for ring in range(4):
                k=len(verts)
                for n in range(sides):
                    a=math.tau*n/sides
                    cx,cy=math.cos(a),math.sin(a)
                    edge=.5005*pitch/max(abs(cx),abs(cy))
                    radius,z=((edge,0),(1.47,0),(1.24,-.18),(1.24,-.51))[ring]
                    verts.append((ox+radius*cx,oy+radius*cy,z))
                if ring:
                    for n in range(sides):
                        p,q=k+n,k+(n+1)%sides
                        faces.append((p-sides,q-sides,q,p))
    geometry("Optical table",verts,faces,metal)
    block("Backdrop",(0,146,65),(500,6,160),m["gasket"],2)


def microphone(m):
    # The grille is a pair of woven wire families, not a painted texture.
    root=entity("Microphone",None,(-56,-.5,0))
    tube("Mic shoe",(0,0,1.7),14.7,3.36,m["frame"],edge=.47,parent=root)
    tube("Rubber",(0,0,.29),14.5,.57,m["gasket"],edge=.14,parent=root)
    tube("Mic shoe shoulder",(0,0,3.44),12.6,.42,m["satin"],edge=.12,parent=root)
    tube("Pivot bearing",(0,0,5.20),6.4,3.3,m["black"],edge=.36,parent=root)
    tube("Post",(0,0,12.25),3.45,12.4,m["steel"],edge=.13,parent=root)
    tube("Stand collar",(0,0,17.95),6.4,3.15,m["frame"],edge=.12,steps=104,teeth=.16,parent=root)
    mic=entity("Capsule",None,(0,0,18.8),root)
    mic.rotation_euler=(math.radians(13),math.radians(-12),math.radians(-8))
    tube("Barrel",(0,0,9.25),8.91,18.5,m["frame"],edge=.49,parent=mic)
    tube("Bottom band",(0,0,1.1),9.03,.42,m["steel"],edge=.08,parent=mic)
    for i in range(3):
        tube("Knurl",(0,0,2.1+i*.62),9.,.32,m["gasket"],edge=.079,parent=mic)
    tube("Mic ring",(0,0,16.6),9.3,2.1,m["satin"],edge=.13,parent=mic)
    tube("Mic ring",(0,0,17.94),9.42,.34,m["gold"],edge=.06,parent=mic)
    tube("Windscreen",(0,0,26.4),8.29,16.1,m["gasket"],edge=.46,parent=mic)
    braid=surface("Woven nickel",(.46,.48,.50),.94,.26)
    # Tilt the two families in opposite directions around the cylinder.
    lines=bpy.data.curves.new("Braided wire","CURVE")
    lines.dimensions="3D"
    lines.bevel_depth=.067
    lines.bevel_resolution=1
    for sign in (-1,1):
        for i in range(106):
            strand=lines.splines.new("POLY")
            strand.points.add(78)
            for j,pt in enumerate(strand.points):
                z=17.96+j*.232
                a=i*math.tau/106+sign*(z-18)/8.62
                r=8.77+sign*.055*math.cos(j*math.pi*.92)
                pt.co=(math.cos(a)*r,math.sin(a)*r,z,1)
    entity("Cylindrical weave",lines,parent=mic,material=braid)
    for z in (18.65,35.55):
        tube("Grille lip",(0,0,z),9.32,1.05,m["steel"],inner=8.15,edge=.14,parent=mic)
    for a in range(4):
        angle=math.pi*.5*a+.16
        band=block("Spine",(9.*math.cos(angle),9.*math.sin(angle),27),(.49,.82,16.2),
                   m["satin"],.09,mic)
        band.rotation_euler.z=angle
    lines=bpy.data.curves.new("Mesh disk","CURVE")
    lines.dimensions="3D"
    lines.bevel_depth=.064
    lines.bevel_resolution=1
    for j in range(-16,17):
        y=j*.506
        w=math.sqrt(8.31**2-y*y)
        for s in range(2):
            chord=lines.splines.new("POLY")
            chord.points.add(18)
            for index,pt in enumerate(chord.points):
                x=w*(index/9-1)
                z=35.74+2.8*(1-(x*x+y*y)/(8.31**2))
                pt.co=(x,y,z+.10,1.) if s else (y,x,z,1.)
    entity("Mesh disk",lines,parent=mic,material=m["satin"])
    tube("Audio indicator",(0,-8.91,11),.68,.33,m["diode"],axis=(0,-1,0),parent=mic)
    text("Capsule marking","IN",(0,-8.96,7.2),2.25,m["paint"],mic).rotation_euler.x=math.pi/2
    path("Audio cable",[(-56,11,2),(-60,24,1.38),(-53,37,1.38),(-37,45,1.38),
                        (-31,59,1.38),(-18,69,2.35),(-13,63,16),(-12,48,24)],1.18,m["gasket"])


def display(m,region,screens):
    # The instrument shows host-side data and never supplies a value to the chip.
    head=entity("Instrument",None,(13.,38.,34.))
    head.rotation_euler=(math.radians(73.5),0,math.radians(-8))
    block("Foot",(16,43,1.4),(67,27,2.8),m["frame"],.8)
    for x in (-6,37):
        block("Support",(x,43,11.7),(3.4,9.,19.4),m["satin"],.65)
        tube("Bearing",(x,41,19.),3.2,10.8,m["frame"],axis=(1,0,0),edge=.29)
    block("Housing",(4,0,-4.8),(86,48,10.0),m["frame"],1.4,head)
    frame("Rim",(4,0,.47),(85.45,47.45),(83.75,45.75),.66,m["steel"],.125,head)
    block("Panel",(4,0,.57),(83.75,45.75,.92),m["frame"],.38,head)
    frame("Window",(0,0,1.13),(68.4,40.4),(64.1,36.10),.8,m["lens"],.29,head)
    frame("Display lip",(0,0,1.44),(66.8,38.75),(65.9,37.85),.34,m["satin"],.08,head)
    action=region if region in SCREENS else "features"
    total=1 if action=="result" else TAKES[action]*FPS
    first=1 if action==region else total
    plate=printed("Instrument display",screens/action/f"{first:04d}.png",2.2,
                  (.002,.005,.008),.14,.32,frames=total if action==region and total>1 else 0)
    film("Readout",(0,0,1.21),64.,36.,plate,head)
    for x in (-36.1,44.2):
        for y in (-20,20):
            screw(m,x,y,1.07,.81,head)
    for y in (10.,-4.):
        tube("Rotary encoder",(39.,y,2.5),3.11,2.9,m["black"],edge=.18,steps=96,
             teeth=.13,parent=head)
        tube("Knob",(39.,y,4.1),2.87,.54,m["satin"],edge=.15,parent=head)
        block("Index",(38.9,y+1.98,4.39),(.26,1.37,.079),m["cavity"],.018,head)
        for i in range(11):
            angle=math.radians(230-i*28)
            tick=block("Tick",(39+3.96*math.cos(angle),y+3.96*math.sin(angle),1.077),(.58,.16,.042),
                       m["paint"],.012,head)
            tick.rotation_euler.z=angle
    for y in (-12.5,-15.5):
        tube("Status",(39,y,1.16),.69,.33,m["diode"] if y>-14 else m["gasket"],edge=.11,parent=head)
    text("Panel name","KWT-1       SIGNAL   MONITOR",(0,-21.51,1.063),1.13,m["etched"],head)
    for i in range(10):
        block("Frame groove",(-36.2,-9+i*2.,1.06),(1.4,.50,.069),m["gasket"],.03,head)
    path("Instrument lead",[(45,50,24),(55,54,14),(63,47,1.9),(65,22,1.6),
                            (51,13,2.4),(46,9,7.6),(39,9,7.6)],1.31,m["gasket"])


def board(m):
    block("Base",(0,0,1.18),(73.6,51.,2.35),m["frame"],.73)
    block("Board",(0,0,5.58),(68.,46.,1.64),m["pcb"],.39)
    frame("Inner plane",(0,0,5.54),(68.01,46.01),(67.82,45.82),.066,m["copper"],.016)
    frame("Edge silk",(0,0,6.41),(66.4,44.4),(66.21,44.21),.012,m["paint"],.004)
    for x in (-30,30):
        for y in (-19,19):
            tube("Standoff",(x,y,3.57),2.2,2.46,m["gold"],edge=.076,steps=6)
            tube("Mounting pad",(x,y,6.41),2.54,.036,m["gold"],edge=.01)
            screw(m,x,y,6.43,1.6)
    pads=[]
    ceramic=[]
    for side in range(4):
        def point(x,y,z):
            for _ in range(side):
                x,y=-y,x
            return x,y,z
        def footprint(x,y,z,w,h,d):
            return (*point(x,y,z),*((h,w) if side%2 else (w,h)),d)
        for i in range(16):
            x=(i-7.5)*.612
            end=x*1.66
            y=-7.21-.17*(7.5-abs(i-7.5))
            track=[point(x,-5.68,6.41),point(x,y,6.41),point(end,y-abs(x-end),6.41),
                   point(end,-14.2-.43*(i%4),6.41)]
            path("Routed pad",track,.057,m["track"],smooth=False,segments=1)
            hole=track[-1]
            tube("Via",hole,.16,.034,m["gold"],inner=.078,edge=.009,steps=14)
            for dx in (-.57,.57):
                pads.append(footprint((i-7.5)*1.49+dx,-16.7,6.45,.36,.64,.082))
            ceramic.append(footprint((i-7.5)*1.49,-16.7,6.64,1.02,.49,.41))
        for i in range(10):
            k=(i-4.5)*1.98
            pads.extend([footprint(k,-19.8+dy,6.47,.92,.62,.16) for dy in (-.66,.66)])
            ceramic.append(footprint(k,-19.8,6.74,.83,1.37,.58))
        for j in range(2):
            for i in range(6):
                x=(1 if j else -1)*(8.55+i*.94)
                pads.append(footprint(x,-6.64,6.44,.58,.29,.075))
                pads.append(footprint(x,-7.91,6.44,.58,.29,.075))
                ceramic.append(footprint(x,-7.275,6.65,.44,1.12,.42))
        silk=block("Pin 1",point(6.18,5.08,6.43),(.15,1.14,.036),m["paint"],.008)
        silk.rotation_euler.z=side*math.pi*.5
    blocks("Solder joints",pads,m["tin"],.04,steps=2)
    blocks("MLCC",ceramic,surface("Barium titanate",(.228,.151,.086),.19,.37),.056,steps=2)
    for x,y in ((-21,9),(-22,-9),(21,6),(23,-10)):
        block("Support IC",(x,y,7.12),(5.4,5.4,1.30),m["black"],.17)
        tube("Pin mark",(x-2.,y-2.,7.79),.2,.03,m["satin"])
        text("ID","U"+str(abs(x)),(x,y,7.791),1.2,m["etched"])
        pins=[]
        for i in range(10):
            d=(i-4.5)*.463
            for sign in (-1,1):
                pins.extend([(x+d,y+sign*3,6.55,.21,1.15,.19),(x+sign*3,y+d,6.55,1.15,.21,.19)])
        blocks("Pins",pins,m["steel"],.033,steps=2)
    for side in (-1,1):
        x=side*30
        block("GPIO header",(x,-3,7.38),(4.14,21.5,1.92),m["black"],.13)
        blocks("GPIO contacts",[(x+dx,-12+2*i,9.21,.51,.51,4.17) for i in range(10) for dx in (-1,1)],
               m["gold"],.045)
        for i in range(5):
            tube("Test pad",(side*(15+2*i),17.82,6.418),.55,.04,m["gold"])
        for i in range(10):
            y=1.9-.40*i
            path("Peripheral bus",[(side*17.2,y+.65,6.413),(side*18.3,y+.65,6.413),
                                   (side*18.95,y,6.413),(side*28.4,y,6.413)],
                 .053,m["track"],smooth=False,segments=1)
            tube("Via",(side*17.14,y+.65,6.42),.131,.039,m["gold"],inner=.072,edge=.008,steps=12)
    text("Part","U1",(-5.,-6.43,6.45),.68,m["paint"])
    text("Processor","E203  /  KWT-1",(0,-21.35,6.46),.84,m["paint"])
    text("Power","PWR",(-23.,15.3,6.45),.91,m["paint"])
    block("Indicator",(-20.4,15.3,6.65),(1.3,.72,.41),m["diode"],.064)
    block("Signal connector",(31,9,7.60),(6.5,7.1,2.4),m["steel"],.24)
    block("Plug",(36.6,9.,7.60),(7.4,6.13,2.39),m["black"],.46)
    for i in range(4):
        tube("Cable gland",(40.3+.61*i,9,7.6),1.42,.43,m["black"],axis=(1,0,0))


def build(region,assets,screens):
    m=library()
    wide=region in SCREENS
    if wide:
        bench(m)
        display(m,region,screens)
        microphone(m)
    if wide or region=="package" or region=="memory" or region=="die":
        board(m)
    package(m,region,assets)
    softbox("Key",(-73,-31,103),(0,0,0),(1.,.93,.84),65700,88,53)
    softbox("North",(20,67,72),(5,0,7),(.81,.89,1.),46500,102,12)
    softbox("Side",(62,-11,47),(0,0,9),(.78,.87,1.),24300,4.5,61)
    softbox("Left",(-112,16,43),(-41,0,18),(.9,.94,1.),14600,13,76)
    softbox("Low strip",(3,-74,17),(0,0,6),(1.,.94,.86),4700,61,4)
    if wide:
        softbox("Table wash",(-22,25,134),(2,2,0),(.85,.9,1.),38000,86,92)
    if not wide:
        softbox("Raking light",(-8,12,14),(0,0,7.5),(.96,.87,.71),250,12,1.25)
