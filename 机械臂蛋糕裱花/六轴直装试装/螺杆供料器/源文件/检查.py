"""Check exported STL / 3MF, mutually exclusive builds, mounting paths and free rotation.
No live device or slicer access. Units mm. Static tolerance is volumetric and is not a fit tolerance.
"""
from 读件 import *
from 电机座 import THICK, HOLES, PCD, PITCH, R, X_FACE, XC, dummy_screw
from itertools import combinations
from collections import Counter
from 排盘 import plans
from scipy.spatial import cKDTree
import hashlib,zipfile
from concurrent.futures import ThreadPoolExecutor
summary={};sigs={};trays={}
def put(k,v):
 summary[k]=v;print(k,v,flush=True)
def stamp(file):
 sigs[str(file.relative_to(D))]=hashlib.sha256(file.read_bytes()).hexdigest()
def printcheck():
 vs={}
 for k,entry in cfg.items():
  f=D/entry['file'];stamp(f)
  m=tr.load_mesh(f)
  assert m.is_volume and m.body_count==1 and m.is_watertight and m.is_winding_consistent,k
  assert abs(m.bounds[0,2])<.0001 and np.allclose(m.extents,entry['box'],atol=.0001)
  vs[k]=m
 put('watertight_stl',len(vs))
 for name,(size,plan) in plans.items():
  f=D/'打印盘'/(name+'.3mf');stamp(f)
  with zipfile.ZipFile(f)as z:
   assert set(z.namelist())=={'[Content_Types].xml','_rels/.rels','3D/3dmodel.model'}
   assert b'unit="millimeter"' in z.read('3D/3dmodel.model')
  sc=tr.load(f,force='scene')
  assert abs(sum(vs[i[0]].volume for i in plan)-sc.volume)<.1
  assert len(sc.graph.nodes_geometry)==len(plan)
  assert sc.bounds[0,:2].min()>2 and sc.bounds[1,:2].max()<size-2 and abs(sc.bounds[0,2])<.001
  items=[sc.graph[it] for it in sc.graph.nodes_geometry]
  for k,x,y in plan:
   hit=[(t,key)for t,key in items if np.linalg.norm(t[:3,3]-[x,y,0])<.001]
   assert len(hit)==1
   t,key=hit[0]
   m=sc.geometry[key]
   assert np.allclose(t[:3,:3],np.eye(3)) and len(m.faces)==len(vs[k].faces) and m.is_volume
   assert cKDTree(vs[k].vertices).query(m.vertices)[0].max()<.0001,k
  trays[name[:2]]=Counter(i[0] for i in plan)
 assert trays['08']==trays['01']+trays['02']+trays['03']
 assert trays['08']==Counter('ABSDFJHPKGLNU')
 assert trays['04']==Counter(['E','P','K','Y1','Y1','Y2','Y2']) and trays['06']==Counter('QQRR')
 assert trays['00']==Counter(['C','T1','T2'])
 assert trays['07']==Counter(['C','C2']) and trays['05']==Counter(['G5','U5'])
 put('trays',{n:dict(t)for n,t in sorted(trays.items())})
 stock=trays['08']+trays['04']+Counter('C')-Counter(['H','Y2','Y2'])
 put('manual_hard_parts',sum(trays['08'].values()))
 put('electric_hard_parts_including_two_shims',sum(stock.values()))
lim=.0005
def overlap(a,b):
 A=a.bounding_box();B=b.bounding_box()
 if any(A[i]>=B[i+3] or B[i]>=A[i+3] for i in range(3)):return 0.
 v=a^b
 assert v.status()==mf.Error.NoError
 return max(v.volume(),0.)
