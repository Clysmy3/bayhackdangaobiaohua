"""Check the change in approximate closed mesh volume during each stroke.
This is a motion-graphics continuity test only. It cannot calibrate a real dispenser.
"""
import arc as a, numpy as np
def volume(k,t):
 P=a.geo(k,t)
 if P is None:return 0.
 # the two lids are non-planar at the mouth. Close them to their centroids.
 P=P-P.mean((0,1))
 P=np.concatenate((np.repeat(P[:1].mean(1,keepdims=True),P.shape[1],axis=1),P,np.repeat(P[-1:].mean(1,keepdims=True),P.shape[1],axis=1)),axis=0)
 A=P[:-1];B=P[1:];C=np.roll(A,-1,axis=1);D=np.roll(B,-1,axis=1)
 return (np.sum(np.cross(A,C)*B)+np.sum(np.cross(C,D)*B))/6.
if __name__=='__main__':
 for k in range(5):
  n=47 if k<4 else 68
  d=np.array([volume(k,t/n) for t in range(n+7)])
  s=d/d[-1]*100.
  drop=max(0.,-np.diff(s).min())
  print('Shell',k+1,'largest drop (percentage points)',round(drop,3),'peak (%)',round(s.max(),2))
  assert np.isfinite(d).all() and d[-1]>0 and drop<.4 and s.max()<101.2
