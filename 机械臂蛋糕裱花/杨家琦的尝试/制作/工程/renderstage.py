from bpy_extras.object_utils import world_to_camera_view
def hide(root,yes=True):
 root.hide_render=yes
 for o in root.children_recursive:o.hide_render=yes
mode=os.environ.get('MODE','top')
isleft=mode in ['macL','bag','hand']
fullrig=mode in ['product','cast','wide','robot','park','setup','widefull','wristmatch']
showcake=mode in ['product','wide','widefull','macL','macR','top','finish','setup','hero','cake','studio']
s.render.resolution_y=round(s.render.resolution_x*float(os.environ.get('ASP',.5625)))
s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGBA';s.render.image_settings.compression=25
s.render.film_transparent=mode not in ['top','finish','studio']
# High-frequency roughness, a glancing wash on the star's ridges.
if mode in ('macL','macR'):
 lightarea((.585,.165,.149),(.44,.063,.077),.156,.042,(1,.88,.85) if isleft else (1,.97,.95),'RECTANGLE')
s.view_settings.look='AgX - Medium High Contrast';s.view_settings.exposure=float(os.getenv('EXPO','-.06'))
# The tabletop stays behind the ceramic.
floor=box((.441,0,-.014),(2.,2.,.028),oak,.004)
if mode not in ['top','finish','studio']:hide(floor)
if mode=='product':
 hide(floor,False)
 floor.is_shadow_catcher=True
if mode in ['top','finish','studio']:
 # Narrow rays across bleached white oak.
 texture(oak,'b98958','edd3a7',8,(1.,12.,24.),5,.58,.0003)
hide(cake,not showcake)
for o in arm.values():hide(o,not fullrig)
hide(hose,not fullrig);hide(pump,not fullrig)
hide(tip,mode in ['top','piece','cream','cake','hero','studio','flowmatch'])
if isleft:
 for o in list(tip.children):
  if o.location.z>.031 or (o.type=='CURVE' and o.data.bevel_depth>.0002):hide(o)
 # Multi-panel folded pastry bag. Axial seams and tiny creases break its highlights.
 linen=texture(rgb('Fine linen','fff4d8',.72),'d9c6ae','f7eedb',1260,(1.1,1.1,.45),3,.1,.00019)
 rows=65;N=144
 points=[]
 for k in range(rows):
  t=k/(rows-1);z=.029+.164*t
  rad=.0115+.040*t**.89-.029*arc.ease(t,.76,1.)
  for j in range(N):
   a=2*pi*j/N
   r=rad*(1+.037*sin(6*a+.8*t)+.027*sin(11*a+.9*t+sin(7*t))+.018*sin(17*a+2.4*t+.9*sin(t*12))+.004*sin(a*45+t*4))
   points.append((r*cos(a),r*sin(a),z+.0014*t*cos(a*7)))
 mesh('Hand folded piping bag',points,faces(rows,N),linen,(0,0,0),tip,True)
 ring((0,0,.031),.012,.0011,linen,tip)
 for j in [8,81,116]:path([points[j+d*N] for d in range(rows)],.00031,linen,tip)
 if mode=='hand':hide(cake)
if mode in ['wristmatch','flowmatch']:
 hide(pump)
 # The counter and cake are live-action plates here. Keep the cake in reflections.
 hide(cake,False)
 for ob in cake.children_recursive:
  ob.visible_camera=False
  ob.visible_shadow=False
 for x,y,z,width,height,col,energy in [(.697,.01,.133,.044,.22,(.83,.94,1.),1.05),(.275,.046,.115,.072,.214,(1.,.911,.793),.71),(.513,-.235,.167,.024,.147,(.9,.9,1.),.61),(.501,.31,.099,.113,.202,(1.,.96,.89),1.)]:
  lightarea((x,y,z),(.487,.046,.11),energy*.163,width,col,'RECTANGLE')
  g=list(bpy.data.lights)[-1]
  g.size_y=height
  g.diffuse_factor=.1
if mode=='fore':
 # A closeup retaining the real 6th axis, gripper and full dispensing attachment.
 # A gripper transform repositions the existing assembly about its nozzle centre.
 from mathutils import Matrix
 ref=study['frames'][401]
 import math
 orig=Matrix(ref['tool'])
 t=Matrix.Rotation(math.radians(-29),4,'Y')
 t.translation=Vector((cx,cy,top))
 tip.matrix_world=t
 tr=t@orig.inverted()
 for name,mat4 in ref['frames'].items():
  arm[name].matrix_world=tr@Matrix(mat4)
  hide(arm[name],False)
 update_hose(t);hide(hose,False)
