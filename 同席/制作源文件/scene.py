"""Blender Cycles. Run from the project directory. All dimensions are in metres."""
import bpy,os,random,math,json,time,sys
from math import sin,cos,atan2,pi,sqrt
from mathutils import Vector,Matrix,Euler
from pathlib import Path
import xml.etree.ElementTree as ET
P=Path(os.environ.get('TX_TEMP','/tmp/txfilm'))
ASSET=Path(os.environ.get('TX_ASSET',Path(__file__).resolve().parents[2] / 'B601-RS/model'))
bpy.ops.wm.read_factory_settings(use_empty=True)
random.seed(36);u=random.uniform;pick=random.choice
s=bpy.context.scene
s.render.engine='CYCLES'
p=bpy.context.preferences.addons['cycles'].preferences
p.compute_device_type='OPTIX'
p.refresh_devices()
for d in p.devices:d.use=d.type=='OPTIX'
if any(d.use for d in p.devices):s.cycles.device='GPU'
s.render.use_persistent_data=True
s.cycles.samples=int(os.environ.get("TX_SAMPLES",8));s.cycles.max_bounces=4;s.cycles.diffuse_bounces=2
s.cycles.glossy_bounces=2;s.cycles.sample_clamp_indirect=3;s.cycles.use_denoising=True
if s.cycles.device=='GPU':s.cycles.denoiser='OPTIX'
s.cycles.use_adaptive_sampling=False
s.render.resolution_percentage=100
s.render.resolution_x=int(os.environ.get('TX_W',1280));s.render.resolution_y=9*s.render.resolution_x//16
s.render.image_settings.file_format='JPEG';s.render.image_settings.quality=97
s.view_settings.view_transform='AgX'
s.view_settings.look='AgX - Medium High Contrast'
s.view_settings.exposure=0
s.world=bpy.data.worlds.new('Sun room')
s.world.use_nodes=True;s.world.node_tree.nodes.get('Background').inputs[0].default_value=(.79,.87,1,1);s.world.node_tree.nodes.get('Background').inputs[1].default_value=.40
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
ivory=mat('Porcelain','fff2d4',.22);milk=mat('Almond','f9edda',.31);orange=mat('Paprika','e54a26',.24)
green=mat('Juniper','174b42',.29);deep=mat('Ink','192626',.48)
jade=mat('Celadon','9bb799',.27);brass=mat('Gold','dea865',.27,.72)
silver=mat('Inox','c8cec9',.25,.87);iron=mat('Titanium','41504c',.31,.74)
light=mat('Amber','ff7132',.32,0,2.5)
wood=texture(mat('Oak','d3a26d',.39),'c78c5d','f0cd93',6,(.9,26,26),4,.6,.0004)
walnut=texture(mat('Walnut','82432c',.39),'643320','b27046',8,(2,17,19),3,.5)
fabric=texture(mat('Linen','cdc7a2',.74),'c5b791','f9ebc9',508,(1,1,1),2,0,.0004)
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
lightarea((1.35,.68,1.45),(.3,0,.05),48,1,(1,.89,.72))
lightarea((-.3,-1,1.35),(.3,0,.1),31,1.5,(1,.97,.92))
lightarea((-.75,.6,.98),(.24,.1,.15),22,.65,(1,.87,.64))
# Real RS visual meshes; finish is a concept colourway
motion=json.loads((P/'motion.json').read_text());arm={}
from hashlib import sha256
if motion.pop('model_sha256', None) != sha256((ASSET/'00_arm_rs_asm_v3.xml').read_bytes()).hexdigest():
    raise ValueError('请先用当前 SDK 模型运行 motion.py')
for section in ET.parse(ASSET/'00_arm_rs_asm_v3.xml').getroot().iter('body'):
    name=section.get('name');arm[name]=node()
    for g in section.findall('geom'):
        if g.get('group')!='1':continue
        part=g.get('mesh')
        bpy.ops.wm.stl_import(filepath=str((ASSET/'meshes'/(part+'.STL')).resolve()))
        o=bpy.context.object;o.parent=arm[name]
        ma=milk
        if ('green' in part or 'badge_with_counters' in part):ma=orange
        if 'black' in part or 'motor' in part:ma=green
        if part.startswith('cnc'):ma=ivory
        if part in ['pla_left','pla_right']:ma=iron
        if part in ('cnc_left','cnc_right'):ma=silver
        if part=='base_link':ma=green
        o.data.materials.append(ma)
