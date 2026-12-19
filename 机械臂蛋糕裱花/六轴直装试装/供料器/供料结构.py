"""D17 • B601-RS M7, all additional mechanical parts FDM. mm. Positive X feeds.
Generate from this directory with python3.12 and manifold3d, trimesh, scipy.
No hardware APIs or G-code. Positive Z is up in the assembly, not necessarily the print bed.
"""
from pathlib import Path
import os,json,math
from math import pi,cos,sin,tan,radians,degrees,sqrt
import numpy as np,trimesh as tr
import manifold3d as mf
from scipy.spatial.transform import Rotation
M=mf.Manifold;CS=mf.CrossSection
D=Path(__file__).resolve().parent
F=D/'零件';A=D/'模型参考';V=D.parent/'V3'
for x in ['硬料','TPU','先试配','可选']:(F/x).mkdir(parents=True,exist_ok=True)
A.mkdir(exist_ok=True)
BEDSZ=(220,220)
cy=14.2;cz=75.5;R=18.8;stroke=30.
pitch=pi;pl=8.2;RH=4.65;RW=6.8;Z0=cz-RH;Z1=cz+RH
n=144
def box(a,b,c,d,e,f):
 assert b>a and d>c and f>e
 return M.cube((b-a,d-c,f-e)).translate((a,c,e))
def rounded(x0,x1,y0,y1,z0,z1,r=1.2):
 return M.batch_hull([M.cylinder(z1-z0,r,r,28).translate((x,y,z0)) for x in [x0+r,x1-r] for y in [y0+r,y1-r]])
def poly(verts,a,b):
 v=np.array(verts,dtype=float);x,y=v.T
 if (x@np.roll(y,-1)-y@np.roll(x,-1))<0:v=v[::-1]
 return M.extrude(CS(v),b-a).translate((0,0,a))
def lathe(points,N=n):
 return M.revolve(CS(np.array(points,dtype=float)),N)
def zc(r,z0,z1,x=0.,y=0.,N=100):
 return M.cylinder(z1-z0,r,r,N).translate((x,y,z0))
def along(g):
 return g.rotate((0,90,0)).translate((0,cy,cz))
def xd(r,a,b):
 return along(zc(r,a,b,N=n))
def body(a,b,r):
 return along(rounded(-r,r,-r,r,a,b,4))
def wedge(x0,x1,yy0,yy1,z,high,length,left=False):
 pts=[(x0,z),(x1,z),(x0 if left else x1,high)]
 return poly(pts,-yy1,-yy0).rotate((90,0,0))
def union(parts):
 return M.batch_boolean(parts,mf.OpType.Add)
def invmesh(m):
 g=M(mf.Mesh(np.asarray(m.vertices,np.float32),np.asarray(m.faces,np.uint32)))
 if g.is_empty():raise ValueError(g.status())
 return g
def trmesh(g):
 assert not g.is_empty(),g.status()
 a=g.to_mesh()
 return tr.Trimesh(a.vert_properties[:,:3],a.tri_verts)
def mmatrix(ang=(0,0,0),pos=(0,0,0)):
 t=np.eye(4);t[:3,:3]=Rotation.from_euler('xyz',ang,degrees=True).as_matrix().round(10);t[:3,3]=pos
 return t
def place(g,T):
 return g.transform(np.asarray(T)[:3,:4])
def barhole():
 return box(-48,48,-3.36,3.36,-3.24,3.24)
def pin():
 p=rounded(-34.25,41.,-3.,3.,-2.9,2.9,.7)
 p+=rounded(-40.,-34.,-6.,6.,-2.9,2.9,1.6)
 p-=box(35.8,39.1,-1.78,1.78,-4,4)
 p-=zc(1.5,-3,3,-37.1,0,40)
 return p
def key():
 t=poly([(-1.02,-6.4),(1.02,-6.4),(1.42,3.1),(3.1,3.1),(3.1,5.9),(-3.1,5.9),(-3.1,3.1),(-1.42,3.1)],-1.47,1.47)
 return t.rotate((90,0,0)).translate((37.45,0,0))
# Two motor locks and two barrel locks accept the same printed cross pins.
locks=[mmatrix(pos=(0,sg*31,86.7)) for sg in (-1,1)]+[mmatrix((0,0,90),(x,cy,z)) for x,z in [(63,103.7),(114,100.8)]]
def channel(g):
 for t in locks:g-=place(barhole(),t)
 return g
