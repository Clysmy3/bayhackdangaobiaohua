"""Standalone Blender rendering of the cake concept. Units in metres."""
from pathlib import Path
from math import sin,cos,pi,atan2,sqrt,exp
from mathutils import Vector,Matrix
import os,sys,math,random,time,json,bpy
import xml.etree.ElementTree as ET
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from 花瓣 import Petal, nozzle_sections, faces, SIDES, SETTLE
from 手法 import MOUND, SPANS, LAST, END, LIP, zrot
import numpy as np
ASSET=Path(os.environ.get('B601_ASSET', HERE.parents[2]/'B601-RS/model'))
TMP=Path(os.environ.get('CAKE_TEMP','/tmp/bayhack-piping'))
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
# A fixed elbow joins a narrow, asymmetrical petal mouth to the handle.
# All hardware below is tied to the solved gripper, never to the turntable.
tip=node()
steel=rgb("Brushed steel","dbd9d8",.24,.92)
brass=rgb("Satin brass","d99962",.27,.79)
shell=nozzle_sections()
def loft(name,rings,m,par,reverse=False,caps=False):
    f=faces(len(rings),len(rings[0]),caps)
    if reverse:f=[tuple(reversed(x)) for x in f]
    return mesh(name,rings.reshape(-1,3).tolist(),f,m,(0,0,0),par,True)
loft("Petal tip",shell,steel,tip)
inner=shell[:2].copy()
inner[:,:,1]*=.79
inner[:,:,0]=inner[:,:,0]*.98-.00009
inner[:,:,2]=inner[:,:,2]*.98+.00013
loft("Lip",np.array([shell[0],inner[0],inner[1]]),steel,tip)
mesh("Slit",inner[1],[tuple(range(64))],oxide,(0,0,0),tip)
# A visible brass stripe and a red registration mark follow wrist rotation.
for sign in [-1,1]:
    pts=[]
    for p1 in range(7):
        pt=shell[p1,16 if sign==1 else 48].copy()
        pt[1]+=sign*.00004
        pts.append(pt)
    path(pts[2:],.00024,brass,tip)
    pts=[(shell[h,7 if sign==1 else 57]).tolist() for h in range(4,7)]
    path(pts,.00040,berry,tip)
nozzle_axis=Vector((-.95,0,.312)).normalized()
def collar(axis,center,r,h,m):
    o=tube(center,r,h,m,tip,72)
    o.rotation_euler=Vector(axis).to_track_quat('Z','Y').to_euler()
    return o
rear=Vector((-.040,0,.021))
for start,r,h,m in [(.001,.0119,.003,gold),(.006,.0122,.008,plum),(.010,.0126,.0016,gold)]:
    collar(nozzle_axis,rear+start*nozzle_axis,r,h,m)
def splinepts(a,b,c,d,n=36):
    result=[]
    for j in range(n+1):
        t=j/n
        result.append(Vector(a)*(1-t)**3+Vector(b)*3*t*(1-t)**2+Vector(c)*3*t*t*(1-t)+Vector(d)*t**3)
    return result
path(splinepts(rear+.009*nozzle_axis,(-.079,0,.034),(-.033,0,.048),(-.033,0,.078)),.0093,ceramic,tip)
handle=node((-.033,0,.017),tip)
box((0,0,.111),(.046,.032,.058),berry,.0035,handle)
box((0,0,.143),(.046,.040,.006),plum,.0025,handle)
for side in [-1,1]:
    for zz in (.087,.135):rod((side*.022,-.012,zz),(side*.022,.012,zz),.0012,gold,handle)
    for zz in (.095,.127):
        screw=tube((side*.0226,0,zz),.0028,.0013,steel,handle);screw.rotation_euler.y=pi/2
tube((0,0,.071),.0128,.029,ceramic,handle)
for z,sz,m in [(.079,.005,gold),(.060,.009,plum),(.055,.003,gold)]:
    tube((0,0,z),.013,sz,m,handle)
tube((0,0,.153),.011,.015,steel,handle)
tube((0,0,.163),.0075,.012,plum,handle)
ring((0,0,.157),.011,.001,gold,handle)
# A fixed motor plinth and a separately driven decorated cake board.
cx,cy,top=study['center']
stand=node((cx,cy,0))
cake=node((cx,cy,0))
tube((0,0,.005),.099,.010,plum,stand,128)
tube((0,0,.012),.096,.006,ceramic,stand,128)
ring((0,0,.011),.096,.0009,gold,stand,128)
tube((0,0,.016),.072,.006,oxide,stand,128)
for th in [-1.16,1.15,0.]:
    d=node((0,0,0),stand);d.rotation_euler.z=th
    box((.093,0,.0151),(.005,.005,.0012),berry,.0005,d).rotation_euler.z=.785
