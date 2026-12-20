"""Standalone Blender rendering of the cake concept. Units in metres."""
from pathlib import Path
from math import sin,cos,pi,atan2,sqrt,exp
from mathutils import Vector,Matrix
import os,sys,math,random,time,json,bpy
import xml.etree.ElementTree as ET
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from 成形 import Icing, die, faces, SIDES, RELAX
from 手法 import EVENTS, LAST, COUNT, PITCH, N_TEETH, soft
import numpy as np
ASSET=Path(os.environ.get('B601_ASSET', HERE.parents[1]/'B601-RS/model'))
TMP=Path(os.environ.get('CAKE_TEMP','/tmp/bayhack-star'))
study=json.loads((TMP/'study.json').read_text())
from hashlib import sha256
if study.get('model_sha256') != sha256((ASSET/'00_arm_rs_asm_v3.xml').read_bytes()).hexdigest():
    raise ValueError('请先用当前 SDK 模型重算本项目轨迹检查')
bpy.ops.wm.read_factory_settings(use_empty=True)
random.seed(36);u=random.uniform;pick=random.choice
s=bpy.context.scene
s.render.engine='CYCLES'
p=bpy.context.preferences.addons['cycles'].preferences
try:p.compute_device_type='OPTIX'
except TypeError:pass
p.refresh_devices()
for d in p.devices:d.use=d.type=='OPTIX'
if any(d.use for d in p.devices):s.cycles.device='GPU'
s.render.use_persistent_data=True
s.cycles.samples=int(os.environ.get("CAKE_SAMPLES",8));s.cycles.max_bounces=4;s.cycles.diffuse_bounces=2
s.cycles.glossy_bounces=2;s.cycles.sample_clamp_indirect=3;s.cycles.use_denoising=True
if s.cycles.device=='GPU':s.cycles.denoiser='OPTIX'
s.cycles.use_adaptive_sampling=False
s.render.resolution_percentage=100
s.render.resolution_x=int(os.environ.get('CAKE_W',1920));s.render.resolution_y=9*s.render.resolution_x//16
s.render.image_settings.file_format='JPEG';s.render.image_settings.quality=97
s.view_settings.view_transform='AgX'
s.view_settings.look='AgX - Medium High Contrast'
s.view_settings.exposure=-.18
s.world=bpy.data.worlds.new('Sun room')
s.world.use_nodes=True;s.world.node_tree.nodes.get('Background').inputs[0].default_value=(.79,.87,1,1);s.world.node_tree.nodes.get('Background').inputs[1].default_value=.33
def color(v):return tuple((int(v[i:i+2],16)/255)**2.2 for i in [0,2,4])+(1,)
def mat(name,hex,rough=.4,metal=0,glow=0):
    m=bpy.data.materials.new(name);m.use_nodes=True
    n=m.node_tree.nodes['Principled BSDF']
    n.inputs['Base Color'].default_value=color(hex)
    n.inputs['Roughness'].default_value=rough
    n.inputs['Metallic'].default_value=metal
    if glow:n.inputs['Emission Color'].default_value=color(hex);n.inputs['Emission Strength'].default_value=glow
    return m
def texture(m,c1,c2,scale,stretch,detail=3,dist=1,bump=0):
    t=m.node_tree;n=t.nodes.new('ShaderNodeTexNoise')
    n.inputs['Scale'].default_value=scale;n.inputs['Detail'].default_value=detail;n.inputs['Distortion'].default_value=dist
    v=t.nodes.new('ShaderNodeTexCoord');mp=t.nodes.new('ShaderNodeVectorMath');mp.operation='MULTIPLY';mp.inputs[1].default_value=stretch
    t.links.new(v.outputs['Object'],mp.inputs[0]);t.links.new(mp.outputs[0],n.inputs['Vector'])
    r=t.nodes.new('ShaderNodeValToRGB');r.color_ramp.elements[0].color=color(c1);r.color_ramp.elements[1].color=color(c2)
    r.color_ramp.elements[0].position=.23;r.color_ramp.elements[1].position=.77
    t.links.new(n.outputs['Fac'],r.inputs[0]);t.links.new(r.outputs[0],t.nodes['Principled BSDF'].inputs[0])
    if bump:
        b=t.nodes.new('ShaderNodeBump');b.inputs['Distance'].default_value=bump;b.inputs['Strength'].default_value=.35
        t.links.new(n.outputs['Fac'],b.inputs['Height']);t.links.new(b.outputs[0],t.nodes['Principled BSDF'].inputs['Normal'])
    return m
