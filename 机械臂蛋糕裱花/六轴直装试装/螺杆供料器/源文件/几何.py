"""D17 continuous-feed test rig. All dimensions mm. Screw axis +X, machine up +Z."""
from pathlib import Path
from math import pi, sin, cos, sqrt, radians, atan2, degrees
import numpy as np
import json, math
import trimesh as tr
import manifold3d as mf
from shapely.geometry import Polygon
from scipy.spatial.transform import Rotation
D=Path(__file__).resolve().parents[1]; O=D/'零件'; A=D/'原厂参考'; V=D/'验证'
M=mf.Manifold; CS=mf.CrossSection
def mat(rot=(0,0,0),xyz=(0,0,0)):
 t=np.eye(4); t[:3,:3]=Rotation.from_euler('xyz',rot,degrees=True).as_matrix().round(12);t[:3,3]=xyz
 return t
def shift(g,t):return g.transform(np.asarray(t)[:3])
def inv(m):
 q=M(mf.Mesh(np.array(m.vertices,dtype=np.float32),np.array(m.faces,dtype=np.uint32)))
 assert q.status()==mf.Error.NoError,q.status()
 return q
def mesh(g):
 q=g.to_mesh()
 return tr.Trimesh(q.vert_properties[:,:3],q.tri_verts,process=True)
def box(a,b,c,d,e,f):
 assert a<b and c<d and e<f
 return M.cube((b-a,d-c,f-e)).translate((a,c,e))
def disk(r,a,b,x=0,y=0,n=120):
 return M.cylinder(b-a,r,r,n).translate((x,y,a))
def cone(r0,r1,a,b,n=120):
 return M.cylinder(b-a,r0,r1,n).translate((0,0,a))
def rounded(a,b,c,d,e,f,r=1.6):
 return M.batch_hull([disk(r,e,f,x,y,20) for x in (a+r,b-r) for y in (c+r,d-r)])
def ex(p,a,b):
 p=np.array(p,dtype=float)
 if Polygon(p).exterior.is_ccw is False:p=p[::-1]
 return M.extrude(CS(p.copy()),b-a).translate((0,0,a))
def turn(q):return q.rotate((0,90,0))
def xc(r,a,b):return turn(disk(r,a,b))
def lat(points,n=120):return M.revolve(CS(np.array(points,dtype=float)),n)
def hexagon(af,a,b):return disk(af/sqrt(3),a,b,n=6)
def original(k):
 g=tr.load_mesh(A/(k+'.stl'));g.apply_transform(mat((0,90,0),(-80.5,0,0)))
 return g
def gearvoid(offset=.24,a=-11,b=.75):
 m=tr.load_mesh(A/'M4.stl')
 raw=max(m.section(plane_normal=[0,0,1],plane_origin=[0,0,75.5]).discrete,key=len)
 wall=Polygon(raw[:,:2]).buffer(offset,quad_segs=4).simplify(.006)
 return ex(list(wall.exterior.coords)[:-1],a,b)
def socket(loose=False):
 # Through spline to hex. Preserve original pinion and carrier. Bellmouth on both ends.
 d=.35 if loose else .24
 q=lat([(0,-9.3),(12.4,-9.3),(13,-8.7),(13,14.1),(12.4,14.7),(0,14.7)])
 q-=gearvoid(d)
 q-=cone(9.65,6.4,-9.5,-6.25)
 q-=hexagon(14.78 if loose else 14.56,.75,16)
 q-=cone(7,9.0,13.0,15.0)
 # A groove marks the gear end. Two grooves = loose version.
 for z in ([-5.7,-3.0] if loose else [-5.7]):
  q-=lat([(13.5,z-1.1),(13.5,z+1.1),(12.35,z+.2),(12.35,z-.2)])
 return turn(q)
def sample_ring():
 return turn(lat([(12.94,0),(15,0),(15.5,.5),(15.5,12),(12.92,12),(12.4,11.48),(12.4,.54)]))
def hex_stub(start=2.7,end=16.5):
 return hexagon(14,start,end)^cone(7.35,7.35+end-start,start,end)
# A continuous right-handed helix. Print from the drive end. Lower flank <= ~43 deg from vertical.
def helix(a,b,trial=False):
 ns=120; pitch=16.; steps=round((b-a)*6)
 z=np.linspace(a,b,steps+1)[:,None];ang=np.linspace(0,2*pi,ns,endpoint=False)[None,:]
 core=6+3*np.clip((z-a-42)/74,0,1)
 w=(z-a-pitch*ang/(2*pi))%pitch
 h=12.-core
 # The lower flank grows 0.84 mm radially per mm of build. Pressure side is abrupt.
 dr=np.clip(np.minimum(.84*w,4*(h/.84+1.70-w)),0,h)
 r=core+np.minimum(dr,np.maximum(0.,np.minimum(.83*(z-a),2.4*(b-z))))
 v=np.stack([r*np.cos(ang),r*np.sin(ang),np.broadcast_to(z,r.shape)],axis=2).reshape(-1,3)
 ids=np.arange(steps*ns).reshape(-1,ns);k=ids.ravel();j=np.roll(ids,-1,axis=1).ravel()
 u=np.arange(ns);l=np.roll(u,-1);end=steps*ns
 f=np.concatenate([np.c_[k,j,k+ns],np.c_[j,j+ns,k+ns],np.c_[np.full(ns,len(v)),l,u],np.c_[np.full(ns,len(v)+1),u+end,l+end]])
 v=np.concatenate((v,[[0,0,a],[0,0,b]]))
 q=M(mf.Mesh(v.astype(np.float32),f.astype(np.uint32)))
 assert q.status()==mf.Error.NoError and q.volume()>0,q.status()
 return q
def sample_screw():
 return turn(hex_stub(0,10)+helix(9.5,36,True))
meta={}
def out(k,title,g,kind='通用',rot=(0,-90,0),color='teal',copies=1,positions=None):
 t=mat(rot);m=mesh(g);m.apply_transform(t)
 move=np.r_[-m.bounds.mean(axis=0)[:2],-m.bounds[0,2]];m.apply_translation(move);t[:3,3]=move
 path=O/kind/(k+'-'+title+'.stl');path.parent.mkdir(exist_ok=True,parents=True)
 m.export(path);m=tr.load_mesh(path)
 print(k,title,m.extents.round(2),round(m.volume*.001,2),'cm3',m.is_volume,m.body_count,flush=True)
 assert m.is_volume and m.is_watertight and m.body_count==1 and abs(m.bounds[0,2])<.0001,k
 if positions is None:positions=[np.eye(4)]
 assert len(positions)==copies
 meta[k]=dict(file=str(path.relative_to(D)),title=title,kind=kind,box=m.extents.round(4).tolist(),mass_volume_mm3=round(m.volume,3),stl_to_mm=np.linalg.inv(t).round(9).tolist(),color=color,n=copies,poses=[u.tolist() for u in positions])
def save():
 (V/'零件表.json').write_text(json.dumps(meta,ensure_ascii=False,indent=1))
def first():
 out('C','原齿轮直套-单环',socket(),'电动',color='amber')
 out('C2','宽松直套-双环-仅C紧时换用',socket(True),'可选',color='amber')
 out('T1','试转环-内径24.8',sample_ring(),'试配')
 out('T2','试配短螺杆与14六角柄',sample_screw(),'试配',color='gold')
if __name__=='__main__':
 first();save()
