"""Offline IK for a film shot of the original B601-RS. Never sends actuator commands."""
from pathlib import Path
import csv
import sys,os,math,json,arc
import numpy as np
sys.path.insert(0,os.environ['S'])
from 运动学 import transform,fit,fk,limits,Rotation
from 手法 import soft,lean,turn,PITCH
from scipy.spatial.transform import Slerp
CENTER=np.array([.500,0.,.077])
OFF=-10; RATE=.65; MOUNT=PITCH
CENTER_0=CENTER.copy()
GRIP=lean(MOUNT)
GRIP_X=np.r_[0.,0.,.097]+GRIP@np.array([.021,0.,.025])
def moving(a,b,t):
 m=a.copy()
 m[:3,3]=a[:3,3]*(1-t)+b[:3,3]*t
 m[:3,:3]=Slerp([0.,1.],Rotation.from_matrix([a[:3,:3],b[:3,:3]]))(t).as_matrix()
 return m
def stroke(k,t,lift=0):
 m=arc.spin(k,t,lift)
 m[:3,3]+=CENTER
 return m
def master(i):
 if i<0:
  b=stroke(0,0)
  a=transform(CENTER+np.array([-.163,.044,.113]),turn(-10)@lean(-10))
  m=moving(a,b,arc.ease(i,-38.,-5.))
  m[2,3]=b[2,3]+(.107- .046)*soft((-i-14)/24.)+.046*soft(-i/24.)
  return m
 k=min(i//60,4)
 f=i-60*k
 if i>=227 and i<247:
  v=(i-227)/20.
  m=moving(stroke(3,1),stroke(4,0),arc.ease(v,0,1))
  m[2,3]+=.021*math.sin(math.pi*v)**2
  return m
 if k<4:
  t=f/47.
  if t<=1:return stroke(k,t)
  m=moving(stroke(k,1),stroke(k+1,0),soft((f-47)/13.))
  m[2,3]+=.015*math.sin(math.pi*(f-47)/13.)**2
  return m
 t=(f-7.)/68.
 m=stroke(k,t)
 if f>75:
  m[:3,:3]=turn(15.*arc.ease(f,75.,99.))@m[:3,:3]
  m[2,3]+=.062*soft((f-75)/24.)
  m[1,3]+=.115*soft((f-75)/26.)
  m[0,3]-=.027*soft((f-77)/26.)
 return m
def solve(start=-38,end=337,write=True):
 q=[0.,1.45,.54,.8,0,0];T=transform(GRIP_X,GRIP)
 frames=[];err=[]
 for f in range(start,end):
  m=master(f);gr=m@T
  q=fit(gr,q)
  each=fk(q,True)
  dist=np.linalg.norm(each['gripper_end']-gr);err.append(dist)
  frames.append(dict(film=f+240,tool=m.tolist(),q=q.tolist(),error=dist,frames={k:v.tolist() for k,v in each.items()}))
 joints=np.array([j['q']for j in frames])
 residual=np.asarray(err)
 margin=np.degrees(np.minimum(joints-limits[0],limits[1]-joints))
 dq=np.abs(np.degrees(np.diff(joints,axis=0)))
 stats=dict(count=len(frames),residual=float(residual.max()),peak_error_frame=int(np.argmax(residual))+start+240,
  margin_degrees=float(margin.min()),margin_frame=int(margin.argmin()//6)+start+240,
  max_step_degrees=float(dq.max()),max_step_frame=int(dq.argmax()//6)+start+241)
 if write:
  assert stats["residual"]<1e-6 and stats["margin_degrees"]>0 and stats["max_step_degrees"]<4.5,stats
  print(json.dumps(stats,indent=1),'bad',np.where(residual>1e-6)[0]+start+240)
  h=Path('arm')/'arc.json';h.parent.mkdir(exist_ok=True)
  stats['max_joint_speed_deg_s']=(dq.max(axis=0)*24).tolist()
  stats['unit_info']='All *_frame fields use zero-based film frames at 24 fps. The step index is its arrival frame. The joint data below are for visualisation only. No collision check, no device control.'
  with (h.parent/'route.csv').open('w',newline='') as out:
   w=csv.writer(out,lineterminator='\n')
   w.writerow(['frame_at_24fps','time_s','nozzle_x_mm','nozzle_y_mm','nozzle_z_mm']+['J%d_deg'%i for i in range(1,7)])
   for fr in frames:w.writerow([fr['film'],round(fr['film']/24,5)]+list(np.round(np.asarray(fr['tool'])[:3,3]*1e3,4))+list(np.round(np.degrees(fr['q']),5)))
  (h.parent/'arc-stats.json').write_text(json.dumps(stats,indent=2))
  h.write_text(json.dumps(dict(stats=stats,center=CENTER.tolist(),pitch=MOUNT,start=start,frames=frames),separators=(',',':')))
 return stats
if __name__=='__main__':solve()