lathe((0,0,0),[(0,.017),(.089,.017),(.093,.019),(.093,.023),(.091,.025),(0,.025)],ceramic,cake,144)
ring((0,0,.020),.0929,.00072,gold,cake,144)
ring((0,0,.025),.088,.00046,gold,cake,144)
ring((0,0,.025),.072,.00045,gold,cake,144)
for i in range(72):
    ob=node((0,0,0),cake);ob.rotation_euler.z=i*pi/36
    box((.084,0,.02501),(.006 if i%6==0 else .0026,.00062,.00011),brass if i%6 else plum,.00004,ob)
    if i%6==0:
        txt(str(i*5),(.077,0,.02507),.0034,plum,ob).rotation_euler.z=pi/2
    if i==0:
        box((.092,0,.0218),(.003,.007,.004),berry,.0007,ob)
        box((.084,0,.02511),(.006,.0036,.00024),berry,.00012,ob)
# Small 12 cm cake with a prepared smoothed surface, no pre-baked flower.
lathe((0,0,0),[(0,.025),(.057,.025),(.059,.026),(.060,.028),(.060,.083),(.0598,.085),
                (.0592,.086),(.058,.08675),(.056,.087),(0,.087)],cream,cake,192)
for j in range(8):ring((0,0,.031+j*.0061),.05974,.00045,cream,cake,144)
# Pale pink hand-finished scallop at the bottom, away from the work surface.
for j in range(56):
    c=node((0,0,0),cake);c.rotation_euler.z=j*pi/28
    for k in range(4):
        b=ball((.0604+k*.00018,-.001+.00045*k,.029-.00077*k),(.0029,.0047,.0026),ice,c,16)
        b.rotation_euler.x=-.29
    if not j%4:ball((.0605,.0001,.032),(.0011,)*3,gold,c,16)
# Sparse sugar pearls, placed before the demo. Their asymmetry makes the
# board rotation legible even in a tight crop. Diameter stays within 3.6 mm.
pearls=[rgb("Rose sugar","d96272",.32),rgb("Champagne sugar","dfaf69",.25,.69),rgb("Peach sugar","f59791",.36)]
def sprinkles():
    rng=random.Random(2407)
    for deg,group_size in [(6,7),(47,5),(103,11),(151,6),(204,4),(282,14),(321,3)]:
        used=[]
        for j in range(group_size):
            for _ in range(30):
                r=rng.uniform(.041,.054)
                a=math.radians(deg+rng.uniform(-group_size,group_size))
                radius=(rng.uniform(.00136,.0018) if j==0 else rng.uniform(.00035,.0011))
                x,y=r*cos(a),r*sin(a)
                if all((x-u)**2+(y-v)**2>(radius+w+.0008)**2 for u,v,w in used):break
            else:continue
            used.append((x,y,radius))
            ball((x,y,top+radius*.73),(radius,radius,radius),pearls[(j+deg)%3],cake,18)
sprinkles()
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
    p0=Matrix(m)@Vector((-.033,0,.184))
    p1=p0+Matrix(m).to_3x3()@Vector((.022,.018,.142))
    p3=Vector(pump.matrix_world@Vector((.057,0,.108)))
    p2=p3+Vector((.12,0,.272))
    for i,cp in enumerate(hose.data.splines[0].points):
        u1=i/48;v=1-u1
        cp.co=(*(p0*v**3+p1*(3*v*v*u1)+p2*(3*v*u1*u1)+p3*u1**3),1)
# A continuous material across the petal, pink at the heel, pale at the edge.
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
def butter(name,colors):
    m=mat(name,colors[1],.43)
    n=m.node_tree; BS=n.nodes['Principled BSDF']
    BS.inputs['Subsurface Weight'].default_value=.075
    BS.inputs['Subsurface Scale'].default_value=.0016
    BS.inputs['Subsurface Radius'].default_value=(1.,.55,.38)
    BS.inputs['Specular IOR Level'].default_value=.27
    attr=n.nodes.new('ShaderNodeAttribute');attr.attribute_name='lip_height'
    cr=n.nodes.new('ShaderNodeValToRGB')
    cr.color_ramp.interpolation='B_SPLINE'
    cr.color_ramp.elements[0].color=color(colors[0])
    cr.color_ramp.elements[1].color=color(colors[-1])
    cr.color_ramp.elements.new(.62).color=color(colors[1])
    v=n.nodes.new('ShaderNodeTexCoord')
    noise=n.nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value=2450;noise.inputs['Detail'].default_value=3.4
    b=n.nodes.new('ShaderNodeBump')
    b.inputs['Distance'].default_value=.000165;b.inputs['Strength'].default_value=.52
    n.links.new(v.outputs['Object'],noise.inputs['Vector'])
    n.links.new(noise.outputs['Fac'],b.inputs['Height']);n.links.new(b.outputs[0],BS.inputs['Normal'])
    n.links.new(attr.outputs['Fac'],cr.inputs[0]);n.links.new(cr.outputs[0],BS.inputs['Base Color'])
    air_pockets(m,1870,.000107)
    return m
