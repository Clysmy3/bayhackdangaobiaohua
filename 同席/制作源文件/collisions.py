from checkgeom import *
import fcl, itertools
def build(v):
    m=fcl.BVHModel()
    m.beginModel(len(v)//3,len(v))
    m.addSubModel(v,np.arange(len(v),dtype=np.int32).reshape(-1,3))
    m.endModel()
    return fcl.CollisionObject(m)
def setpose(o,m):
    o.setTransform(fcl.Transform(np.ascontiguousarray(m[:3,:3]),np.ascontiguousarray(m[:3,3])))
def mkinst(g,p):
    a=np.eye(4)
    a[:3,3]=p
    return fcl.CollisionObject(g),a
def check(a,b):
    req=fcl.CollisionRequest(enable_contact=False)
    return fcl.collide(a,b,req,fcl.CollisionResult())>0
gnames=[g for g,ms in groups.items() if len(ms)>0]
objs={g:build(np.concatenate([meshes[m] for m in groups[g]],0)) for g in gnames}
shapes={
    'basket':mkinst(fcl.Cylinder(.059,.072),(0,0,.036)),
    'supports1':mkinst(fcl.Box(.008,.008,.04),(0,-.059,.091)),
    'supports2':mkinst(fcl.Box(.008,.008,.04),(0,.059,.091)),
    'cross':mkinst(fcl.Box(.008,.118,.008),(0,0,.110)),
    'knob':mkinst(fcl.Box(.058,.034,.057),(0,0,.148)),
}
pot,p0=mkinst(fcl.Cylinder(.138,.124),(.46,0,.062))
setpose(pot,p0)
table,t0=mkinst(fcl.Box(2.,2.,.02),(0,0,-.01))
setpose(table,t0)
pairs=[(g,h) for i,g in enumerate(gnames) for j,h in enumerate(gnames) if j>i+1 and (g,h)!=('gripper_end','gripper_right')]+[('gripper_left','gripper_right')]
from collections import defaultdict
hits=defaultdict(list)
seen=set()
for t in range(1441):
    arm,b=get(t)
    key=(arm['gripper_left'].tobytes(),b.tobytes())
    if key in seen:continue
    seen.add(key)
    for g,obj in objs.items():setpose(obj,arm[g])
    for k,(sh,mat) in shapes.items():setpose(sh,b@mat)
    for g,h in pairs:
        if check(objs[g],objs[h]):hits[(g,h)].append(t)
    for g,obj in objs.items():
        if check(obj,pot):hits[(g,'pot')].append(t)
        if g!='base_link' and check(obj,table):hits[(g,'table')].append(t)
        for k,(sh,mat) in shapes.items():
            if check(obj,sh):hits[(g,k)].append(t)
    if t==0:print('start',list(hits),flush=True)
print(len(seen), 'unique')
for pair,ts in hits.items():print(pair,len(ts),min(ts)/24,max(ts)/24)