g={}
def reg():
 p=reference(parts())
 for k,m in p.items():
  if k not in ('M2','M5'):g[k]=inv(m)
 g['M2']=xc(28.51,-72.50,-21.49)+xc(17.51,-21.51,-20.49)
 g['M5']=box(-71.91,-50.69,-41,-21.55,-13.,13.)+box(-71.91,-50.69,21.55,41,-13.,13.)
 # Four flat bearing faces. The M2 envelope is used for other parts only.
 g['Bolts']=M.batch_boolean([dummy_screw(11).translate((0,y,z)) for y,z in HOLES],mf.OpType.Add)
 for k in ('M2','M5'):
  v=p[k].vertices;x=v[:,0];y=v[:,1];z=v[:,2]
  if k=='M2':assert np.max(np.hypot(y[x>-21.49],z[x>-21.49]))<17.51 and np.max(np.hypot(y,z))<28.51
  else:assert abs(y).min()>21.55 and abs(y).max()<41 and abs(z).max()<13
 assert overlap(xc(4.74,178,208),g['B'])<lim
 # Non-rotating comparison of F/J/G/E to a conservative continuous cylinder around the flight.
 # Avoid re-meshing the high-density flight at every step.
 g['hexhead']=g['S']^box(-10,46.9,-20,20,-20,20)
 g['Smax']=g['hexhead']+xc(12.005,46.89,167.41)+turn(cone(9.005,6.705,167.4,169.7))
 g['M3max']=xc(17.51,-20.51,-11.0)
 g['M4max']=xc(9.01,-18.,0.0)
 g['Cmax']=xc(13.01,-9.30,14.70)
 g['Hmax']=turn(lat([(0,-5.41),(26.01,-5.41),(26.01,7.71),(14.1,7.71),(12.1,10.01),(12.1,14.91),(0,14.91)]))
 g['S360']=turn(lat([(0,2.7),(8.10,2.7),(8.10,15.8),(8.46,17.4),(8.46,18.85),
 (6.51,18.85),(6.51,23.5),(8.46,25.8),(8.46,36.2),(12.01,40.6375),(12.01,167.4),(9.01,167.4),(6.71,169.7),(0,169.7)],240))
orig='M2 M3 M4 M5 Bolts'
common='A B S D F J P1 K1 L N'
drive='E Y11 Y12 P2 K2 C '+orig
hose_set='Q R Tube'
def subsets():
 groups=[common+' '+k+' '+m+' '+hose_set for m in ('G U','G5 U5')for k in ('H',drive,drive.replace(' C ',' C2 '))]
 pairs=sorted(set().union(*[set(combinations(sorted(t.split()),2)) for t in groups]))
 soft={('Q','Tube'),('R','Tube'),('B','Tube')}
 test=[]
 for i,j in pairs:
  if (i,j) in soft or (i in orig.split() and j in orig.split()):continue
  v=overlap(g[i],g[j])
  assert v<lim,('static',i,j,v)
  test.append([i,j])
 put('configurations',len(groups));put('unique_rigid_pairs',len(test))
 put('soft_contact_mm3',{i+'-'+j:round(overlap(g[i],g[j]),3) for i,j in sorted(soft)})
 rotating={'S','C','C2','M3','M4','H'}
 tested=[]
 for x,y in test:
  if (x in rotating)==(y in rotating):continue
  i,j=(x,y) if x in rotating else (y,x)
  e=g[{'S':'S360','C2':'Cmax'}.get(i,i+'max')]
  v=overlap(e,g[j])
  assert v<lim,('360 envelope',i,j,v)
  tested.append([i,j])
 put('rotating_envelope_rigid_pairs',len(tested))
def fit(req):
 name,moving,fixed,shift_vec=req
 a=np.array(shift_vec,float);n=int(np.ceil(np.linalg.norm(a)/.25))+1;tests=0
 for i in moving.split():
  o=g['Smax' if i=='S' else i]
  for j in fixed.split():
   b=g['Smax' if j=='S' else j]
   bo=np.asarray(o.bounding_box()).reshape(2,3);bb=np.asarray(b.bounding_box()).reshape(2,3)
   if (np.minimum(bo[0],bo[0]+a)>=bb[1]).any()or(np.maximum(bo[1],bo[1]+a)<=bb[0]).any():continue
   for d in np.linspace(a,[0]*3,n):
    if (bo[0]+d>=bb[1]).any()or(bo[1]+d<=bb[0]).any():continue
    v=overlap(o.translate(d),b);tests+=1
    assert v<lim,('insertion',name,i,j,d,v)
 print('OK',name,tests,flush=True)
 return dict(name=name,moved=moving,against=fixed,from_mm=shift_vec,samples=n,pair_evaluations=tests)
