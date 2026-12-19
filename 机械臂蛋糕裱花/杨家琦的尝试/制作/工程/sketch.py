from pathlib import Path
import cv2 as cv
import numpy as np
import os,math,functools
import arc
cv.setNumThreads(1)
root=Path(os.environ['T']); dest=root/'参考图'
dest.mkdir(exist_ok=True)
def u8(v):return np.clip(v,0,255).astype('uint8')
def resize(im,w,h):return cv.resize(im,(w,h),interpolation=(cv.INTER_AREA if w<im.shape[1] else cv.INTER_LANCZOS4))
def blur(im,s):return cv.GaussianBlur(im,(0,0),s)
def norm(v):return v/max(1e-5,np.linalg.norm(v))
def randfield(rng,w,h,s,ys=None):
 return cv.resize(rng.normal(size=(max(2,int(h/(ys or s))),max(2,int(w/s)))).astype('f'),(w,h),interpolation=cv.INTER_CUBIC)
def toimg(xy,W,K=50.,dy=45.55):
 return (np.array(xy)-np.array([0.,dy]))*np.array([K,-K])+[W*.5,W*28/116]
def tofig(xy):
 return (np.array(xy)-np.array([0.,45.55]))*np.array([1/116,-1/56])+[.5,.5]
def fifth():
 a=arc.outline(4,251)
 a=np.vstack([a, a[0]])
 return np.vstack((a[228:],a[1:229]))
def progress(q):
 pts=fifth();dd=np.linalg.norm(np.diff(pts,axis=0),axis=1);n=np.cumsum(np.r_[0.,dd]);n/=n[-1]
 j=np.searchsorted(n,q,side='right');j=min(max(1,j),len(n)-1)
 return np.vstack((pts[:j],pts[j-1]+(pts[j]-pts[j-1])*((q-n[j-1])/max(1e-8,n[j]-n[j-1]))))