def obj(name,data,loc,m=None,parent=None):
    o=bpy.data.objects.new(name,data);s.collection.objects.link(o)
    if parent:o.parent=parent
    o.location=loc
    if m:data.materials.append(m)
    return o
def mesh(name,verts,faces,m,loc=(0,0,0),par=None,sm=False):
    g=bpy.data.meshes.new(name);g.from_pydata(verts,[],faces);g.update()
    if sm:g.polygons.foreach_set('use_smooth',[True]*len(g.polygons))
    return obj(name,g,loc,m,par)
def box(loc,sz,m,r=0,par=None):
    x,y,z=[c/2 for c in sz]
    v=[(-x,-y,-z),(x,-y,-z),(x,y,-z),(-x,y,-z),(-x,-y,z),(x,-y,z),(x,y,z),(-x,y,z)]
    o=mesh(m.name,v,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],m,loc,par)
    if r:
        b=o.modifiers.new('Edge','BEVEL');b.width=r;b.segments=5;b.harden_normals=True
        w=o.modifiers.new('Normals','WEIGHTED_NORMAL')
    return o
def lathe(loc,path,m,par=None,n=64):
    verts=[(x*cos(j*2*pi/n),x*sin(j*2*pi/n),z) for x,z in path for j in range(n)]
    f=[(k*n+j,k*n+(j+1)%n,(k+1)*n+(j+1)%n,(k+1)*n+j) for k in range(len(path)-1) for j in range(n)]
    return mesh(m.name,verts,f,m,loc,par,True)
def tube(loc,r,h,m,par=None,n=48):
    a=h/2;b=min(.001,r*.16,h*.2)
    return lathe(loc,[(0,-a),(r-b,-a),(r,-a+b),(r,a-b),(r-b,a),(0,a)],m,par,n)
def ring(loc,r,b,m,par=None,n=72):
    return lathe(loc,[(r+b*cos(j*2*pi/10),b*sin(j*2*pi/10)) for j in range(11)],m,par,n)
def ball(loc,scale,m,par=None,n=24):
    o=lathe(loc,[(cos(j*pi/14),sin(j*pi/14))for j in range(-7,8)],m,par,n)
    o.scale=scale
    return o
def path(pts,b,m,par=None):
    g=bpy.data.curves.new('Stroke','CURVE');g.dimensions='3D';g.bevel_depth=b;g.bevel_resolution=2;g.resolution_u=2;g.use_fill_caps=True
    line=g.splines.new('POLY');line.points.add(len(pts)-1)
    for h,v in zip(line.points,pts):h.co=(*v,1)
    return obj('stroke',g,(0,0,0),m,par)
def rod(a,b,r,m,par=None):return path([a,b],r,m,par)
def node(loc=(0,0,0),par=None):return obj('group',None,loc,None,par)
def txt(text,loc,size,m,par=None,xrot=0):
    g=bpy.data.curves.new('Letter','FONT');g.body=text;g.size=size;g.align_x='CENTER';g.align_y='CENTER';g.extrude=.00012
    o=obj('Letter',g,loc,m,par);o.rotation_euler.x=xrot;return o
