"""Print orientations, assembly placements and mesh-level inspection set. Run with 供料结构.py on sys.path."""
from 供料结构 import *
def motor():
 # original URDF has adapter flat +y. STEP flat -z; rotate shaft by a quarter turn.
 v=np.eye(4);v[:3,:3]=[[0,0,-1],[0,1,0],[1,0,0]]
 v[1,3]=.003866;v[2,3]=5
 m0=tr.load_mesh(A/'原厂齿轮.step网格.stl');m0.apply_transform(v)
 m1=tr.load_mesh(A/'原厂转接盘.step网格.stl');m1.apply_transform(v)
 # Tooth center originally at -1.021 degrees in (y,z), put at +Y.
 tilt=mmatrix((0,0,1.021))
 m0.apply_transform(tilt);m1.apply_transform(tilt)
 if not (D.parents[2]/'B601-RS/model/meshes/motor_7.STL').is_file():
  out={k:tr.load_mesh(A/(k+'.stl')) for k in ('M1','M2','M5')}
  out.update(M3=m1,M4=m0)
  return out
 # URDF motor contains connector plate, rotor and two cable clips. Remove the rotor adapter,
 # then use STEP mesh 356 for adapter and 345 for the previously absent pinion.
 m=tr.load_mesh(D.parents[2]/'B601-RS/model/meshes/motor_7.STL')
 m.vertices*=1000;m.vertices[:,0]+=157.20932
 pieces=m.split(only_watertight=False)
 s=mmatrix((90,0,90),(0,0,5))
 # [x,y,z] => [y,z,x]
 s[:3,:3]=[[0,1,0],[0,0,1],[1,0,0]]
 return {'M1':pieces[0].apply_transform(s),'M2':tr.util.concatenate([p for i,p in enumerate(pieces) if i not in (0,16,17,18,19,20)]).apply_transform(s),'M3':m1,'M4':m0,'M5':tr.util.concatenate([pieces[i] for i in [17,18,19,20]]).apply_transform(s)}
def motor_envelope():
 g=zc(28.51,8.01,59.0)+zc(17.51,58.95,60)
 for i in (-1,1):g+=box(-13,13,min(i*27.8,i*41.0),max(i*27.8,i*41.0),8.59,29.81)
 return g
def overlap(a,b):
 return max(0.,(a^b).volume())
def manual():
 # Optional hand drive replaces motor, adapter and original pinion as a group, not for mounting on the rotor.
 # 54.2 high open stand. Axle passes through bored version of C and self-centres on a bearing tube.
 q=zc(14.8,5.0,59.00)-zc(6.24,27,62)
 for angle in [0,90,180,270]:
  q+=box(10,24.4,-2.7,2.7,5,59.00).rotate((0,0,angle))
  q+=zc(4.2,5,59.00,24.4*cos(radians(angle)),24.4*sin(radians(angle)),48)
 q+=zc(31.28,5,9)-zc(15.8,4,10)
 q+=rounded(-13.5,13.5,-32.95,32.95,5,9,1.8)-zc(15.7,4,10)
 q-=zc(6.24,27,61)
 ana=lid()-zc(9.56,76,96)
 # Full-height tooth profile generated from one section of the actual STEP pinion.
 p=motor()['M4'].section([0,0,1],[0,0,69+1.8])
 boundary=max(p.discrete,key=lambda a:np.linalg.norm(a[:,:2],axis=1).max())
 r=poly(boundary[:-1,:2],70.5,80.5)
 r+=lathe([(0,27),(5.28,27),(5.94,27.9),(5.94,71),(6.45,79.8),(6.45,80.5),(9.09,80.5),(9.09,81.26),(9.09,93.3),(21.9,93.3),(22.5,94.2),(22.5,103.5),(21.8,104.3),(0,104.3)])
 for a in np.arange(16)*pi/8:
  r-=zc(3.4,91.1,105,24.25*cos(a),24.25*sin(a),44)
 r-=box(-.65,.65,6,18,103.52,105)
 return q,ana,r