def graphite(save=True,K=33):
 W=116*K;H=56*K
 res=np.zeros((H,W),'uint8');rng=np.random.default_rng(6813)
 def pen(dest,pts,weight=.215,ink=207,wiggle=.044,seed=None):
  rd=rng if seed is None else np.random.default_rng(seed)
  a=np.array(pts);length=np.linalg.norm(np.diff(a,axis=0),axis=1);d=np.r_[0,np.cumsum(length)]
  if d[-1]<.001:return
  vec=np.linspace(0,d[-1],max(8,int(d[-1]/.12)))
  q=np.stack([np.interp(vec,d,a[:,0]),np.interp(vec,d,a[:,1])],axis=1)
  for step,amp in [(1.51,1),(.3,.39),(.079,.24)]:
   space=np.arange(0,d[-1]+step*1.5,step)
   q+=np.stack([np.interp(vec,space,rd.normal(0,wiggle*amp,len(space))) for _ in range(2)],axis=1)
  xy=np.rint(toimg(q,W,K)).astype(np.int32)
  spacing=np.arange(0,d[-1]+2.61,1.27)
  force=np.interp(vec,spacing,rd.uniform(.67,1.2,len(spacing)))
  # Slightly gentler pressure when the pencil comes to rest.
  force*=.6+.4*np.minimum(1.,np.minimum(vec,vec[-1]-vec)/.46)
  for i,(a,b) in enumerate(zip(xy[:-1],xy[1:])):
   cv.line(dest,a,b,int(min(255,ink*(.58+.42*force[i]))),max(1,int(K*weight*force[i]+.5)),cv.LINE_AA)
 def stroke(pts,weight=.23,ink=194,wiggle=.05):
  pen(layer,pts,weight,ink,wiggle)
 def line(u,d):
  u=np.asarray(u)
  return arc.axis(k,u,np.asarray(d)+.028*np.sin(4*u+k-.35))
 def unite():
  np.maximum(res,layer,out=res);layer[:]=0
 layer=np.zeros_like(res)
 for k in range(4):
  # Handmade charcoal shading just inside the curved edge of each flute.
  mask=np.zeros_like(res);outer=arc.outline(k,400)
  cv.fillPoly(mask,[np.int32(toimg(outer,W,K))],255,lineType=cv.LINE_AA)
  a=np.linspace(.003,.994,200)
  for j,d in enumerate([-.94,-.78,-.37,.22,.71,.937]):
   for i in range(13):
    u1=rng.uniform(.007,.23);u2=rng.uniform(.5,.99)
    u=np.linspace(u1,u2,82)
    slope=np.clip(d+float(rng.normal(0,.042))+rng.uniform(.08,.149)*np.sin(u*np.pi)*(1 if j%2==1 else -1),-.998,.998)
    pts=line(u,slope)
    stroke(pts,rng.uniform(.05,.108),rng.uniform(54,119),.047)
  unite()
  for j,(d1,d2) in enumerate(zip([-.991,-.849,-.491,.022,.536,.878],[-.849,-.491,.022,.536,.878,.989])):
   # Oblique engraved hatching, with the length modulated around shiny crests.
   for s0 in np.arange(.028+rng.uniform(-.006,.007),.968,.0125):
    s0+=rng.normal(0,.0028)
    f=(.92 if j in [0,1,5] else .48)+.19*np.cos(s0*2*np.pi+1.22*j)
    f+=rng.normal(0,.156)
    f=np.clip(f,.12,.98)
    seq=np.linspace(0,1,10)
    us=s0+seq*rng.uniform(.016,.051)*(1-s0)**.43
    ds=d1+(d2-d1)*seq*f+(seq*seq-seq)*.014
    stroke(line(us,ds),rng.uniform(.036,.085),rng.uniform(64,169),.021)
    if j in [1,2,3,4] and rng.random()>.21:
     stroke(line(s0+seq*.015,d2-seq*(d2-d1)*rng.uniform(.09,.36)),rng.uniform(.048,.089),rng.uniform(75,151),.014)
  layer[mask==0]=0;unite()
  for j,d in enumerate([-.86,-.603,-.307,.005,.302,.593,.86]):
   u=np.linspace(rng.uniform(.004,.117),rng.uniform(.824,.99),144)
   v=d+.092*np.sin(u*np.pi+.24*j)*np.sin(np.pi*u)
   stroke(line(u,v),(.12 if j%2 else .154),rng.uniform(149,202),.046)
   if j%2==0:
    for a0,a1 in [(.061,.233),(.38,.528),(.601,.811)]:
     u=np.linspace(a0+rng.uniform(0,.04),a1,30)
     stroke(line(u,d+.054+.098*np.sin(u*np.pi+.24*j)*np.sin(np.pi*u)),.061,142,.024)
  layer[mask==0]=0;unite()
  stroke(outer,.273,216,.054);unite()
  for _ in range(9):
   j=rng.integers(0,733)
   stroke(outer[j:j+rng.integers(32,132)]+rng.normal(0,.112,(1,2)),rng.uniform(.05,.114),rng.uniform(85,163),.036)
  unite()
 # Four complete shells, separate outline for the animated fifth.
 partial=res.copy()
 pen(layer,fifth(),.273,217,.035,seed=140)
 def grain(v):
  x=v.astype('f')
  x=(.72*x+.28*blur(x,2.3))*(.964+randfield(rng,W,H,.84)*.156+randfield(rng,W,H,4.5)*.058)
  x+=blur(cv.dilate(v,np.ones((4,4),'uint8')).astype('f'),5.6)*.062
  return cv.resize(u8(x),(2320,1120),interpolation=cv.INTER_AREA)
 pa=grain(partial);fifth_ink=grain(layer)
 if save:
  cv.imwrite('ink.png',pa);cv.imwrite('fifth.png',fifth_ink)
  a=np.zeros((1120,2320,4),'uint8');a[:,:,:3]=[43,45,48];a[:,:,3]=np.maximum(pa,fifth_ink)
  cv.imwrite(str(root/'制作'/'贝壳铅笔稿-透明.png'),a)
 return pa,fifth_ink
@functools.lru_cache(maxsize=1)
def files():
 return cv.imread('ink.png',0),cv.imread('fifth.png',0)
