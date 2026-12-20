"""Sampled FCL geometry checks on the offline visual mock-up, in metres."""
from 轨迹 import MODEL_SHA, ASSET, DOC, DEFAULT_DIR, transform, run
import fcl, json, numpy as np, argparse
from 手法 import MOUND, SPANS, CENTER, LIP, zrot, gesture, pose, FPS, END, LAST
from 花瓣 import Petal, nozzle_sections, faces, SETTLE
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

def check():
    study=json.loads((DEFAULT_DIR/'study.json').read_text())
    if study.get('model_sha256') != MODEL_SHA:
        raise ValueError('轨迹与 SDK 模型不匹配，请重算本组动作')
    cx,cy,cz=study['center']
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
        'turntable':put(fcl.Cylinder(.099,.025),(cx,cy,.0125)),
        'cake':put(fcl.Cylinder(.064,cz-.025),(cx,cy,(cz+.025)/2)),
        'supply':put(fcl.Box(.196,.26,.325),(.207,.305,.1625)),
        'berries':put(fcl.Cylinder(.065,.086),(.271,-.242,.043)),
        'blueberries':put(fcl.Cylinder(.059,.078),(.112,-.205,.039)),
        'napkin':put(fcl.Box(.269,.185,.017),(.533,-.224,.0085)),
    }
    cone = np.array([[(r*np.cos(a),r*np.sin(a),z) for a in np.arange(80)*np.pi/40] for r,z in MOUND])
    static['prepared_cone']=(surface(cone),transform(CENTER))
    place(*static['prepared_cone'])
    # Rotationally symmetric envelope of all pre-set pearls. No need to
    # track the angular phase inside this continuous band.
    ring=np.array([[(r*np.cos(a),r*np.sin(a),z) for a in np.arange(144)*np.pi/72]
                   for r,z in [(.039,0),(.057,0),(.057,.0037),(.039,.0037),(.039,0)]])
    static['pearls']=(surface(ring,False),transform(CENTER))
    place(*static['pearls'])
    steel=nozzle_sections()
    tool={
       'die':(surface(steel),np.eye(4)),
       'elbow':put(fcl.Box(.051,.027,.072),(-.046,0,.044)),
       'holder':put(fcl.Cylinder(.013,.034),(-.033,0,.084)),
       'sleeve':put(fcl.Box(.046,.032,.058),(-.033,0,.128)),
       'stop':put(fcl.Box(.046,.040,.006),(-.033,0,.16)),
       'coupling':put(fcl.Cylinder(.012,.025),(-.033,0,.1755)),
    }
    def hit(a,b):return fcl.collide(a,b,fcl.CollisionRequest(),fcl.CollisionResult())>0
    failures=[];gap=[]
    petals=[Petal(e) for e in SPANS]
    finished=[surface(p.formed) for p in petals]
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
        rot=zrot(-record['state'][5])
        for e,m in zip(SPANS,finished):
            if i < e['b']: break
            if i < e['b']+SETTLE:m=surface(petals[e['id']].geometry(i))
            place(m,transform(CENTER,rot))
            for name,ob in arm.items():
                if hit(ob,m):contact.append((i,name,e['id']))
            for name,(ob,_) in tool.items():
                if hit(ob,m):contact.append((i,name,e['id']))
        gap.append(np.min(steel@tip[2,:3]+tip[2,3]-cz)*1000)
    print('frames',len(study['frames']),'minimum steel z above cake (mm)',round(min(gap),3),'rigid hits',len(failures),'finished petals',len(contact))
    for series in [failures,contact]:
        if series:
            for k in sorted(set((x[1],x[2]) for x in series)):
                times=[x[0] for x in series if x[1:]==k]
                print(k,len(times),min(times),max(times),times[:10])
    if failures or contact:raise ValueError('模型采样中存在几何相交，请检查姿态和工位。')
    return dict(steel_min_mm=float(min(gap)),rigid_hits=len(failures),finished_hits=len(contact))

if __name__=='__main__':
    run()
    check()
