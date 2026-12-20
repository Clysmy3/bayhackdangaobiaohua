"""Sampled FCL geometry checks on the offline visual mock-up, in metres."""
from 运动学 import MODEL_SHA, ASSET, DOC, DEFAULT_DIR, transform, solve
import fcl, json, numpy as np
from 手法 import EVENTS, R_MOUNT
from 成形 import Icing, die, faces, RELAX
from itertools import combinations

def mesh(name):
    v=np.fromfile(ASSET/'meshes'/(name+'.STL'),offset=84,dtype=[('n','<3f4'),('p','<9f4'),('a','<i2')])
    return v['p'].reshape((-1,3)).astype(np.float64)
def model(parts):
    v=np.concatenate([mesh(p) for p in parts])
    return shape(v,np.arange(len(v),dtype=np.int32).reshape(-1,3))

def shape(v,idx):
    g=fcl.BVHModel()
    g.beginModel(len(idx),len(v))
    g.addSubModel(np.array(v,dtype=np.float64),np.array(idx,dtype=np.int32))
    g.endModel()
    return fcl.CollisionObject(g)
def place(o,m):
    o.setTransform(fcl.Transform(np.ascontiguousarray(m[:3,:3]),np.ascontiguousarray(m[:3,3])))
def put(geom,offset):
    o=fcl.CollisionObject(geom)
    m=transform(offset);place(o,m)
    return o,m
def surface(verts,caps=True):
    inds=[]
    for face in faces(len(verts),verts.shape[1],caps):
        for i in range(1,len(face)-1):
            inds.append((face[0],face[i],face[i+1]))
    return shape(verts.reshape(-1,3),inds)

def check(study=None, events=EVENTS):
    if study is None:
        study=json.loads((DEFAULT_DIR/'study.json').read_text())
        if study.get('model_sha256') != MODEL_SHA:
            raise ValueError('轨迹与 SDK 模型不匹配，请重算本组动作')
    cx,cy,cz=study['center']
    center=np.array(study['center'])
    arm={};skip=set()
    for parent in DOC.find('worldbody').iter():
        for b in parent.findall('body'):
            name=b.get('name')
            visual=[g.get('mesh') for g in b.findall('geom') if g.get('group')=='1']
            if not visual: continue
            arm[name]=model(visual)
            skip.add(frozenset((parent.get('name'),name)))
    static={
        'table':put(fcl.Box(2,2,.04),(.32,0,-.02)),
        'plate':put(fcl.Cylinder(.100,.017),(cx,cy,.0085)),
        'cake':put(fcl.Cylinder(.075,cz-.017),(cx,cy,(cz+.017)/2)),
        'supply':put(fcl.Box(.196,.26,.325),(.207,.305,.1625)),
        'berries':put(fcl.Cylinder(.065,.086),(.271,-.242,.043)),
        'blueberries':put(fcl.Cylinder(.059,.078),(.112,-.205,.039)),
        'napkin':put(fcl.Box(.269,.185,.017),(.533,-.224,.0085)),
    }
    steel=die()
    tool={
       'die':(surface(steel),np.eye(4)),
       'sleeve':put(fcl.Cylinder(.0135,.066),(0,0,.064)),
       'body':put(fcl.Box(.046,.032,.058),(0,0,.025)),
       'stop':put(fcl.Box(.046,.040,.006),(0,0,.057)),
       'coupling':put(fcl.Cylinder(.012,.022),(0,0,.070)),
    }
    for name in ['body','stop','coupling']:
        ob,offset=tool[name]
        tool[name]=(ob,transform([0,0,.097],R_MOUNT)@offset)
    def hit(a,b):return fcl.collide(a,b,fcl.CollisionRequest(),fcl.CollisionResult())>0
    failures=[];gap=[]
    pieces=[Icing(e) for e in events]
    finished=[surface(p.settled) for p in pieces]
    # Bridges belong only between consecutive shells. Verify this in the
    # final meshes, not by comparing their bounding boxes.
    pairs=set()
    for j,k in combinations(range(len(events)),2):
        if hit(finished[j],finished[k]): pairs.add((j,k))
    expected={(j,j+1) for j,e in enumerate(events[:-1])
              if e['row']==1 and events[j+1]['row']==1}
    if pairs!=expected: raise ValueError(f'Unexpected motif overlaps {pairs^expected}')
    contact=[]
    for i,record in enumerate(study['frames']):
        for name,ob in arm.items():place(ob,np.asarray(record['frames'][name]))
        tip=np.asarray(record['tool'])
        for ob,offset in tool.values():place(ob,tip@offset)
        for a,b in combinations(arm,2):
            if frozenset((a,b)) not in skip and hit(arm[a],arm[b]): failures.append((i,a,b))
        for a,o in arm.items():
            for b,(q,_) in static.items():
                if a=='base_link' and b=='table':continue
                if hit(o,q): failures.append((i,a,b))
            for b,(q,_) in tool.items():
                if hit(o,q):failures.append((i,a,b))
        for a,(o,_) in tool.items():
            for b,(q,_) in static.items():
                if hit(o,q):failures.append((i,a,b))

        source_frame=record.get('source_frame',i)
        for e,m,piece in zip(events,finished,pieces):
            if source_frame < e['b']: break
            if source_frame < e['b']+RELAX:m=surface(piece.geometry(source_frame))
            place(m,transform(center))
            for name,ob in arm.items():
                if hit(ob,m):contact.append((i,name,e['id']))
            for name,(ob,_) in tool.items():
                if hit(ob,m):contact.append((i,name,e['id']))
        gap.append(np.min(steel@tip[2,:3]+tip[2,3]-cz)*1000)
    print('frames',len(study['frames']),'minimum steel z above cake (mm)',round(min(gap),3),'rigid hits',len(failures),'finished motif hits',len(contact),'shell overlaps',len(pairs))
    for series in [failures,contact]:
        if series:
            for k in sorted(set((x[1],x[2]) for x in series)):
                times=[x[0] for x in series if x[1:]==k]
                print(k,len(times),min(times),max(times),times[:10])
    if failures or contact:raise ValueError('模型采样中存在几何相交，请检查姿态和工位。')
    return dict(samples=len(study['frames']),shell_overlaps=len(pairs),steel_min_mm=float(min(gap)),rigid_hits=len(failures),finished_hits=len(contact))

def check_dynamic(trace):
    """Sample the integrated states nearest 72 Hz and check original meshes."""
    from 运动学 import fk
    n=trace.plan.summary['ik_targets']
    sample=np.rint(np.linspace(0,len(trace.t)-1,n)).astype(int)
    frames=[]
    for k in sample:
        frames.append(dict(frames=fk(trace.q[k,:6],True,trace.q[k,6:]),source_frame=trace.frame[k],
                           tool=transform(trace.xyz[k],trace.rot[k])))
    return check(dict(frames=frames,center=trace.plan.recipe.center),trace.plan.recipe.items)


if __name__=='__main__':
    solve()
    check()