@functools.lru_cache(maxsize=80)
def art(q=1):
 a,b=files()
 if q<=0:return a
 if q>=1:return cv.max(a,b)
 mask=np.zeros_like(a);xy=np.int32(tofig(progress(q))*[2320,1120])
 cv.polylines(mask,[xy],False,255,12,cv.LINE_AA)
 return cv.max(a,cv.min(b,mask))
def patina(im,bounds):
 rng=np.random.default_rng(12)
 h,w=im.shape[:2];x0,y0,x1,y1=bounds
 x=np.arange(w,dtype='f')[None,:];y=np.arange(h,dtype='f')[:,None]
 paper=blur(np.float32(im[:,:,2]>140),.68)
 edge=np.minimum(np.minimum(np.abs(x-x0),np.abs(x-x1)),np.minimum(np.abs(y-y0),np.abs(y-y1)))
 rngp=randfield(rng,w,h,114)*.37+randfield(rng,w,h,37)*.27+randfield(rng,w,h,6)*.105+randfield(rng,w,h,2)*.043
 outer=np.exp(-edge/65)*(1.05+.65*rngp)
 spot=np.zeros((h,w),'uint8')
 for i in range(1750):
  a=int(rng.uniform(x0,x1));b=int(rng.uniform(y0,y1))
  if edge[b,a]>110 and rng.random()<.932:continue
  rr=max(1,min(6,int(rng.exponential(1.45))))
  cv.circle(spot,(a,b),rr,int(min(143,rng.uniform(20,79)*(1+outer[b,a]))),-1,cv.LINE_AA)
 speck=blur(spot.astype('f'),2.0)*.71+blur(spot.astype('f'),.61)*.21
 pal=im.astype('f')*[.76,.898,.977]-(outer[...,None]+rngp[...,None]*.38)*[31,27,20]-speck[...,None]*[.91,.93,.62]
 return u8(im*(1-paper[...,None])+pal*paper[...,None])
def put(im,quad,q=1,opacity=.945,width=.0,soft=.55):
 x,y,w,h=cv.boundingRect(np.float32(quad));x=max(0,x);y=max(0,y);h=min(h+2,im.shape[0]-y);w=min(w+2,im.shape[1]-x)
 if w<=0 or h<=0:return im
 a=art(q)
 if width>=1 and q>0:
  b=files()[1]
  more=cv.dilate(cv.min(a,b),cv.getStructuringElement(cv.MORPH_ELLIPSE,(7,7)))
  a=cv.max(a,cv.convertScaleAbs(more,alpha=.81))
 if width:
  a=cv.dilate(a,cv.getStructuringElement(cv.MORPH_ELLIPSE,(2*int(width)+1,2*int(width)+1)))
 f=min(1.,max(.095,w*1.77/a.shape[1]))
 if f<1:a=cv.resize(a,None,fx=f,fy=f,interpolation=cv.INTER_AREA)
 m=cv.getPerspectiveTransform(np.float32([[0,0],[a.shape[1],0],[a.shape[1],a.shape[0]],[0,a.shape[0]]]),np.float32(quad)-np.float32([x,y]))
 l=cv.warpPerspective(a,m,(w,h),flags=cv.INTER_LINEAR)
 if soft:l=blur(l,soft)
 a=l.astype('f')*opacity/255.
 im[y:y+h,x:x+w]=u8(im[y:y+h,x:x+w].astype('f')*(1-a[:,:,None]*[.88,.882,.894]))
 return im
def papers():
 base=resize(cv.imread('img/practical.png'),2048,1152)
 bounds=(274,133,1777,996)
 aged=patina(base,bounds)
 for k,b in enumerate([base,aged]):
  cv.imwrite(f'paper{k}.png',b)
  page=b.copy()
  put(page,[[424,290],[1624,290],[1624,869],[424,869]],1,1.,soft=.28)
  cv.imwrite(str(dest/('01B-泛黄手稿.png' if k else '01A-工坊手稿.png')),page)
  cv.imwrite('old.png' if k else 'new.png',page)
if __name__=='__main__':
 graphite();papers()