def paths():
 g['K2high']=g['K2'].translate((0,0,11))
 g['Nhigh']=g['N'].translate((0,0,10))
 station='A B D F J S P1 K1'
 feed=station+' G G5 U U5 L N'
 setup=feed+' E Y11 Y12 C '+orig
 series=[
 ('后盖从六角柄套入','F','S',(-45,0,0)),
 ('叉从上方插入','J','S F',(0,0,46)),
 ('机筒套入','B','F S J',(155,0,0)),
 ('前脚滑入','D','B',(70,0,0)),
 ('双法兰落座','B S F J D','A',(0,0,87)),
 ('后盖横销','P1','B S F J A',(0,-88,0)),
 ('后盖插键','K1','B S F J A P1',(0,0,45)),
 ('手轮','H',station,(-40,0,0)),
 ('大小斗沿轨道','G G5',station+' H',(187,0,0)),
 ('料斗闩','L',station+' G G5',(0,-58,0)),
 ('料斗小键从侧面送入','Nhigh',station+' G G5 L',(0,42,0)),
 ('料斗小键落入','N',station+' G G5 L',(0,0,10)),
 ('小盖','U',station+' G L N',(0,0,24)),
 ('大盖','U5',station+' G5 L N',(0,0,24)),
 ('裸机沿轴对接背板','M2 M3 M4 M5','E',(60,0,0)),
 ('两条垫片从背后放平','Y11 Y12','E M2 M5',(-30,0,0)),
 ('四颗螺丝从后穿板','Bolts','E Y11 Y12 M5',(-24,0,0)),
 ('联轴套接原齿轮','C C2',orig+' E',(36,0,0)),
 ('背板电机总成推进','E Y11 Y12 C C2 '+orig,feed,(-72,0,0)),
 ('底座横销','P2',setup,(0,-85,0)),
 ('底座插键侧移','K2high',setup+' P2',(0,38,0)),
 ('底座插键落入','K2',setup+' P2',(0,0,11))]
 with ThreadPoolExecutor(3)as pool:result=list(pool.map(fit,series))
 put('assembly_path_count',len(result));summary['paths']=result
def kinematic():
 # Nominal free play at the first > 0.0005 mm³ of overlap, with all other bodies fixed.
 def touch(s,target,maximum,turning=False):
  def vol(x):
   w=g[s].rotate((x,0,0)) if turning else g[s].translate((x,0,0))
   return max((overlap(w,g[j]),j)for j in target.split())
  assert vol(0)[0]<lim
  assert vol(maximum)[0]>lim,(s,target,maximum,vol(maximum))
  lo=0.;hi=maximum
  for _ in range(13):
   mid=(lo+hi)/2.
   if vol(mid)[0]<lim:lo=mid
   else:hi=mid
  return [round(hi,4),vol(hi)[1]]
 play={}
 for s,targets,stop in [('M4','C',7),('M4','C2',7),('hexhead','C',10),('hexhead','C2',10),('hexhead','H',10)]:
  play[s+' vs '+targets]=[touch(s,targets,k*stop,True)for k in (-1,1)]
 put('first_contact_deg',play)
 a={}
 for s,targets in [('Smax','B F J C',),('C','F hexhead M3 M4'),('C2','F hexhead M3 M4')]:
  a[s]=[touch(s,targets,k*3)for k in (-1,1)]
 put('first_axial_contact_mm',a)
 assert a['Smax'][0][1]=='F' and a['Smax'][1][1]=='J'
 assert overlap(g['T1'].translate((23,0,0)),g['T2'].translate((6,0,0)))<lim
 assert overlap(g['C'],g['T2'].translate((6,0,0)))<lim
 assert overlap(g['C'],g['T2'].translate((6,0,0)).rotate((10,0,0)))>lim
 assert overlap(g['T1'],xc(12.01,-2,14))<lim
 put('trial_stem_insertion_mm',8.7)
 # Prove the sign from the sampled helix, independent of the motor protocol.
 # For a right handed screw a -90° rotation advances the same flight by +4 mm.
 p=parts()['S'].vertices
 ring=p[(p[:,0]>=54.1)&(p[:,0]<=82.8)]
 q=ring[(ring[:,0]>=55)&(ring[:,0]<78)]
 spun=q@mat((-90,0,0))[:3,:3].T
 # compare unshifted -90° sample to the unrotated geometry at X - 4:
 # rotating a helix segment into the current point by -90° is identical to translating it by +4.
 invtarget=ring+[4,0,0];err=cKDTree(invtarget).query(spun[spun[:,0]>=58.5])[0]
 assert err.max()<.0001,err.max()
 put('lead_check',dict(angle_deg=-90,phase_mm=4,vertex_error_mm=round(err.max(),7),view='CCW viewed from motor, looking toward outlet'))
 # Geometric void per pitch, not volumetric efficiency or output.
 s0=g['S']
 data={}
 for a0 in (58.,112.,148.):
  core=xc(12.4,a0,a0+16)
  data[str(int(a0))]=round((core-s0).volume()/1000,3)
 put('bore_space_per_pitch_ml_by_x_mm',data)
 extra=(xc(12.4,46.9,166.9)-s0).volume()/1000
 put('flight_zone_void_ml',round(extra,2))
 put('dry_670_and_uncovered_620_ml',[round(pi*6**2*x/1000,2)for x in (670,620)])

