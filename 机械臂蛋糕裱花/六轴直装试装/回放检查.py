"""Reopen saved .blend in Blender. Validate actual animated world transforms."""
import bpy, json
from pathlib import Path
import numpy as np
from mathutils import Vector
from mathutils.geometry import interpolate_bezier
from mathutils.bvhtree import BVHTree
s=bpy.context.scene
frames=json.loads((Path(__file__).parent/'动作.json').read_text())
assert not any('gripper' in o.name.lower() for o in s.objects)
def find(prefix):
    return next(o for o in s.objects if o.name.startswith(prefix))
arm=s.objects['link6'];tip=find('TCP');motor=find('M7 | motor');car=find('M7 | 防转');screw=find('M7 | 联轴')
assert not motor.parent.parent and tip.parent==arm and motor.parent==car.parent
br=find('J6 | 开窗')
tree=BVHTree.FromPolygons([v.co for v in br.data.vertices],[p.vertices[:] for p in br.data.polygons])
err=[];clear=[];travel=[];hose=[]
for i,r in enumerate(frames,1):
    s.frame_set(i)
    err.append(np.linalg.norm(np.array(tip.matrix_world)[:3,3]-np.array(r['tool'])[:3,3]))
    assert abs(car.location.z*1000+r['travel'])<1e-4
    assert abs(screw.rotation_euler.z-2*np.pi*r['travel']/8)<1e-5
    travel.append(-car.location.z*1000)
    m=br.matrix_world.inverted()
    pts=find('软管').data.splines[0].bezier_points
    assert (pts[3].co-(tip.matrix_world @ Vector((0,0,.106)))).length<1e-5
    curve=[]
    for a,b in zip(pts,pts[1:]):
        curve.extend(interpolate_bezier(a.co,a.handle_right,b.handle_left,b.co,90))
    clear.append(min(tree.find_nearest(m@x)[3] for x in curve)-.0055)
    hose.append(sum((a-b).length for a,b in zip(curve,curve[1:])))
print('frames',len(frames),'max tip error mm',max(err)*1000,'hose to bracket mm',min(clear)*1000,
      'guide length mm',min(hose)*1000,max(hose)*1000)
for j in (80,147,214):
    assert abs(travel[j-1]-travel[j+11]-.5)<1e-4
assert max(err)<.00001 and min(clear)>0