if mode=='finish':
 # Top shot only the end effector leaves frame, main actuator stays outside the field.
 hide(adapter)
 tube((0,0,.143),.0138,.127,ceramic,tip)
 for z in [.084,.087,.151]:ring((0,0,z),.014,.00068,gold,tip)
 tube((0,0,.115),.020,.035,plum,tip)
 tube((0,0,.130),.0204,.011,berry,tip)
bgl=s.world.node_tree.nodes['Background']
for steelmat in bpy.data.materials:
 if steelmat.name.startswith('Brushed steel'):
  m=steelmat.node_tree
  v=m.nodes.new('ShaderNodeTexCoord');q=m.nodes.new('ShaderNodeVectorMath');q.operation='MULTIPLY';q.inputs[1].default_value=(1.,1.,11.)
  n=m.nodes.new('ShaderNodeTexNoise');n.inputs['Scale'].default_value=2320;n.inputs['Detail'].default_value=2
  b=m.nodes.new('ShaderNodeBump');b.inputs['Strength'].default_value=.21;b.inputs['Distance'].default_value=.000006
  m.links.new(v.outputs['Object'],q.inputs[0]);m.links.new(q.outputs[0],n.inputs[0]);m.links.new(n.outputs['Fac'],b.inputs['Height']);m.links.new(b.outputs[0],m.nodes['Principled BSDF'].inputs['Normal'])
if isleft:
 bgl.inputs[0].default_value=(.68,.71,.74,1);bgl.inputs[1].default_value=.31
 lightarea((.29,-.18,.37),(.44,.03,.074),.47,.22,(1,.78,.61))
 lightarea((.22,.28,.36),(.45,.05,.06),1.95,.18,(1,.85,.72),'RECTANGLE')
 lightarea((.83,.02,.23),(.48,.03,.08),.49,.21,(1,.61,.39))
 lightarea((.52,.54,.37),(.44,.05,.08),.6,.24,(.64,.72,1))
else:
 bgl.inputs[0].default_value=(.88,.94,1.,1);bgl.inputs[1].default_value=.285
 lightarea((-.15,.42,.57),(.39,.03,.12),15,.41,(1,.96,.88),'SQUARE')
 lightarea((.35,-.81,.70),(.44,.02,.13),3.3,.63,(1,.92,.82))
 lightarea((1.,.28,.68),(.37,.02,.08),1.6,.25,(.82,.94,1))
 lightarea((.13,.92,.41),(.44,.05,.10),4.,.46,(.87,.96,1))
 lightarea((-.38,-.11,.5),(.31,.01,.12),4.0,.52,(.87,.90,1))
