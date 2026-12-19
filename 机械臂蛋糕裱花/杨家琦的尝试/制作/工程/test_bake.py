"""Open the saved result without scripts and compare its transforms to the solved poses."""
from pathlib import Path
import json,os,numpy as np,bpy
s=bpy.context.scene
W=Path(os.environ['W'])
route=json.load(open(W/'arm'/'arc.json'))
assert s.frame_end==375 and s.frame_start==1 and s.render.fps==24
assert all(bool(i.packed_file)for i in bpy.data.images if i.type=='IMAGE' and i.source=='FILE' and i.filepath)
tool=bpy.data.objects['六齿花嘴 · 末端']
shapes=[bpy.data.objects[f'贝壳 {i:02d}']for i in range(1,6)]
print('SHAPES',len(shapes))
s.render.engine='CYCLES'
p=bpy.context.preferences.addons['cycles'].preferences
try:p.compute_device_type='OPTIX'
except TypeError:pass
p.refresh_devices()
for d in p.devices:d.use=d.type=='OPTIX'
if any(d.use for d in p.devices):s.cycles.device='GPU'
s.cycles.samples=19
s.render.use_persistent_data=True
s.render.resolution_percentage=100
pos=0;rot=0
for i in range(1,376):
 s.frame_set(i);record=route['frames'][i-1]
 err=np.abs(np.array(tool.matrix_world)-record['tool'])
 pos=max(pos,err[:3,3].max());rot=max(rot,err[:3,:3].max())
 for name,m in record['frames'].items():
  ob=bpy.data.objects['B601 / '+name]
  assert np.abs(np.array(ob.matrix_world)-m).max()<2e-5
 if i in (1,25,100,175,252,322,374):
  print("COMPARISON",i,'sums',[round(sum(k.value for k in sh.data.shape_keys.key_blocks[1:]),2)for sh in shapes])
  s.render.filepath=str(W/f'test/blend{i:03d}.png')
  if not os.environ.get('SKIPRENDER'):bpy.ops.render.render(write_still=True)
print('VERIFIED',pos,rot)
assert pos<1.e-6 and rot<1.e-5
