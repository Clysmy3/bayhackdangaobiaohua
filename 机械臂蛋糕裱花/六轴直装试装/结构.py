"""Offline geometry only. Lengths in mm for solids, metres for robot poses."""
from pathlib import Path
import sys,json
import numpy as np
from scipy.spatial.transform import Rotation
from manifold3d import Manifold as M
import trimesh
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'标准版'))
from 运动学 import links,fk,fit,limits,transform
from 手法 import R_MOUNT,TO_GRIP,gesture,pose,soft
from 成形 import die,faces

# Copy the nominal tool frame, not the gripper assembly.
T=next(r[2] for r in links if r[1]=='gripper_end') @ transform(-R_MOUNT.T@TO_GRIP,R_MOUNT.T)
def in_tool(g):
    return g.transform(np.column_stack((T[:3,:3],1000*T[:3,3])))
def cy(r,z,h):
    return M.cylinder(h,r,r,96).translate((0,0,z))
def cross(x,z,r):
    return cy(r,-40,80).rotate((90,0,0)).translate((x,0,z))
def web(path,half=7):
    pieces=[cy(r,-half,2*half).rotate((90,0,0)).translate((x,0,z)) for x,z,r in path]
    return M.batch_hull(pieces)

def bridge():
    # Nominal four centres observed in the mesh only. NOT a drilling template.
    g=cy(28,9,8)
    for i in (-1,1):
        for j in (-1,1):
            g-=cy(1.8,8,11).translate((13.435*i,13.435*j,0))
    g+=web([(-14,24,8),(14,24,8),(-11,101,15),(-42,155,17)])
    g-=web([(-6,42,5),(4,38,5),(-10,96,6),(-27,115,5)],10)
    g+=in_tool(cy(19,54,26)+M.cube((16,18,23),True).translate((19,0,67)))
    g-=in_tool(cy(12.25,22,99)+cy(14,80,41)+M.cube((32,2,40),True).translate((16,0,67))+cross(21.7,67,1.8))
    return g

def write(g,file):
    m=g.to_mesh()
    v=trimesh.Trimesh(vertices=m.vert_properties[:,:3],faces=m.tri_verts)
    assert v.is_volume and v.body_count==1
    print(file,'volume cm3',round(v.volume/1000,2),'bounds',v.bounds)
    v.export(HERE/file)

def trajectory():
    # Three shells, with a pick-up and a departure normal to the cake.
    frames=[];q=np.array([.04,2.28,2.48,-1.18,-.03,.23])
    for f in range(351,601):
        i=np.clip(f,386,564)
        e,state,phase=gesture(i)
        state[2]+=35*soft(max(386-f,f-564)/35)
        tool=transform(*pose(state))
        q=fit(tool @ np.linalg.inv(T) @ next(r[2] for r in links if r[1]=='gripper_end'),q)
        actual=fk(q,True)['link6'] @ T
        assert np.max(abs(actual-tool))<1e-6,(f,q,actual-tool)
        frames.append(dict(frame=f,q=q.tolist(),p=state[6],tool=actual.tolist()))
    # Illustrative screw lead 8 mm/rev. Feed forward then pull back after each stroke.
    for k,a in enumerate((386,453,520)):
        span=frames[a-351:a+45-351]
        full=sum(x['p'] for x in span)
        for r in frames:
            f=r['frame']
            if f<a:continue
            v=k*1.45+1.95*sum(x['p'] for x in span if x['frame']<=f)/full-.5*soft((f-a-44)/12)
            r['travel']=round(v,7)
    for r in frames:r.setdefault('travel',0.)
    Q=np.array([r['q'] for r in frames])
    gap=np.rad2deg(np.minimum(Q-limits[0],limits[1]-Q)).min()
    print('min joint margin (deg)',gap,'max step',np.abs(np.diff(np.rad2deg(Q),axis=0)).max())
    assert gap>0 and np.max(np.abs(np.diff(Q,axis=0)))<.08
    return frames

if __name__=='__main__':
    write(bridge(),'J6支架-概念件-mm.stl')
    shell=die()*1000
    inner=shell.copy();inner[:,:,:2]*=.93
    model=trimesh.Trimesh(vertices=np.concatenate([shell,inner[::-1],shell[:1]]).reshape(-1,3),
                          faces=faces(2*len(shell)+1,caps=False))
    model.fix_normals()
    assert model.is_volume
    model.export(HERE/'六齿嘴-mm.stl')
    (HERE/'动作.json').write_text(json.dumps(trajectory(),separators=(',',':')))