def base():
 # One print, bottom on bed. Rear stator remains on M7. Cables leave +/- Y.
 q=rounded(-37,38,-39,42,0,3.6,7.5)
 # Tied rails carry the two trunnions and brace only the loaded directions.
 q+=rounded(22,130,cy-31.2,cy+31.2,0,3.6,6)
 q+=rounded(50.5,75.5,cy-35,cy+35,0,3.6,3)
 q+=rounded(106,122,cy-35,cy+35,0,3.6,3)
 q+=zc(35.7,0,5)
 q+=rounded(-21,21,-36.7,36.7,0,5,3)

 for x,y,u,v in [(37,51,-6,34),(75,106,-6,34),(122,135,-5,33)]:
  q-=rounded(x,y,u,v,-2,9,4)
 q+=zc(35.7,3,17.0)
 q+=rounded(-21,21,-36.7,36.7,3,17,3)
 q-=zc(13.5,-1,6)
 q-=zc(31.78,5,24)
 q-=box(-14.96,14.96,-33.42,33.42,5,24)
 q-=box(-13.4,13.4,-51,51,5,24)
 for x in [-24.4,24.4]:
  for y in [-31,31]:
   q+=rounded(x-5.4,x+5.4,y-6.5,y+6.5,2.8,93.2,1.7)

 # Prevent a protrusion at the inner corner of a pillar from obstructing the rear plate.
 q-=zc(31.78,5,94)
 # A pair of open trunnions: the left one captures the flange between two shoulders.
 for a,b in [(55.,71.),(108.,120.)]:
  h=110.2 if a<60 else 107.25
  t=rounded(a,b,cy-32.6,cy+32.6,2.9,h,1.85)
  t-=xd(22.36,a-2,b+2)
  t-=box(a-1,b+1,cy-22.36,cy+22.36,cz,120)
  if a<60:
   t-=box(59.66,66.34,cy-25.4,cy+25.4,cz-25.20,120)
   # Relieve the top for the flange. Edge posts stay continuous.
  # Peaked windows under saddles with a short 5.2 mm bridge.
  opening=[(-24,3.55),(-24,24),(-2.6,45.4),(2.6,45.4),(24,24),(24,3.55)]
  t-=poly([(y+cy,z) for y,z in opening],a-1,b+1).rotate((90,0,90))
  q+=t
  for dy in (-25,25):
   q+=wedge(a-13,a+1,cy+dy-1.9,cy+dy+1.9,3,48,14)
   q+=wedge(b-1,b+13,cy+dy-1.9,cy+dy+1.9,3,48,14,True)
 for dy in (-24.7,24.7):
  q+=box(33.2,120,cy+dy-1.8,cy+dy+1.8,3,11.6)
 # Leave all four factory rear-plate screws untouched. The stator ears index
 # into the rectangular extensions of the socket. A shallow relief below
 # each countersink accommodates a slightly proud screw head.
 for x in (-13.435,13.435):
  for y in (-13.435,13.435):
   q-=zc(4.0,3.4,6.0,x,y,64)
 return channel(q)
def capblank(a,b):
 return (rounded(-33.65,33.65,-24.15,24.15,a,b,2.0)+rounded(-18.66,18.66,-37,37,a,b,2.6))
def guide():
 # Contact only the fixed outer face of the stator. Clear the rotor, adapter and its screw heads.
 q=capblank(59.00,81.25)
 q-=lathe([(0,58),(19.3,58),(19.3,63.2),(12.05,70.45),(12.05,87),(0,87)])
 q-=box(-40,40,6.93,21.27,70.55,84)
 # prune unused corners, ventilation below the pinion
 for x in (-26.,26.):
  q-=rounded(x-3,x+3,-18,-1,58,83,2.5)
 for x in (-12.,0.,12.):
  q-=rounded(x-3.35,x+3.35,-33,-21,58,83,2.5)
 return q
def lid():
 q=capblank(81.25,92.7)
 q-=box(-39,39,-22.,22.,86.0,96)
 # Top inspection ports with narrow webs; no transparent cover needed.
 for j in range(5):
  x=(j-2)*5.0
  q-=rounded(x-1.42,x+1.42,-12.5,14.4,79,94,1.25)
 for x in (-25.,25.):
  q-=rounded(x-4,x+4,9.7,19.3,79,94,1.9)
 for x in (-25.,25.):
  q-=rounded(x-3,x+3,-18,-1,79,94,2.5)
 return channel(q)
def barrel():
 # Put the flat rear flange on the bed so that the inside is a continuous upward taper.
 q=lathe([(20,60),(25,60),(25,66),(22,66),(22,122),(6.1,139.5),
 (6.1,156.5),(6.55,157.05),(6.1,161.50),(6.1,163.5),(5.65,164.5),(4.75,164.5),
 (4.75,134.6),(R,119.9),(R,61.5)],120)
 q+=rounded(-25,25,-25,25,60,66,3.5)-M.cylinder(8,20.8,14.4,n).translate((0,0,59))-zc(R,59,67,N=n)
 return along(q)