# Table
box((.335,0,-.036),(1.65,1.35,.072),wood,.034)
for x in [-.355,1.02]:
 for y in [-.535,.535]:tube((x,y,-.39),.045,.72,walnut)
# Soup pot
pot=node((.46,0,0))
tube((0,0,.012),.116,.023,green,pot,96)
ring((0,0,.014),.116,.0015,brass,pot)
lathe((0,0,0),[(0,.023),(.104,.023),(.116,.024),(.123,.029),(.129,.039),(.134,.064),(.137,.115),(.137,.119),(.133,.121),(.129,.118),(.124,.067),(.119,.05),(.115,.044),(0,.044)],orange,pot,112)
ring((0,0,.120),.135,.004,ivory,pot,108);ring((0,0,.112),.137,.0016,brass,pot,108)
for side in [-1,1]:
    rod((side*.128,0,.092),(side*.163,0,.092),.011,brass,pot)
    box((side*.164,0,.092),(.033,.105,.029),green,.012,pot)
for i in range(64):
 a=(i-12)*2*pi/64
 x=.029*cos(a)
 z=.012*sin(a)*cos(a)*1.7
 if i==0:logo=[]
 logo.append((x,-sqrt(.135**2-x**2)-.001,.08+z))
path(logo+[logo[0]],.0019,ivory,pot)
broth=texture(mat('Tomato broth','bd3b12',.19),'c5280a','ffad22',38,(1,1,1),3,1,.001)
tube((0,0,.099),.129,.004,broth,pot,120)
oil=mat('Chilli oil','ff9e21',.17);scallion=mat('Scallion','6caa32',.28)
mush=mat('Mushroom','75412a');tender=mat('Tofu','ffda8e',.45);red=mat('Tomato','ed3e14',.26)
for i in range(5):
    a=i*1.26+.4;x=.097*cos(a);y=.097*sin(a)
    ob=node((x,y,.101),pot);ob.rotation_euler.z=a
    if i%2:
        ball((0,0,-.003),(.021,.021,.015),mush,ob)
        for j in range(3):
            oo=ball((0,0,.011),(.015,.0018,.0019),tender,ob);oo.rotation_euler.z=j*pi/3+.1
    else:
        ball((0,0,-.004),(.021,.034,.016),red,ob)
        ball((.004,0,-.002),(.014,.025,.016),oil,ob)
for i in range(115):
    a=u(-pi,pi);r=u(.066,.124);x=r*cos(a);y=r*sin(a)
    if i%5==0:
        o=tube((x,y,.103),.004,.008,scallion,pot,12);o.rotation_euler=(u(0,2),0,a)
    else:
        b=u(.0009,.0037);ball((x,y,.101),(b,b,b*.35),oil,pot,10)
# Tray, empty nest and ready light
for k in [1,-1]:
    dock=node((.46*cos(.58),k*.46*sin(.58),0))
    da=jade if k==1 else green
    tube((0,0,.007),.094,.014,da,dock,84)
    tube((0,0,.014),.085,.004,ivory,dock,84)
    ring((0,0,.016),.089,.005,da,dock)
    ring((0,0,.016),.064,.002,brass,dock)
    box((.071,-.065,.012),(.046,.038,.021),da,.007,dock)
    txt('A' if k==1 else 'OUT',(.071,-.065,.023),.019 if k==1 else .014,ivory,dock)
basket=node()
for j in range(11):
    ring((0,0,.003+j*.0068),.042+.017*(j/10)**.54,.0012 if j in [0,10] else .00075,silver,basket,56)
for i in range(38):
    a=i*pi/19
    path([((.042+.017*(j/10)**.54)*cos(a),(.042+.017*(j/10)**.54)*sin(a),.003+j*.0068)for j in range(11)],.00077,silver,basket)
    rod((0,0,.003),(.042*cos(a),.042*sin(a),.003),.0009,silver,basket)
ring((0,0,.07),.059,.003,silver,basket)
for side in [-1,1]:
    rod((0,side*.059,.069),(0,side*.059,.110),.004,silver,basket)
    ball((0,side*.059,.072),(.006,)*3,brass,basket)