def lightarea(loc,target,energy,size,c,typ='DISK'):
    g=bpy.data.lights.new('softbox','AREA');g.energy=energy;g.shape=typ;g.size=size;g.color=c
    o=obj('softbox',g,loc);o.rotation_euler=(Vector(target)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
def rgb(name,c,rough=.36,metal=0):return mat(name,c,rough,metal)
milk=rgb("Almond enamel","fff1e3",.27)
plum=rgb("Cassis","60213d",.29)
berry=rgb("Hibiscus","cd3c5e",.3)
oxide=rgb("Charcoal","2f2630",.37,.18)
gold=rgb("Pale brass","dfa666",.28,.87)
steel=rgb("Inox","bfc3c4",.23,.94)
ceramic=rgb("Porcelain","fff5e9",.19)
teal=rgb("Petrol","36685d")
warm=rgb("Cabinet","b4cabc",.46)
rose=rgb("Dusk","d88a81",.48)
cream=texture(rgb('Frosting','ffefd7',.46),'f8e9d5','fff4dd',460,(1,1,.025),3,.28,.00012)
edge=rgb('Buttercream','fff5d9',.36)
jam=rgb('Rose piping','dc2457',.32)
filling=rgb('Raspberry','b01338',.24)
ice=rgb('Icing','f4c0bf',.51)
cloth=texture(rgb('Linen','e5b3a2',.7),'dca89a','fae1c6',720,(1,1,1),2,0,.00018)
oak=texture(rgb('Beech','cca777',.46),'ba8a5e','f0d4a9',7,(12,.7,23),4,.38,.0004)
walnut=texture(rgb('Walnut','705139',.34),'593125','986040',8,(.8,12,10),3,.51,.00025)
stone=texture(rgb('Ivory quartz','f1e3d2',.38),'d7c9b6','fcf4e5',8,(.8,1,1.4),5,.7,.00021)
pistachio=rgb('Mint','699042',.4)
green=rgb('Sage','2c6438',.45)
red=texture(rgb('Berry','c42b39',.23),'a20820','ee493b',170,(1,1,1),2,.3,.00021)
navy=rgb('Bilberry','2c2740',.44)
seed=rgb('Seeds','ecab6e',.45)
lightarea((.065,-.855,1.09),(.39,0,.09),19,.60,(1,.90,.81))
lightarea((.97,.45,1.23),(.31,0,.17),18,.58,(1,.94,.88))
lightarea((-.72,.32,.75),(.32,0,.15),9,.53,(1,.86,.71))
lightarea((.32,1.29,.65),(.32,0,.08),11,.74,(.86,.94,1))
# Table & room
box((.28,.02,-.049),(1.2,1.58,.09),oak,.027)
box((.28,.02,-.013),(.99,1.28,.026),stone,.012)
box((.28,.02,-.0018),(1.002,1.292,.003),gold,.001)
plaster=mat('Plaster','eadabe',.71)
box((-1.16,0,.40),(.065,4.7,3.0),plaster)
box((0,1.49,.4),(4,.04,3.0),plaster)
box((0,0,-.75),(5,5,.08),oak)
box((-.93,0,-.337),(.49,4,.82),teal,.012)
box((-.90,0,.072),(.59,4,.048),oak,.008)
for j in range(-6,6):
    y=.346*j
    box((-.665,y,-.327),(.04,.342,.741),warm,.006)
    box((-.634,y,-.307),(.028,.29,.667),warm,.012)
    box((-.608,y,-.019),(.022,.136,.014),gold,.005)
    if j%2==0:
        for k in range(3):
            jar=node((-.79,y-.12+.103*k,.098))
            h=u(.087,.178)
            tube((0,0,h*.5),.047,h,pick([milk,teal,ice]),jar)
            tube((0,0,h+.008),.048,.018,oak,jar)
            ball((0,0,h+.022),(.012,)*3,gold,jar)
box((-1.015,0,.555),(.30,2.74,.038),oak,.012)
for j in range(4):
    for k in range(8):
        o=node((-.99,-.98+j*.56,.585+k*.014))
        lathe((0,0,0),[(0,0),(.07,0),(.099,.012),(.111,.029),(.110,.032),(.095,.017),(.060,.005),(0,.005)],pick([milk,cream,warm]),o)
# B601-RS meshes imported directly from the user's workspace
arm={}
for section in ET.parse(ASSET/'00_arm_rs_asm_v3.xml').getroot().iter('body'):
    name=section.get('name')
    arm[name]=node()
    for g in section.findall('geom'):
        if g.get('group')!='1':continue
        part=g.get('mesh')
        bpy.ops.wm.stl_import(filepath=str((ASSET/'meshes'/(part+'.STL')).resolve()))
        o=bpy.context.object;o.parent=arm[name]
        ma=milk
        if ('green' in part or 'badge_with_counters' in part):ma=berry
        if 'black' in part or 'motor' in part:ma=plum
        if part.startswith('cnc'):ma=ceramic
        if part in ('pla_left','pla_right'):ma=oxide
        if part in ('cnc_left','cnc_right'):ma=steel
        if part=='base_link':ma=plum
        o.data.materials.append(ma)
# The same six-tooth nozzle is used for every squeeze.
tip=node()
shell=die()
steel=rgb("Brushed steel","d9d7d5",.24,.94)
mesh('Open star',shell.reshape(-1,3).tolist(),faces(len(shell),caps=False),steel,(0,0,0),tip,True)
inner=shell.copy()
inner[:,:,:2]*=.945
inner[:,:,2]+=.0001
mesh('Inside tip',inner.reshape(-1,3).tolist(),faces(len(inner),caps=False),steel,(0,0,0),tip,True)
rim=np.stack([inner[0],shell[0]])
mesh('Six teeth',rim.reshape(-1,3).tolist(),faces(2,caps=False),steel,(0,0,0),tip,False)
# Blend the star perimeter into a rounded diaphragm just inside the tip.
lip=inner[0].copy()
membrane=np.array([lip*np.array([v,v,v**1.5])+np.array([0.,0.,.0006*(1-v)])
                   for v in np.linspace(1,.001,14)])
mesh('Opening',membrane.reshape(-1,3).tolist(),faces(len(membrane),caps=False),
     rgb('Batter in die','e96a7c'),(0,0,0),tip,True)
for j in range(N_TEETH):
    steps=[q[j*SIDES//N_TEETH] for q in shell]
    path(steps[:4],.00016,steel,tip)
# Index stripe to make modest roll visible near the outlet.
for side in (0,1):
    for angle,m,w in [(-1.57+pi*side,gold,.00042),(-1.71+pi*side,berry,.00025)]:
        path([(r*cos(angle),r*sin(angle),z) for r,z in [(.00765,.009),(.01132,.028),(.01182,.033)]],w,m,tip)
tube((0,0,.064),.0119,.066,ceramic,tip)
for z,h,r,m in [(.033,.004,.0128,gold),(.039,.009,.0135,plum),(.044,.001,.0132,gold),
                 (.077,.012,.0133,berry),(.084,.003,.0131,gold)]:
    tube((0,0,z),r,h,m,tip)
for angle in [-1.57,1.57,0,pi]:
    rod((.0119*cos(angle),.0119*sin(angle),.046),(.0119*cos(angle),.0119*sin(angle),.070),.00074,berry,tip)
adapter=node((0,0,.097),tip)
adapter.rotation_euler.y=math.radians(PITCH)
box((0,0,.025),(.046,.032,.058),berry,.0035,adapter)
box((0,0,.057),(.046,.040,.006),plum,.0025,adapter)
for side in [-1,1]:
    for zz in (.001,.049):rod((side*.022,-.012,zz),(side*.022,.012,zz),.0012,gold,adapter)
    for zz in (.009,.041):
        screw=tube((side*.0226,0,zz),.0028,.0013,steel,adapter);screw.rotation_euler.y=pi/2
tube((0,0,.066),.011,.015,steel,adapter)
tube((0,0,.075),.0075,.012,plum,adapter)
ring((0,0,.071),.011,.001,gold,adapter)
# Fixed tray, blank 150 mm cake. All top decoration is piped during this shot.
cx,cy,top=study['center']
cake=node((cx,cy,0))
tube((0,0,.004),.094,.008,plum,cake,144)
lathe((0,0,0),[(0,.006),(.091,.006),(.098,.008),(.100,.013),(.099,.015),(.096,.017),(0,.017)],ceramic,cake,144)
ring((0,0,.014),.0996,.0009,gold,cake,144)
ring((0,0,.017),.087,.00049,gold,cake,144)
lathe((0,0,0),[(0,.017),(.072,.017),(.074,.018),(.075,.020),(.075,.073),(.0748,.075),
                (.0742,.0762),(.073,.07675),(.071,.077),(0,.077)],cream,cake,192)
for j in range(8):ring((0,0,.023+j*.0063),.07468,.00049,cream,cake,144)
for j in range(70):
    d=node((0,0,0),cake);d.rotation_euler.z=j*pi/35
    for k in range(4):
        b=ball((.0754+k*.00018,-.001+.00045*k,.021-.00077*k),(.0029,.0047,.0026),ice,d,16)
        b.rotation_euler.x=-.29
    if not j%5:ball((.0755,.0001,.024),(.0011,)*3,gold,d,16)
def straw(pos,par,scale=1):
    ob=node(pos,par);ob.scale=(scale,)*3
    ob.rotation_euler=(u(-.22,.22),u(-.24,.24),u(-pi,pi))
    profile=[(0,0),(.003,.001),(.007,.005),(.012,.015),(.014,.023),(.0138,.028),(.011,.032),(.008,.034),(0,.0345)]
    lathe((0,0,0),profile,red,ob,34)
    for j,(r,z) in enumerate([(.00675,.005),(.0093,.0095),(.0115,.014),(.013,.019),(.0139,.024),(.0138,.028),(.012,.031)]):
        for k in range(6+j):
            a=(k+j*.43)*2*pi/(6+j)
            ball((r*cos(a),r*sin(a),z),(.00042,.00042,.0008),seed,ob,8)
    for j in range(6):
        a=j*pi/3
        leaf=ball((.0055*cos(a),.0055*sin(a),.034),(.007,.0028,.0012),pick([pistachio,green]),ob,12)
        leaf.rotation_euler=(0,u(-.53,.26),a)
def blueberry(pos,par,sc=1):
    ob=node(pos,par);ob.scale=(sc,)*3;ob.rotation_euler=(u(-1,1),u(-.8,.8),u(-pi,pi))
    ball((0,0,0),(.008,.008,.007),navy,ob)
    ring((0,0,.0065),.0021,.0008,oxide,ob,15)
    tube((0,0,.0068),.0019,.0006,plum,ob,14)
def bowl(pos,r,ma):
    b=node(pos);b.scale=(r,r,r)
    lathe((0,0,0),[(0,.001),(.036,.001),(.037,.004),(.051,.009),(.067,.022),(.075,.038),(.077,.052),(.077,.055),(.074,.055),(.071,.041),(.065,.029),(.053,.017),(.035,.008),(0,.008)],ma,b,64)
    ring((0,0,.054),.076,.0016,gold,b)
    return b
b=bowl((.271,-.242,0),.83,teal)
for i in range(13):
    a=i*2.4;r=.013*sqrt(i)
    straw((r*cos(a),r*sin(a),.031+u(0,.018)),b,u(.92,1.26))
for i in range(14):
    a=i*2.4;r=.014*sqrt(i)
    blueberry((r*cos(a),r*sin(a),u(.054,.073)),b)
b=bowl((.112,-.205,0),.76,rose)
for i in range(55):
    a=i*2.4;r=.00765*sqrt(i)
    blueberry((r*cos(a),r*sin(a),.048+u(0,.02)-r*.17),b,1.08)
# Linen and two cake forks
group=node((.533,-.224,.0002));group.rotation_euler.z=-.27
for i in range(2):
    box((0,0,.001+i*.003),(.237,.118-i*.004,.003),cloth,.0014,group)
for i in [-1,1]:
    for y in [.044,.048]:box((0,i*y,.0061),(.23,.0015,.0003),milk,.0001,group)
    base=node((0,.021*i,.008),group)
    box((.027,0,0),(.129,.008,.003),gold,.0013,base)
    box((-.046,0,0),(.022,.019,.003),gold,.0014,base)
    for k in range(4):
        box((-.069,.005*k-.0075,0),(.03,.0022,.0022),gold,.0009,base)
# Piping supply at the far side of the cake
pump=node((.207,.305,0));pump.rotation_euler.z=-.25
box((0,0,.024),(.138,.225,.046),plum,.014,pump)
box((0,0,.043),(.135,.214,.021),milk,.009,pump)
for x in [-.037,.037]:
    tube((x,0,.174),.005,.258,steel,pump)
    tube((x,0,.073),.011,.042,plum,pump)
box((0,0,.301),(.106,.072,.047),plum,.011,pump)
piston=tube((0,0,.239),.008,.102,steel,pump)
tube((0,0,.147),.026,.115,rose,pump)
for z in [.091,.194,.206]:tube((0,0,z),.028,.009,ceramic,pump)
box((0,0,.201),(.101,.058,.012),gold,.004,pump)
press=tube((0,0,.219),.028,.021,milk,pump)
for j in range(11):
    v=box((.026,0,.097+.008*j),(.0006,.014 if j%2 else .007,.0008),cream,0,pump)
box((.023,-.069,.056),(.053,.035,.006),oxide,.003,pump)
tube((-.033,-.069,.059),.014,.014,berry,pump)
rod((.019,0,.108),(.057,0,.108),.007,steel,pump)
# Flexible line drawn as a cubic guide curve, not a hose dynamics calculation
hose_mat=rgb('Soft tubing','e9b6a7',.42)
hose=path([(0,0,0)]*49,.0041,hose_mat)
def update_hose(m):
    p0=Matrix(m)@Vector((.081*sin(math.radians(PITCH)),0,.097+.081*cos(math.radians(PITCH))))
    p1=p0+Matrix(m).to_3x3()@Vector((.040,.018,.142))
    p3=Vector(pump.matrix_world@Vector((.057,0,.108)))
    p2=p3+Vector((.12,0,.272))
    for i,cp in enumerate(hose.data.splines[0].points):
        u1=i/48;v=1-u1
        cp.co=(*(p0*v**3+p1*(3*v*v*u1)+p2*(3*v*u1*u1)+p3*u1**3),1)
def air_pockets(m,scale,relief):
    n=m.node_tree
    v=n.nodes.new('ShaderNodeTexCoord')
    pores=n.nodes.new('ShaderNodeTexVoronoi')
    pores.voronoi_dimensions='3D'
    pores.inputs['Scale'].default_value=scale
    ramp=n.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position=.01
    ramp.color_ramp.elements[1].position=.135
    n.links.new(v.outputs['Object'],pores.inputs['Vector'])
    n.links.new(pores.outputs['Distance'],ramp.inputs[0])
    b=n.nodes.new('ShaderNodeBump')
    b.inputs['Distance'].default_value=relief;b.inputs['Strength'].default_value=.52
    normal=n.nodes['Principled BSDF'].inputs['Normal']
    if normal.links:n.links.new(normal.links[0].from_socket,b.inputs['Normal'])
    n.links.new(ramp.outputs['Color'],b.inputs['Height'])
    n.links.new(b.outputs[0],normal)
air_pockets(cream,1350,.00014)
bloom=node((0,0,top),cake)
butter=texture(rgb('Rose buttercream','ef6876',.43),'e46278','f67b89',340,(1,1,1),3,.28,.00017)
m=butter.node_tree.nodes['Principled BSDF']
m.inputs['Subsurface Weight'].default_value=.085
m.inputs['Subsurface Scale'].default_value=.0015
m.inputs['Subsurface Radius'].default_value=(1.,.6,.44)
m.inputs['Specular IOR Level'].default_value=.30
air_pockets(butter,1520,.00015)
strokes=[Icing(e) for e in EVENTS]
displayed={}
def deposit(i):
    for icing in strokes:
        e=icing.e;j=e['id']
        prev=displayed.get(j)
        if prev is not None and prev[1] and i>=e['b']+RELAX:continue
        if prev is not None:
            old=prev[0]
            geom=old.data
            bpy.data.objects.remove(old,do_unlink=True)
            bpy.data.meshes.remove(geom)
            del displayed[j]
        pts=icing.geometry(i)
        if pts is None:continue
        o=mesh('Deposit %02d'%j,pts.reshape(-1,3).tolist(),faces(len(pts)),
               butter,(0,0,0),bloom,True)
        displayed[j]=(o,i>=e['b']+RELAX)
cam=obj('Camera',bpy.data.cameras.new('Culinary'),(1,0,0));s.camera=cam
cam.data.clip_start=.001;cam.data.dof.use_dof=True
def placecam(pos,look,lens,fstop=8):
    cam.location=pos;cam.rotation_euler=(Vector(look)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    cam.data.lens=lens
    cam.data.dof.focus_distance=(Vector(look)-Vector(pos)).length
    cam.data.dof.aperture_fstop=fstop
def orbit(az,el,width,z=.011,x=0.,y=0.,fstop=38,lens=75):
    a,e=math.radians(az),math.radians(el)
    dest=Vector((cx+x,cy+y,top+z))
    placecam(dest+Vector((cos(a)*cos(e),sin(a)*cos(e),sin(e)))*width*lens/36,dest,lens,fstop)
def lens(i):
    mode=os.environ.get('CAKE_VIEW','')
    if mode=='opening':
        # The nozzle in free space, viewed from the tooth end.
        mat=Matrix(study['frames'][0]['tool'])
        tip_xyz=mat.translation
        tilt=math.radians(2.5+32*soft(i/55))
        delta=Vector((sin(tilt),0.,-cos(tilt)))
        placecam(tip_xyz+delta*.087,tip_xyz+Vector((0,0,.0015)),72,45)
    elif mode=='wrist':
        orbit(-37+13*soft((i-512)/134.),18,.549,.105,-.042,.018,21,61)
    elif mode:
        orbit(*map(float,mode.split(',')))
    elif i<55:
        k=soft(i/55)
        placecam((1.14-.094*k,-.93+.14*k,.66-.087*k),(.236+.017*k,.020,.190-.041*k),35,6)
    elif i<170:
        k=soft((i-60)/106)
        orbit(42-8*k,25+6*k,.083+.007*k,.011,-.030-.006*k,-.038+.010*k,43)
    elif i<322:
        k=soft((i-170)/152)
        orbit(-28+8*k,44+8*k,.143+.010*k,.010,-.041,.008+.008*k,34)
    elif i<364:
        k=soft((i-322)/42)
        orbit(-74+5*k,20,.602-.058*k,.106-.014*k,-.046,0,16,56)
    elif i<510:
        k=soft((i-369)/131)
        orbit(-42+7*k,32-7*k,.095,.012,.034+.010*k,-.044+.015*k,41)
    elif i<646:
        k=soft((i-514)/127)
        orbit(-17+24*k,52-17*k,.103,.011,.052,-.007+.022*k,43)
    elif i<720:
        k=soft((i-646)/74)
        orbit(20-11*k,51+5*k,.177+.020*k,.004,.042-.007*k,.006,41)
    elif i<762:
        k=soft((i-720)/42)
        orbit(-61-4*k,22,.549-.075*k,.092,-.036,0,16,56)
    elif i<825:
        k=soft((i-762)/62)
        orbit(-87+9*k,44-8*k,.130,.012,-.004,0,42)
    elif i<936:
        k=soft((i-825)/111)
        orbit(-108+29*k,22-3*k,.136-.020*k,.015+.005*k,-.001,0,39)
    elif i<972:
        k=soft((i-936)/36)
        orbit(-49+11*k,23+2*k,.365+.073*k,.061,-.009,0,18,50)
    else:
        k=soft((i-972)/(COUNT-973))
        orbit(-9+5*k,49+13*k,.289+.015*k,.005-.012*k,.000,0.,27)
def frame(i):
    a=study['frames'][0 if os.environ.get('CAKE_VIEW')=='opening' else i]
    for name,mat4 in a['frames'].items():arm[name].matrix_world=Matrix(mat4)
    tip.matrix_world=Matrix(a['tool'])
    update_hose(a['tool'])
    f=sum(r['state'][6] for r in study['frames'][:i+1])/400.
    press.location.z=.219-.016*f
    piston.location.z=.239-.016*f
    deposit(i)
    lens(i)
def render(i):
    fname=folder/('%04d.jpg'%i)
    if fname.is_file():return
    frame(i);s.render.filepath=str(fname)
    bpy.ops.render.render(write_still=True)
s.frame_set(1)
bpy.context.view_layer.update()
folder=TMP/os.environ.get('CAKE_DIR','preview');folder.mkdir(exist_ok=True,parents=True)
# A pre-existing JPEG may belong to another arm revision or motion.
stamp = folder / 'study.sha256'
signature = sha256((TMP / 'study.json').read_bytes()).hexdigest()
if any(folder.glob('*.jpg')) and (not stamp.exists() or stamp.read_text() != signature):
    raise ValueError('旧帧与本次 SDK 轨迹不符，请改用新的 CAKE_TEMP 目录')
stamp.write_text(signature)
for it in os.environ.get('CAKE_FRAMES','0 88 131 222 324 400 540 612 704 819 896 998').split():
    for i in (range(*map(int,it.split(':'))) if ':' in it else [int(it)]):render(i)