"""Studio flags seen only in the reflection of steel in the macro lenses."""
if mode in ['macR','macL','finish']:
 # The lens faces real countertops in this insert. A second image of each
 # room provides specular lighting for the cone and the bright edge of the cut.
 w=s.world.node_tree
 def worldnode(n):
  return w.nodes.new('ShaderNode'+n)
 # Gentle color only on glossy rays. Diffuse illumination stays on the area lights.
 tc=worldnode('TexCoord')
 map0=worldnode('Mapping')
 env=worldnode('TexEnvironment')
 env.image=bpy.data.images.load(str(Path(os.environ['W'])/'img'/('openL.png' if isleft else 'hero.png')))
 w.links.new(tc.outputs['Generated'],map0.inputs['Vector'])
 map0.inputs['Rotation'].default_value=(.11,.04,.7 if isleft else 2.52)
 w.links.new(map0.outputs[0],env.inputs['Vector'])
 split=worldnode('SeparateXYZ')
 w.links.new(tc.outputs['Generated'],split.inputs[0])
 heading=worldnode('Math');heading.operation='ARCTAN2'
 w.links.new(split.outputs['Y'],heading.inputs[0]);w.links.new(split.outputs['X'],heading.inputs[1])
 m=worldnode('MapRange')
 w.links.new(heading.outputs[0],m.inputs[0]);m.inputs[1].default_value=-pi;m.inputs[2].default_value=pi
 ramps=worldnode('ValToRGB');w.links.new(m.outputs[0],ramps.inputs[0])
 ramp=ramps.color_ramp;ramp.interpolation='EASE'
 ramp.elements[0].color=(.24,.24,.24,1);ramp.elements[1].color=(.24,.24,.24,1)
 flags=[(.028,.34),(.064,0.02),(.106,.012),(.112,1.6),(.149,2.2),(.163,.065),(.19,.03),(.202,.26),(.211,.042),(.255,.075),(.302,.58),(.355,.34),(.372,1.85),(.379,.12),(.422,.015),(.44,.61),(.518,.48),(.545,.16),(.626,.019),(.648,.014),(.669,2.52),(.718,.84),(.768,.075),(.806,.116),(.833,1.7),(.875,.009),(.942,.11),(.972,.028)]
 for j,(t,v1) in enumerate(flags):
  v1*=.76
  col=(1.018,.977,.897) if isleft else (.94,.968,1.035)
  e=ramp.elements.new(t);e.color=(*[v1*c for c in col],1.)
 mix=worldnode('MixRGB');mix.blend_type='ADD';mix.inputs[0].default_value=.34 if isleft else .22
 w.links.new(ramps.outputs[0],mix.inputs[1]);w.links.new(env.outputs['Color'],mix.inputs[2])
 refl=worldnode('Background')
 w.links.new(mix.outputs[0],refl.inputs[0]);refl.inputs['Strength'].default_value=.66
 lp=worldnode('LightPath');sw=worldnode('MixShader')
 w.links.new(lp.outputs['Is Glossy Ray'],sw.inputs[0]);w.links.new(bgl.outputs[0],sw.inputs[1]);w.links.new(refl.outputs[0],sw.inputs[2])
 w.links.new(sw.outputs[0],w.nodes.get('World Output').inputs[0])
 metal=bpy.data.materials['Brushed steel'].node_tree
 spec=metal.nodes['Principled BSDF']
 spec.inputs['Roughness'].default_value=.208
 for n in metal.nodes:
  if n.type=='BUMP':
   n.inputs['Strength'].default_value=.28;n.inputs['Distance'].default_value=.000012
 # Small food-styling card, outside the lens, seen as a narrow
 # dark line between the two white reflections traveling around the nozzle.
 steel_shader=metal.nodes['Principled BSDF']
 steel_shader.inputs['Base Color'].default_value=color('b3b4b6')
 steel_shader.inputs['Metallic'].default_value=.971
 if not isleft:
  for obj0 in tip.children:
   if obj0.type=='CURVE' and .00020<obj0.data.bevel_depth<.00050:obj0.hide_render=True
 # Slightly denser icing at the feet of the folds, tiny bubbles and glints.
 ganache=butter.node_tree.nodes['Principled BSDF']
 ganache.inputs['Roughness'].default_value=.376
 ganache.inputs['Subsurface Weight'].default_value=.126
 ganache.inputs['Subsurface Scale'].default_value=.00093
 ganache.inputs['Specular IOR Level'].default_value=.41
 for n in butter.node_tree.nodes:
  if n.type=='BUMP':
   n.inputs['Distance'].default_value*=1.28
   n.inputs['Strength'].default_value*=1.13
 # Linen fibres, faint change in translucency at the edge of the bag.
 if isleft:
  for n in linen.node_tree.nodes:
   if n.type=='BUMP':
    n.inputs['Distance'].default_value*=1.38
  linen.node_tree.nodes['Principled BSDF'].inputs['Sheen Weight'].default_value=.12

def deposit(k,t):
 points=arc.geo(k,t)
 if points is None:return
 geom=mesh('Shell %02d'%k,(points*.001).reshape(-1,3).tolist(),faces(len(points),arc.SIDES),butter,(0,0,0),bloom,True)
 targets.append(geom)
def clean():
 for o in targets:
  m=o.data;bpy.data.objects.remove(o,do_unlink=True);bpy.data.meshes.remove(m)
 targets.clear()
def calc(k,t,lift=0):
 m=arc.spin(k,t,lift);m[:3,3]+=[cx,cy,top]
 return m
def ortho(span):
 cam.data.type='ORTHO';cam.data.ortho_scale=span*max(1,s.render.resolution_y/s.render.resolution_x)
 cam.location=(cx,cy,.59);cam.rotation_euler=(0,0,0);cam.data.dof.use_dof=False