files={};preview={};meta={}
def out(k,name,g,count=1,t='硬料',angles=(0,0,0),display=True,shades='teal'):
 z=mmatrix(angles)
 src=trmesh(g);m=src.copy();m.apply_transform(z)
 shift=np.r_[-m.bounds.mean(axis=0)[:2],-m.bounds[0,2]]
 z[:3,3]=shift;m.apply_translation(shift)
 f=F/t/(k+'-'+name+'.stl')
 m.export(f);m=tr.load_mesh(f)
 print(k,t,round(m.volume/1000,1),m.extents.round(2),m.is_volume,m.body_count)
 assert m.is_volume and m.is_watertight and m.body_count==1 and abs(m.bounds[0,2])<.0001,(k,'bad mesh')
 meta[k]=dict(file=str(f.relative_to(D)),title=name,n=count,material=t,box=m.extents.round(3).tolist(),volume_mm3=round(m.volume,4),stl_to_mm=np.linalg.inv(z).round(9).tolist(),color=shades)
 if display:preview[k]=src
 files[k]=m
def allfiles():
 out('A','底座与双鞍座',base(),shades='ivory')
 out('B','M7压座与齿条导槽',guide())
 out('C','防抬压盖',lid(),shades='plum')
 out('D','横销-打印4根',pin(),4,shades='gold')
 out('E','料筒-内径37.6-插管12',barrel(),angles=(0,-90,0),shades='teal')
 out('F','模1齿条与推杆',rack(),shades='pink')
 out('G','活塞前芯',plunger(),angles=(0,90,0),shades='ivory')
 out('H','活塞后环',rear(),angles=(0,90,0),shades='plum')
 out('I','活塞方销',keeper(),angles=(0,90,0),shades='gold')
 out('J','薄唇圈-外径37.76',seal(),1,'TPU',(0,-90,0),shades='ink')
 out('J0','薄唇圈-外径37.60-紧时用',seal(18.80),1,'TPU',(0,-90,0),False)
 out('K','防退小键-打印4枚',key(),4,angles=(90,0,0),shades='amber')
 out('P1','短筒-内径37.6',spare(),1,'先试配',(0,-90,0),False)
 out('P2','试啮合短齿条',trialrack(),1,'先试配',display=False)
 out('P3','横销孔试块',rounded(-5,5,-7,7,-6,6,1)-barhole(),1,'先试配',display=False)
 out('P4','原电机背板定位样框',base()^box(-40,39,-39,39,2.8,8.3),1,'先试配',display=False)
 a,b,c=manual()
 out('L','手动版-替电机支座',a,1,'可选',shades='mint')
 out('N','手动版-开口上盖-替代C',b,1,'可选',shades='plum')
 out('P','手动版-一体旋钮带齿轮',c,1,'可选',(180,0,0),shades='gold')
 u,v=cuff()
 out('Q','管夹榫片-单端一件',u,1,'硬料',(0,-90,0),shades='gold')
 out('R','管夹槽片-单端一件',v,1,'硬料',(0,-90,0),shades='amber')
 out('U','手推版-拇指推杆-替代F',thumb(),1,'可选',shades='pink')
 for k,v in motor().items():preview[k]=v
 for k in ('E','H','J','G','B','A','C'):
  g=invmesh(preview[k]);axis=cy if k in ('E','J','G','H') else 0.
  rect=box(-100,200,axis,150,-1,130)
  preview['cut'+k]=trmesh(g^rect)
 for k,m in preview.items():m.export(A/(k+'.stl'))
 # Match the V2 spigot coordinate system. End cap is concentric with E.
 t=mmatrix((0,90,0),(84.5,cy,cz))
 for k,u in [('软管','PVC'),('卡箍','卡箍')]:
  donor=D.parent/'V2'/('参考/'+u+'.stl')
  if donor.is_file():
   m=tr.load_mesh(donor);m.apply_transform(t);m.export(A/(k+'.stl'))
  else:assert (A/(k+'.stl')).is_file()
 d=dict(parts=meta,locks=[i.tolist() for i in locks],bore=2*R,stroke=stroke,center=[cy,cz])
 (A/'零件表.json').write_text(json.dumps(d,ensure_ascii=False,indent=1))
if __name__=='__main__':allfiles()