box((0,0,.11),(.014,.126,.009),silver,.004,basket)
box((0,0,.122),(.028,.03,.022),iron,.004,basket)
box((0,0,.148),(.058,.034,.057),orange,.006,basket)
box((0,0,.1755),(.061,.044,.008),green,.003,basket)
for k in [-1,1]:
    for j in range(-3,4):box((.006*j,k*.01673,.148),(.002,.00053,.035),brass,.0002,basket)
txt('A',(0,0,.1798),.026,ivory,basket)
# Lobed chrysanthemum leaves
greens=[mat('Greens',c,.42)for c in ['37832d','779f1d','599b26','6ba336','235e21']]
rib=mat('Stem','afcf55')
def leaf(base,a,h,w,slope,par,colour=None):
    group=node(base,par);group.rotation_euler=(0,slope,a)
    verts=[];faces=[];mid=[];m=colour or pick(greens)
    for j in range(21):
        t=j/20;v=w*(sin(pi*t)**.68)*(.76+.24*cos(t*pi*10))
        mid.append((h*.18*t*t,0,h*t))
        for i in [-1,0,1]:
            verts.append((h*.18*t*t-abs(i)*v*.36,v*i,h*t+v*.32*abs(i)))
        if j:
            for col in range(2):
                f=(j-1)*3+col;faces.append((f,f+1,f+4,f+3))
    mesh('Leaf',verts,faces,m,(0,0,0),group,True)
    path(mid,.00056,rib,group)
for i in range(46):
    a=i*2.401;r=u(.008,.034);h=u(.049,.068)
    x=r*cos(a);y=r*sin(a)
    if abs(x)<.014: x=.014 if x>=0 else -.014
    rod((x*.32,y*.32,.008),(x,y,.036),.0018,rib,basket)
    leaf((x,y,.034),a,h,u(.012,.021),u(.10,.34),basket)
drops=[]
for i in range(9):
    a=i*2.4
    drops.append(ball((0,0,0),(.0026,.0026,.0054),oil,pot,14))
# Table screen
display=node((-.095,-.242,.003));display.rotation_euler.z=.52
box((0,0,.013),(.233,.107,.019),green,.009,display)
box((0,.008,.064),(.052,.02,.104),brass,.007,display)
bezel=node((0,0,.145),display);bezel.rotation_euler.x=-.27
box((0,0,0),(.260,.02,.16),milk,.009,bezel)
box((0,-.009,0),(.251,.005,.15),deep,.002,bezel)
scr=mat('LCD','ffffef',.4);tree=scr.node_tree;sh=tree.nodes['Principled BSDF']
tex=tree.nodes.new('ShaderNodeTexImage');screens=[bpy.data.images.load(str(P/f'screen{i}.png')) for i in range(25)];tex.image=screens[0]
tree.links.new(tex.outputs[0],sh.inputs['Base Color']);tree.links.new(tex.outputs[0],sh.inputs['Emission Color']);sh.inputs['Emission Strength'].default_value=.62
face=mesh('Display',[(-.12,0,-.0667),(.12,0,-.0667),(.12,0,.0667),(-.12,0,.0667)],[(0,1,2,3)],scr,(0,-.012,0),bezel)
uv=face.data.uv_layers.new()
for i,k in enumerate([(0,0),(1,0),(1,1),(0,1)]):uv.data[i].uv=k
# Four places set for dinner
tea=mat('Tea','7e3c0e',.12);beef=mat('Marbled beef','d65345')
for i,(x,y,a) in enumerate([(.05,.503,pi),(.715,.498,pi),(.885,-.462,.42),(.082,-.514,0)]):
    place=node((x,y,.001));place.rotation_euler.z=a
    box((0,0,.002),(.332,.223,.004),fabric,.002,place)
    for k in [-1,1]:
        for gap in [.142,.148]:box((gap*k,0,.0041),(.002,.218,.0003),green,0,place)
    bowl=node((.01,0,.005),place)
    tube((0,0,.004),.081,.009,ivory,bowl)
    ring((0,0,.01),.079,.003,brass,bowl)
    lathe((0,0,.008),[(0,0),(.033,0),(.034,.008),(.046,.012),(.055,.022),(.061,.042),(.062,.057),(.061,.059),(.058,.059),(.055,.041),(.044,.022),(.030,.013),(0,.013)],jade if i%2 else green,bowl)
    lathe((0,0,.008),[(.0615,.059),(.058,.060),(.056,.041),(.044,.023),(.030,.014),(0,.014)],ivory,bowl)
    ring((0,0,.067),.060,.0015,brass,bowl)
    box((.114,.055,.009),(.044,.018,.011),orange,.004,place)
    for X in [.106,.119]:
        rod((X,-.101,.008),(X,.104,.019),.0032,walnut,place)
        rod((X,-.078,.0093),(X,-.072,.0096),.0034,brass,place)
    cup=node((-.106,.062,.004),place)
    tube((0,0,.037),.032,.073,ivory,cup)
    tube((0,0,.0737),.029,.0018,tea,cup)
    ring((0,0,.073),.031,.0015,green,cup)
    box((0,-.276,-.24),(.38,.38,.064),walnut,.025,place)
    box((0,-.454,.022),(.40,.047,.20),green,.023,place)
    for k in [-1,1]:rod((k*.16,-.452,.071),(k*.16,-.445,-.281),.017,walnut,place)