def move(i):
 if mode in ['macL','macR','hand']:
  k=min(3,max(0,int(i//60)));local=i-60*k
  t=local/47
  for j in range(k):deposit(j,2.)
  deposit(k,t)
  tm=np.array(route['frames'][i-route['start']]['tool']);tm[:3,3]+=np.array(study['center'])-np.array(route['center'])
  tip.matrix_world=Matrix(tm)
  # Matched 65mm angles. Shift by a small amount along the tangent only.
  a=arc.angle(k,11.)
  angle=-90.-math.degrees(a)
  elev=[26.,29.,21.,30.][k]
  span=[.077,.069,.091,.106][k]
  x,y=arc.oncake(k,9+3*soft(t),0)*.001
  orbit(angle+[3,-3,-5,4][k],elev,span,.015,x,y,25,65)
 elif mode in ['top','cream','finish','studio']:
  ortho(float(os.getenv('SPAN','.379')))
  count=4 if mode=='finish' else i
  for j in range(count):deposit(j,2.)
  if mode=='finish':
   # At the final bead the arm approaches from above the upper edge.
   t=(i-7)/68.;deposit(4,t)
   if i<=95:
    tm=np.array(route['frames'][i+240-route['start']]['tool']);tm[:3,3]+=np.array(study['center'])-np.array(route['center'])
    tip.matrix_world=Matrix(tm)
   else:hide(tip)
   # Frame at the final camera scale, retaining the full detail in the fifth shell.
   px=16.08-10.676*arc.ease(i,74,141)
   ortho(2.048/px)
   cam.location.y=cy+.0459*(1.-arc.ease(i,74,141))
 elif mode=='fore':
  ref=study['frames'][i]
  orig=Matrix(ref['tool'])
  angle=float(os.getenv('TILT','-31'))
  t=Matrix.Rotation(math.radians(angle),4,'Y')
  t.translation=Vector((cx,cy,top))
  tr=t@orig.inverted();tip.matrix_world=t
  for name,v in ref['frames'].items():arm[name].matrix_world=tr@Matrix(v)
  p0=t@Vector((.081*sin(math.radians(PITCH)),0,.097+.081*cos(math.radians(PITCH))))
  p1=p0+Vector((-.051,.010,.071));p2=p0+Vector((-.207,.021,.017));p3=p0+Vector((-.59,.044,.074))
  for j,cp in enumerate(hose.data.splines[0].points):
   a=j/48;v=1-a
   cp.co=(*(p0*v**3+p1*(3*v*v*a)+p2*(3*v*a*a)+p3*a**3),1)
  orbit(-89.,8.,.528,.130,-.158,0.,36,76)
 elif mode in ['piece','cake','hero','bag']:
  for j in range(i):deposit(j,2.)
  if mode=='bag':tip.matrix_world=Matrix(calc(min(i,4),.2))
  above=float(os.getenv('ABOVE','25'));span=float(os.getenv('SPAN','.21'))
  orbit(-90.,above,span,-.002,0.,0.,110,130)
 elif mode in ['product','cast','wristmatch','flowmatch']:
  # The product insert uses each link transform of the same solved camera motion.
  fr=route['frames'][i-route['start']]
  for name,v in fr["frames"].items():arm[name].matrix_world=Matrix(v)
  tip.matrix_world=Matrix(fr['tool']);update_hose(fr['tool'])
  if mode in ['product','wristmatch','flowmatch']:
   for j in range(5):
    t=(i-(60*j if j<4 else 247))/(47. if j<4 else 68.)
    if t>0:deposit(j,t)
  orbit(*map(float,os.environ.get('ANGLE','-79,16,.815,.147,-.236,.021,47,64').split(',')))
 elif fullrig:
  a=study['frames'][i]
  for name,v in a['frames'].items():arm[name].matrix_world=Matrix(v)
  tip.matrix_world=Matrix(a['tool']);update_hose(a['tool'])
  if mode=='widefull':
   for k in range(5):deposit(k,2.)
  orbit(*map(float,os.environ.get('ANGLE','-72,18,.827,.154,-.189,.045,45,60').split(',')))
 if os.getenv('FOV'):orbit(*map(float,os.environ['FOV'].split(',')))
 s.view_layers[0].update()
def projection():
 def pt(v):
  q=world_to_camera_view(s,cam,Vector(v))
  return [round(q.x*s.render.resolution_x,3),round((1-q.y)*s.render.resolution_y,3)]
 out={x:pt(tip.matrix_world@Vector((0,0,z)))for x,z in zip(['noz','lip','palm','elbow'],[0,.033,.076,.128])}
 for x,v in [('base',(0,0,0)),('cake',(cx,cy,top)),('plate',(cx,cy,0)),('pump',pump.location)]:out[x]=pt(v)
 for x,d,z in [('ring',.075,top),('rim',.10,.012)]:
  out[x]=[pt((cx+d*cos(j*pi/24),cy+d*sin(j*pi/24),z))for j in range(48)]
 return out
route=json.load(open(Path(os.environ['W'])/'arm'/'arc.json'))
if mode in ['product','cast','wristmatch','flowmatch']:
 cx,cy,top=route['center'];cake.location=(cx,cy,0)
s.frame_set(1);bpy.context.view_layer.update()
folder=Path(os.environ['W'])/'render'/os.environ['CAST'];folder.mkdir(exist_ok=True,parents=True)
targets=[]
def draw(i):
 fname=folder/('%04d.png'%i)
 if os.getenv('SKIP')=='1' and fname.exists():return
 clean();move(i)
 fname.with_suffix('.json').write_text(json.dumps(projection()))
 s.render.filepath=str(fname)
 bpy.ops.render.render(write_still=True)
 print('DONE',fname,flush=True)
for item in os.environ['FRAMES'].split():
 for i in (range(*map(int,item.split(':'))) if ':' in item else [int(item)]):draw(i)