def backplate():
 # OEM reference: RS00 rear face, 4 x M3 on PCD 38, casing thread depth 4.0.
 e=g['E']
 rear=original('M2').vertices
 assert abs(rear[:,0].min()-X_FACE)<.001
 rows=[]
 for y,z in HOLES:
  axis=np.hypot(rear[:,1]-y,rear[:,2]-z)
  ring=rear[abs(axis-1.25)<.01,0]-X_FACE
  assert any(abs(ring)<.001) and any(abs(ring-4.)<.001)
  assert overlap(xc(1.74,XC-1,X_FACE+1).translate((0,y,z)),e)<lim
  # Min. 9 mm free driver diameter ending at the bearing face, along a 125 mm insertion line.
  assert overlap(xc(4.50,XC-125,XC).translate((0,y,z)),e)<lim
  for x in (XC+.2,X_FACE-.2):
   assert overlap(xc(3.25,x,x+.1).translate((0,y,z)),e)>2.0
  rows.append(dict(center_yz_mm=[round(y,4),round(z,4)],mesh_tap_minor_mm=2.5,mesh_depth_mm=4.))
 put('motor_pattern',dict(holes=rows,PCD_mm=PCD,adjacent_mm=round(PITCH,4),manual_thread='M3',plate_mm=THICK,driver_test_diameter_mm=9))
 stacks={}
 for L in (10,11,12):
  d=L-10
  ids=[f'Y{d}1',f'Y{d}2']if d else []
  target=XC-d
  check=[]
  for k in ids:
   bounds=g[k].bounding_box()
   assert abs(bounds[0]-target)<.001 and abs(bounds[3]-XC)<.001
   for j in ('E','M2','M5'):assert overlap(g[k],g[j])<lim
  for y,z in HOLES:
   screw=dummy_screw(L).translate((0,y,z))
   assert abs(screw.bounding_box()[0]-target+3)<.0001
   assert abs(screw.bounding_box()[3]-X_FACE-3)<.0001
   for k in ids+['E','M5']:
    assert overlap(screw,g[k])<lim,(k,L)
    assert overlap(xc(4.50,XC-125,target).translate((0,y,z)),g[k])<lim
   # A continuous annular support area under the head is required.
   contact=xc(2.75,target,target+.1).translate((0,y,z))
   val=sum(overlap(contact,g[k]) for k in ids+['E'])/.1
   assert val>11,(L,val)
   check.append(val)
  stacks[L]=dict(under_head_mm=L,shim_each_row_mm=d,protrusion_mm=3,min_head_contact_mm2=round(min(check),2))
 put('flat_head_underside_options',stacks)
 # With original ports on ±Y, elbow leads can point +/-X or +/-Z. Model a swept
 # 12 mm diameter, 25 mm long extension with its centre at |Y|=41.
 # Test these plus intermediate angular orientations and the full excluded side band.
 fixed='E P2 K2 A B F J C G G5 Y11 Y12 Bolts'
 sampled=[]
 for side in (-1,1):
  band=box(-113,-10,*sorted((side*29.,side*95.)),-41.99,51)
  assert overlap(band,e)<lim
  for a in range(0,360,5):
   tube=xc(6,0,25).rotate((0,a,0)).translate((-61,side*41,0))
   assert tube.bounding_box()[2]>-42
   for k in fixed.split():
    assert overlap(tube,g[k])<lim,(k,side,a)
   sampled.append([side,a])
 put('lead_space',dict(both_sides=True,free_band_from_abs_y_mm=29,band_x_mm=[-113,-10],tube_diameter_mm=12,extension_mm=25,at_mm=[-61,'+/-41',0],angular_step_deg=5,sampled=len(sampled),min_test_height_over_table_mm=17,scope='Illustrative elbow swept envelope; actual plug and cable not measured. No claim that downward bend clears an arbitrary tabletop.'))
 # Only physically plausible end stop on A is provided by the common P2 and tails.
 for sign in (-1,1):
  assert overlap(e.translate((sign*.5,0,0)),g['P2'])>lim
  assert overlap(e.translate((0,sign*.6,0)),g['A'])>lim
 put('retained_tongue_centers_y_mm',[-23.3,23.3])

def main():
 printcheck();reg();subsets();paths()
 kinematic();backplate()
 summary['scope']='Rigid nominal geometry. Original M2, M5 modeled by envelopes. Thread engagement by dimension only. No load, deformation, pressure or physical wiring checks.'
 summary['sha256']=sigs;(V/'装配检查.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False))
if __name__=='__main__':main()