def plate(x,y,r,m):
    o=node((x,y,0));lathe((0,0,0),[(0,.002),(r*.68,.002),(r*.89,.009),(r,.021),(r,.024),(r*.966,.025),(r*.83,.015),(r*.70,.011),(0,.011)],m,o)
    ring((0,0,.024),r-.002,.0016,brass,o)
    return o
o=plate(.722,.073,.104,ivory)
for j in range(2):
 for k in range(5):
    roll=node(((j-.5)*.068,(k-2)*.03,.027),o);roll.rotation_euler.y=pi/2
    tube((0,0,0),.0147,.064,beef,roll,24)
    for z in [-.031,-.011,.003,.026,.031]:ring((0,0,z),.0145,.0016,ivory,roll,24)
    for r in [.005,.011]:ring((0,0,.032),r,.001,ivory,roll,24)
o=plate(.708,-.173,.098,green)
for k in range(14):
    a=k*2.4;r=.018*sqrt(k);x,y=r*cos(a),r*sin(a)
    if k%2:ball((x,y,.035),(.018,)*3,ivory,o)
    else:box((x,y,.032),(.032,.03,.029),tender,.003,o).rotation_euler.z=a
o=plate(.928,.004,.093,ivory)
for k in range(23):
    a=k*2.4;r=u(.011,.061);leaf((r*cos(a),r*sin(a),.014),a,.083,.024,u(.1,.55),o)
# Room, trim & objects on rear counter
wall=mat('Plaster','eedaba',.75);tile=mat('Tile','789b81',.36)
box((0,0,-.78),(6,6,.05),wood)
box((0,1.75,1),(6,.07,4),wall)
box((-1.51,0,1),(.1,5,4),wall)
box((0,1.477,-.334),(3.6,.543,.834),green,.02)
box((0,1.477,.113),(3.6,.61,.064),wood,.013)
for j in range(-5,6):
    box((j*.37,1.2,-.316),(.364,.023,.774),green,.006)
    box((j*.37,1.17,.006),(.149,.015,.015),brass,.006)
for i in range(-11,15):
 for j in range(5):box((i*.13,1.696,.20+j*.13),(.127,.027,.128),tile,.004)
box((0,1.60,.796),(3.8,.31,.04),walnut,.009)
for xx in [-1.21,-.65,.46,1.3]:
 for j in range(3):
    h=u(.096,.17)
    tube((xx+.094*j,1.42,.147+h/2),.04,h,pick([jade,ivory,green]),n=32)
    tube((xx+.094*j,1.42,.15+h),.043,.016,walnut)
for x,y,z in [(-.29,.16,0),(-.15,1.4,.146),(.98,1.44,.146)]:
    tube((x,y,z+.063),.068,.123,ivory)
    for j in range(30):
        a=j*2.4;r=u(.02,.058)
        leaf((x+r*cos(a),y+r*sin(a),z+.119),a,u(.079,.15),u(.019,.04),u(.23,1.28),None)
exec(compile(Path(__file__).with_name('camera.py').read_text(),'camera.py','exec'))