def rack(tolerance=.18):
 # 20 degree rack, module 1. Nominal gap at tooth valleys on +Y.
 a=math.tan(math.radians(20));half=(pi/2-tolerance)/2.
 root=pl+1.30;tip=pl-.93
 top=half-.93*a;bot=half+1.30*a
 path=[(-66,root)]
 for i in range(-21,13):
  x=(i+.5)*pi
  path.extend([(x-bot,root),(x-top,tip),(x+top,tip),(x+bot,root)])
 # Stop tabs contact the guide at -2.45 and +32.45 mm.
 path.extend([(41.7,root),(43.0,10.0),(59.,10.0),(60.4,cy-5.85),(77.3,cy-5.85),
              (77.3,cy+5.85),(58.3,cy+5.85),(57.3,21),(42.4,21),(42.4,24.7),
              (36.1,24.7),(36.1,21),(-66.1,21),(-66.1,24.7),(-72,24.7),
              (-72,8.65),(-66,8.65)])
 q=poly(path,Z0,Z1)
 q-=box(70.95,76.05,cy-2.55,cy+2.55,63,89)
 # 5 mm witness marks on the unloaded back skin.
 for i in range(7):
  x=-33.65-i*5
  q-=box(x-.39,x+.39,18.6 if i%2==0 else 19.7,21.5,Z1-.65,Z1+1)
 return q
def crosscut(q):
 return q-box(70.95,76.05,cy-2.55,cy+2.55,50,103)
def plunger():
 # Head is fluid-tight. Load passes from end of rack to solid head, not through the seal.
 q=along(lathe([(0,64),(11.4,64),(11.4,80.2),(16.05,80.2),(16.05,84),
    (18.45,84),(18.45,87.1),(17.65,88),(0,88)]))
 q-=box(62,77.56,cy-6.14,cy+6.14,cz-4.97,cz+4.97)
 return crosscut(q)
def rear():
 # The pin drops in from the large opening and stops short of the bore.
 # A pilot hole at the opposite side allows its removal with a blunt pin.
 q=along(lathe([(11.7,67.8),(17.6,67.8),(18.45,68.65),(18.45,80.1),(11.7,80.1)]))
 q-=box(70.95,76.05,cy-2.55,cy+2.55,cz-17.12,103)
 return q-zc(1.32,54,60,73.5,cy,40)
def keeper():
 return box(71.25,75.75,cy-2.25,cy+2.25,cz-17.10,cz+17.10)
def seal(radius=18.88):
 # ID32.2, rigidly backed. Print upright; channel towards the outlet.
 return along(lathe([(16.06,80.22),(18.22,80.22),(radius,83.30),(radius,83.87),
 (radius-.85,83.87),(17.29,81.32),(16.97,81.32),(16.97,83.87),(16.06,83.87)]))
def rubber():
 return along(lathe([(17.5+1.5*cos(t),82.1+1.5*sin(t)) for t in np.linspace(0,2*pi,56,endpoint=False)]))
def spare():
 return along(zc(21.7,60,74,N=n)-M.cylinder(2.5,20.8,R,n).translate((0,0,59))-zc(R,60.8,76,N=n))
def trialrack():
 return rack()^box(-15,18,5,25,Z0-1,Z1+1)
# Split, axially sliding hose cuff. Both halves print flat and are installed
# after the hose has been pushed over the bead. Male side starts at the root.
def cuff():
 outer=rounded(-13.7,13.7,-5.6,5.6,0,7.5,2.1)+zc(10.2,0,7.5,N=120)
 bore=lathe([(0,-1),(7.6,-1),(7.37,0),(7.02,.55),(7.02,6.95),(7.37,7.5),(7.7,8.5),(0,8.5)],120)
 w=outer-bore
 male=w^box(-20,20,-15,-.12,-1,9)
 female=w^box(-20,20,.12,15,-1,9)
 for x in [-10.25,10.25]:
  tab=poly([(x-1.1,-.5),(x+1.1,-.5),(x+1.1,.27),(x+1.98,2.68),(x-1.98,2.68),(x-1.1,.27)],0,7.48)
  female-=poly([(x-1.29,-.56),(x+1.29,-.56),(x+1.29,.24),(x+2.31,2.94),(x-2.31,2.94),(x-1.29,.24)],-1,9)
  male+=tab
  male+=box(x-2.48,x+2.48,-.67,3.04,0,.76)
 # First 1 mm of the receiving half abuts the stops on the projecting rails.
 female-=box(-20,20,-20,20,-1,.98)
 return [along(x.translate((0,0,140.55))) for x in (male,female)]

def thumb():
 # Emergency unpowered pusher. Same key and socket as F, no supports or additional cap.
 q=rounded(12,21,cy-25,cy+25,Z0,Z1,3)
 q+=rounded(19,77.30,cy-5.85,cy+5.85,Z0,Z1,1.0)
 for side in [-1,1]:
  q+=poly([(20,cy+side*5),(20,cy+side*19.7),(32,cy+side*5.3)],Z0,Z1)
  q+=rounded(16,27.45,cy+side*22-2.65,cy+side*22+2.65,Z0,Z1,1.8)
 for i in range(7):
  x=60-i*5
  q-=box(x-.41,x+.41,cy+(0 if i%2==0 else 2.3),cy+6.3,Z1-.68,Z1+1)
 return crosscut(q)

if __name__=='__main__':
 for fn in [base,guide,lid,pin,key,barrel,rack,plunger,rear,keeper,seal,spare,trialrack,thumb]:
  g=fn();m=trmesh(g);print(fn.__name__,m.is_volume,m.body_count,m.volume/1000,m.bounds.round(2).ravel())
