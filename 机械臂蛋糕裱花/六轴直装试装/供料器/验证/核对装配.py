"""Run with Blender --factory-startup in background. Compare each assembled mesh against
its STL, including the change of basis implicit in the Blender object origins."""
import bpy,json,math,os,numpy as np
from pathlib import Path
from mathutils import Matrix,Vector
D=Path(__file__).resolve().parents[1];M=D/'模型参考'
cfg=json.loads((M/'零件表.json').read_text())
def inspect(s):
 keys=[o['编号'] for o in s.objects if '编号'in o]
 assert len(set(keys))==len(keys)
 assert s.unit_settings.system=='METRIC' and s.unit_settings.length_unit=='MILLIMETERS'
 assert s.camera is not None
 assert all(not o.animation_data for o in s.objects)
 return sorted(keys)
def abs_points(o):
 v=np.empty(len(o.data.vertices)*3,dtype='f')
 o.data.vertices.foreach_get('co',v);v=v.reshape(-1,3)
 t=np.array(o.matrix_world)
 return (v@t[:3,:3].T+t[:3,3])*1000
def floating(o):
 return o['编号'] if '编号' in o else '?'
def stlpts(file):
 a=np.fromfile(file,offset=84,dtype='3f4,(3,3)f4,u2')['f1'].reshape(-1,3)
 return np.unique(a,axis=0)
def compare(s):
 bpy.context.window.scene=s
 bpy.context.view_layer.update()
 par=next((o for o in s.objects if o.name.startswith('M7 · 供料器整体')),None)
 tr=np.array(par.matrix_world) if par else np.eye(4)
 tr[:3,3]*=1000
 diffs=[]
 for o in s.objects:
  k=floating(o)
  if k=='?':continue
  t=tr.copy()
  if k[0] in 'DK' and len(k)>1:
   t=t@np.array(cfg['locks'][int(k[1])-1]);k=k[0]
  vv=stlpts(M/(k+'.stl'))
  ref=vv@t[:3,:3].T+t[:3,3]
  ac=abs_points(o)
  # Mesh import preserves the order of unique points. For the assembly compare each point.
  assert len(ac)==len(vv)
  d=float(abs(ac-ref).max())
  if d>.001:raise ValueError((s.name,k,d))
  diffs.append(d)
 return round(max(diffs),7)
out={}
for path in sorted(D.glob('0*.blend')):
 bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=True,use_scripts=False)
 s=bpy.context.scene;name=s.name;keys=inspect(s)
 print('READ',path.name,name,keys)
 entry={'default':name,'scenes':len(bpy.data.scenes),'ids':keys}
 if path.name[:2]=='06':
  assert len(bpy.data.scenes)==4 and not any(sc.animation_data for sc in bpy.data.scenes)
  assert sorted(o['零件'] for o in s.objects if '零件' in o)==['Q','R']
  entry['ids']=['Q','R']
  t=Matrix.Rotation(math.pi/2,4,'Z')@(Matrix.Translation((84.5,14.2,75.5))@Matrix.Rotation(math.pi/2,4,'Y')).inverted()
  u=np.array(t)
  diffs=[]
  for o in s.objects:
   if '零件' not in o:continue
   v=stlpts(M/(o['零件']+'.stl'))
   diffs.append(float(np.max(np.abs(abs_points(o)-(v@u[:3,:3].T+u[:3,3])))))
  assert max(diffs)<.001
  entry['max_delta_mm']=round(max(diffs),7)
  for sc in bpy.data.scenes:inspect(sc)
 elif path.name[:2]=='04':
  assert 'link6' in s.objects and 'gripper_end' not in s.objects
  assert all('丝杆' not in o.name for o in s.objects)
  assert abs(s['软管中心线长度_mm']-670)<.02
  assert len(keys)==25
  entry['max_delta_mm']=compare(s)
  o=next(o for o in s.objects if o.name.startswith('J6 | 1.90'))
  q=np.array(o.matrix_world);sq=stlpts(next((D.parent/'V3/打印').glob('J6-V3.1*.stl')))
  assert np.max(abs(abs_points(o)-(sq@q[:3,:3].T+q[:3,3]*1000)))<.001
 else:
  assert len(bpy.data.scenes)>=17
  for sc in bpy.data.scenes:
   inspect(sc)
   if sc.name[:2] in ('01','05','24'):entry[sc.name[:2]+'_delta_mm']=compare(sc)
  assert not bpy.data.libraries[:]
  assert {'M1','M2','M3','M4','M5'}.issubset(set(keys)) if path.name[:2] in ('01','02') else not any(i.startswith('M')for i in keys)
 out[path.name]=entry
(D/'验证/Blender回读.json').write_text(json.dumps(out,ensure_ascii=False,indent=1))