sweets=[butter('Rose '+str(i),cs) for i,cs in enumerate([
    ('dc5167','e35f75','f99fa2'),('d75770','ef7686','ffb8b6'),
    ('df687c','f8909a','ffc3b7'),('e57882','f7989f','ffd3c2')])]
bloom=node((0,0,top),cake)
bud=mat("Prepared cone","d95770",.48)
air_pockets(bud,1350,.00016)
lathe((0,0,0),MOUND,bud,bloom,80)
petals=[Petal(e) for e in SPANS]
displayed={}
def flower(i):
    for petal in petals:
        e=petal.event;j=e['id']
        prev=displayed.get(j)
        if prev is not None and prev[1] and i>=e['b']+SETTLE:continue
        if prev is not None:
            old=prev[0]
            geom=old.data
            bpy.data.objects.remove(old,do_unlink=True)
            bpy.data.meshes.remove(geom)
            del displayed[j]
        pts=petal.geometry(i)
        if pts is None:continue
        o=mesh('Petal %02d'%j,pts.reshape(-1,3).tolist(),faces(len(pts)),
               sweets[petal.row],(0,0,0),bloom,True)
        attr=o.data.attributes.new('lip_height','FLOAT','POINT')
        attr.data.foreach_set('value',np.tile(petal.v,len(pts)).astype(np.float32))
        displayed[j]=(o,i>=e['b']+SETTLE)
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
    if mode=='wrist':
        orbit(-99,16,.428,.090,-.053,0,14,55)
    elif mode=='close':
        orbit(-81,40,.110,.014,-.009,0,42)
    elif mode:
        orbit(*map(float,mode.split(',')))
    elif i<51:
        placecam((1.045,-.95+.00175*i,.71),(.237,.012,.197),37,6)
    elif i<159:
        k=(i-51)/108
        orbit(85-14*k,42+12*k,.082-.015*k,.014,-.004,0,51)
    elif i<283:
        k=(i-159)/124
        orbit(-95+18*k,32+6*k,.078,.016,-.004,0,45)
    elif i<405:
        k=(i-283)/122
        orbit(-66-16*k,28+6*k,.440-.036*k,.019,-.026,0,23,59)
    elif i<522:
        k=(i-405)/117
        orbit(64+14*k,23+6*k,.094,.015,-.005,0,43)
    elif i<641:
        k=(i-522)/119
        orbit(-81,53+11*k,.093,.012,-.004,0,50)
    elif i<763:
        k=(i-641)/122
        orbit(-111+16*k,16,.520-.052*k,.077,-.068,0,17,59)
    elif i<885:
        orbit(-81,35,.107,.014,-.005,0,42)
    elif i<1006:
        k=(i-885)/121
        orbit(102-14*k,56+11*k,.105,.012,-.004,0,50)
    elif i<1082:
        k=(i-1006)/76
        orbit(-100+17*k,24+7*k,.110,.013,-.004,0,45)
    elif i<1122:
        k=(i-1082)/40
        orbit(-72,27+7*k,.370,-.025,-.008,0,14,63)
    else:
        k=(i-1122)/62
        orbit(-72-7*k,51+11*k,.103-.008*k,.013,0.,0.,44)
def frame(i):
    a=study['frames'][i]
    for name,mat4 in a['frames'].items():arm[name].matrix_world=Matrix(mat4)
    tip.matrix_world=Matrix(a['tool'])
    update_hose(a['tool'])
    f=sum(r['state'][6] for r in study['frames'][:i+1])/480.
    press.location.z=.219-.012*f
    piston.location.z=.239-.012*f
    flower(i)
    cake.rotation_euler.z=math.radians(-a['state'][5])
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
for it in os.environ.get('CAKE_FRAMES','0 72 118 190 340 423 625 671 818 930 1040 1100').split():
    for i in (range(*map(int,it.split(':'))) if ':' in it else [int(it)]):render(i)
