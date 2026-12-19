"""Planar camera registrations of the album, page and tablet for editable motion plates."""
import cv2 as cv, numpy as np
from functools import lru_cache
from pathlib import Path
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d as smooth
import json
from timeline import raw,resize,source,lens,u8,ease,join,mix
import post
cv.setNumThreads(1)
TR=Path('tracks');TR.mkdir(exist_ok=True)
def polygon(points,size):
 a=np.zeros(size[::-1],'uint8');cv.fillPoly(a,[np.int32(points)],255)
 return a
@lru_cache(maxsize=40)
def frames(name):
 return len(list(Path('vid',name).glob('???.jpg')))
def get(name,f,size=(836,941)):
 n=frames(name)
 if not n:raise FileNotFoundError(name)
 assert 0<=round(f)<n,(name,f,n)
 im=resize(source(name,round(f)),*size)
 return im
def match(source,reference,mask=None):
 # Target is a flat static prop or a stable patch of background.
 gray=lambda a:cv.cvtColor(a,cv.COLOR_BGR2GRAY)
 ref=gray(reference);src=gray(source)
 p=cv.goodFeaturesToTrack(ref,180,qualityLevel=.008,minDistance=8,mask=mask)
 z=np.eye(3,dtype='f')
 if p is None or len(p)<4:return z,0.
 opt=dict(winSize=(29,29),maxLevel=4,criteria=(cv.TERM_CRITERIA_EPS|cv.TERM_CRITERIA_COUNT,32,.01))
 q,ok,e=cv.calcOpticalFlowPyrLK(ref,src,p,None,**opt)
 t,back,e2=cv.calcOpticalFlowPyrLK(src,ref,q,None,**opt)
 valid=(ok[:,0]>0)&(back[:,0]>0)&(np.linalg.norm(t[:,0]-p[:,0],axis=1)<1.4)&(e[:,0]<16)
 if valid.sum()<4:return z,0.
 M,good=cv.estimateAffinePartial2D(p[valid,0],q[valid,0],method=cv.RANSAC,ransacReprojThreshold=1.9)
 if M is None or good.sum()<3:return z,0.
 z[:2,:3]=M
 return z,float(good.sum())
def stabilise(name,ref,points,size=(836,941),exclusions=()):
 base=resize(raw(ref),*size)
 mask=polygon(points,size)
 for pts in exclusions:
  mask[polygon(pts,size)>0]=0
 n=frames(name)
 trans=[];confidence=[]
 for i in range(n):
  M,score=match(get(name,i,size),base,mask)
  trans.append(M);confidence.append(score)
 trans=np.array(trans);scores=np.array(confidence)
 test=(scores>=5)&(abs(trans[:,0,0]-1.)<.065)&(abs(trans[:,0,1])<.04)
 if test.sum()<3:
  print('No fix on', name)
  trans[:]=np.eye(3)
 else:
  trans=PchipInterpolator(np.where(test)[0],trans[test])(np.clip(np.arange(n),np.where(test)[0][0],np.where(test)[0][-1]))
  trans=smooth(trans,.62,axis=0)
 print(name,'good',test.sum(), '/',n,'translation',np.round(trans[:,0:2,2].min(axis=0),1),np.round(trans[:,0:2,2].max(axis=0),1),'scale',round(trans[:,0,0].min(),3),round(trans[:,0,0].max(),3))
 np.save(TR/(name+'_camera.npy'),trans)
def camera_pass():
 room=np.float32([[0,0],[835,0],[835,940],[0,940]])
 for nm,f,block in [('01album','actorsR',[(194,0),(606,0),(836,309),(836,940),(151,940),(165,697),(299,188)]),
 ('02draw','actorsL',[(0,117),(223,9),(486,0),(662,162),(739,810),(0,804)]),
 ('05set','openL',[(0,117),(214,20),(526,0),(703,200),(743,825),(0,825)]),
 ('06raise','pickL',[(0,0),(616,0),(748,630),(655,712),(0,661)]),
 ('06tap','pickR',[(151,0),(598,0),(835,177),(835,669),(235,673),(194,466)]),
 ('07position','pickL',[(0,0),(616,0),(748,630),(655,712),(0,661)])]:
  if frames(nm):stabilise(nm,f,room,exclusions=[block])
 for n in ['08paper','08smile','11smile','13paper','14touch','15paper','16end']:
  if frames(n):
   stabilise(n,'hero',[[0,0],[879,0],[912,439],[982,593],[970,934],[0,939]],size=(1672,941))
@lru_cache(maxsize=30)
def load(n):
 f=TR/(n+'.npy')
 return np.load(str(f)) if f.is_file() else None
def view(name,i,size=(836,941)):
 im=get(name,i,size)
 C=load(name+'_camera')
 if C is not None:
  im=cv.warpAffine(im,C[int(i),:2,:],size,flags=cv.INTER_CUBIC|cv.WARP_INVERSE_MAP,borderMode=cv.BORDER_REPLICATE)
 return im
def screen_tracker(name='06tap'):
 q=post.tabq.astype('f')
 ref=raw('pickR')
 mask=polygon(q,(836,941));mask=cv.dilate(mask,np.ones((34,34),'uint8'))-cv.erode(mask,np.ones((12,12),'uint8'))
 pts=[]
 for i in range(frames(name)):
  a=view(name,i);tr,confidence=match(a,ref,mask)
  pts.append(cv.perspectiveTransform(q[None],tr)[0])
 if pts:
  pts=smooth(np.stack(pts),1.8,axis=0)
  np.save(TR/(name+'_tab.npy'),pts)
  print('Tablet start,end',np.round(pts[0]),np.round(pts[-1]))
def quads(name,marks,N=None,sigma=0.):
 """Interpolate hand-keyed coordinates in stabilised 1672/836 frames."""
 if N is None:N=frames(name)
 keys=sorted(marks.keys());p=PchipInterpolator(keys,np.array([marks[k] for k in keys],dtype='f'))
 points=p(np.clip(np.arange(N),min(keys),max(keys)))
 if sigma>0:points=smooth(points,sigma,axis=0)
 assert points.shape==(N,4,2)
 np.save(TR/(name+'.npy'),np.float32(points))
 return points
def gallery(name,region=None,num=10,cols=5,step=0,full=False,thumb=None,dst=None,samples=None):
 im=[];size=(1672,941) if full else (836,941)
 if not samples:samples=list(np.linspace(0,frames(name)-1,num).round().astype(int))
 for i in samples:
  a=view(name,i,size)
  if step>0:
   for y in range(step,size[1],step):
    cv.line(a,(0,y),(size[0],y),(20,191,223),1)
    cv.putText(a,str(y),(region[0]+3 if region else 10,y-5),0,.52,(56,214,234),1,cv.LINE_AA)
   for x in range(step,size[0],step):
    cv.line(a,(x,0),(x,size[1]),(37,209,210),1)
    cv.putText(a,str(x),(x+3,region[1]+24 if region else 25),0,.49,(13,215,236),1,cv.LINE_AA)
  if region:
   x,y,x1,y1=region;a=a[y:y1,x:x1].copy()
  if thumb:a=resize(a,thumb,round(a.shape[0]*thumb/a.shape[1]))
  a=cv.copyMakeBorder(a,0,22,0,0,cv.BORDER_CONSTANT,value=(15,15,15))
  cv.putText(a,str(i),(17,len(a)-5),0,.56,(230,210,204),1,cv.LINE_AA)
  im.append(a)
 while len(im)%cols:im.append(np.zeros_like(im[0]))
 a=np.vstack([np.hstack(im[i:i+cols]) for i in range(0,len(im),cols)])
 cv.imwrite(str(dst or ('test/'+name+'-lookup.jpg')),a,[1,96])
 return a
if __name__=='__main__':
 camera_pass();screen_tracker()
