"""A two-sided match shot showing the grip behind the synchronized star tips."""
import os
import cv2 as cv,numpy as np
from pathlib import Path
from post import T,lay,scale_alpha,box,blur,paste,shade,eshadow,lens,resize,u8
from functools import lru_cache
import track
cv.setNumThreads(1)
def pin(m):
 scale=.837
 origin=np.float32([449,878])-np.float32(m['cake'])*scale
 return origin,scale
def project(m,label='noz'):
 o,k=pin(m)
 return o+np.float32(m[label])*k
def plate(a,i,L=False):
 render='flowmatch' if L else 'wristmatch'
 b,m=lay(render,i)
 o,r=pin(m)
 # Cropped to the same worktop on both sides, the shadow follows the depth of the tip.
 light=.096 if L else .137
 f=scale_alpha(b,r,.32)
 sh=cv.warpAffine(f[:,:,3],np.float32([[1,0,o[0]+5],[0,1,o[1]+5]]),a.shape[1::-1])
 region=np.float32([(0,836),(44,787),(240,765),(540,766),(755,784),(832,804),(832,855),(0,851)])
 sh=cv.bitwise_and(sh,box(a,region,255,5.))
 shade(a,blur(sh,7.),(.89,.92,.96),light*2.4)
 shade(a,blur(sh,2.),(.92,.93,.96),light*1.57)
 if L:paste(a,f,*o,level=(.689,.76,1.019),add=(4,3,2))
 else:paste(a,f,*o,level=(.888,.906,.969),add=(6,6,6))
 return a
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d
from timeline import finish,join
@lru_cache(maxsize=1)
def tips():
 px=np.float32([345,345,339,337,338,339,346,350,357,360.5,366,368,375,378.5,386,390,395,398,403,408,411,416,417,422,424,428,429.5,434,436,440,442,445.5,448,451,453,456,457.5,461,462,464,464.5,466,468.5,472,474,474,478,480,479,478,478,480,482,478])
 py=np.float32([788,788,787,787,786,786,786,786,786,787,787,788,788,788,788,787,787,787,787,787,787,787,787,787,787,787,787,787,787,787,787,787,787,787,787,787,787,788,787,787,787,787,786,786,782,768,751,747,749,755,767,770,777,785])
 t=PchipInterpolator([60,69,77,87,98,107,109,113,119],[7,12,16,22,35,43,45,47,53])
 return np.round(t(np.arange(60,120))).astype(int),np.array([gaussian_filter1d(px,.91),py]).T
@lru_cache(maxsize=1)
def clear():
 v=cv.imread('tracks/clear.png')
 # With both arms raised, the deep velvet of her sleeve is exposed under her elbow.
 y,x=np.mgrid[:941,:836]
 new=(np.clip((y-664)/22.,0.,1.)*np.clip((x-406)/59.,0.,1.)*np.clip((674-x)/29.,0.,1.)*np.clip((765.5+(x-440)**2/5580.-y)/6.,0.,1.)).astype('f')
 cloth=v[619+(y%126),89+(x%158)].copy()
 return cv.blendLinear(cloth,v,new,1.-new)
def over(a,b,alpha):
 return cv.blendLinear(a,b,alpha,1.-alpha)
def transformed(a,x,y):
 return cv.warpAffine(a,np.float32([[1.,0.,x],[0.,1.,y]]),a.shape[1::-1],flags=cv.INTER_CUBIC,borderMode=cv.BORDER_REPLICATE)
def hand(i):
 seq,cent=tips()
 f=seq[i-60]
 p=cent[f]
 q=project(lay('flowmatch',i)[1])
 x,y=q-p+np.float32([2.,6.])
 a=track.get('19still',int(f))
 m=cv.imread('tracks/hands/%02d.png'%f,0).astype('f')/255.
 yr,xr=np.ogrid[:941,:836]
 # Restore the narrow strip of apron and clothing the lifted hand uncover.
 base=clear()
 v=blur(cv.dilate(m,np.ones((12,12),'uint8')),2.1)
 v=np.maximum(v,np.clip((yr-698.)/36.,0,1).astype('f'))
 # A contiguous rear rim on the actual foreground cake. The arm is behind it.
 base=base.copy()
 rim=track.get('19still',47)
 edge=763.2+.000257*(xr-400.)**2
 cake=(np.clip((yr-edge)/1.7,0.,1.) * np.clip((xr-98.)/62,0,1)*np.clip((764.-xr)/50.,0.,1.)).astype('f')
 change=(np.clip((xr-342.)/90.,0.,1.)*np.clip((723.-xr)/30.,0.,1.)*np.clip((yr-687.)/54.,0.,1.)).astype('f')
 cloth=base[619+np.mod(yr+51,127),109+np.mod(xr,143)]
 base=over(rim,over(cloth.copy(),base,change),cake)
 base[804:]=rim[804:]
 bg=over(base,a,v)
 # Forearm pivots around the grip. Translation of the hand is measured at the steel lip.
 anchor=(float(p[0]+29.),float(p[1]-121.))
 angle=max(-12.5,float(y)*.267)
 rotation=cv.getRotationMatrix2D(anchor,angle,1.)
 rotation[:,2]+=np.array([x,y])
 # Turn-under on the forearm and cuff, formerly occluded by the back rim.
 under=np.where(m[742,480:732]>.36)[0]
 last=480+np.max(under)
 edge=480+np.min(under)
 # Continuation of the sleeve hidden behind the cake in the plate.
 surf=757+(xr-407.)**2/6000.
 fall=yr-surf
 lm=np.clip((xr-anchor[0]+12.)/27.,0.,1.)*np.clip((yr-520.)/68.,0.,1.)
 alpha=m*lm.astype('f')
 width=np.clip((last-xr-np.maximum(0,fall)*.28-1.)/4.,0.,1.)
 outside=edge+12.+np.maximum(0,fall)*.66
 alphaEx=width*np.clip((xr-outside)/5.,0.,1.)*np.clip((45.-fall)/7.,0.,1.)
 qext=np.clip(fall*.45,0,1).astype('f')
 alpha=alpha*(1.-qext)+alphaEx.astype('f')*qext
 # Blend the still-occluded fabric texture behind the cake.
 ys=(np.minimum(yr,2*surf-yr)).astype('f')
 xs=(xr-np.maximum(0,fall)*.68).astype('f')
 extend=cv.remap(a,xs,ys,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
 extend=u8(extend*(1.-np.clip((fall+6.)/47.,0.,1.)*.206)[:,:,None])
 b=cv.warpAffine(extend,rotation,(836,941),flags=cv.INTER_CUBIC,borderMode=cv.BORDER_REPLICATE)
 sleeve=cv.warpAffine(alpha,rotation,(836,941),flags=cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
 sleeve*=np.clip((764.+.000249*(xr-400.)**2-yr)/2.5,0.,1.).astype('f')
 # Faded edge below the cuff, a little contact shadow in the folds.
 bg=over(b,bg,sleeve)
 main=1.-np.clip((xr-anchor[0]-.05*(yr-anchor[1])-6.)/38.,0.,1.)*np.clip((yr-464.)/87.,0.,1.)
 main*=1.-np.clip((xr-p[0]-23.)/11.,0.,1.)*np.clip((yr-p[1]+53.)/14.,0.,1.)
 mask=transformed(m*main.astype('f'),x,y).clip(0.,1.)
 obj=transformed(a,x,y)
 bg=over(obj,bg,mask)
 # The shadow of the cone must track its height above the cake.
 eshadow(bg,(q[0]-12,790.),(36,7),.21*max(0.,min(1.,(q[1]-757.)/21.)),5.)
 noz_bg=bg.copy()
 plate(bg,i,True)
 # The frosting rises behind the shoulder of the steel lip.
 dx=xr-q[0];dy=yr-q[1]
 if 61<i<104:
  trim=(np.clip((dx-10.)/4.,0.,1.)*np.clip((9.-dy)/3.,0.,1.)*np.clip((dy+18.)/3.,0.,1.)*np.clip((29.-dx)/7.,0.,1.)).astype('f')
  bg=over(noz_bg,bg,trim)
 # The near edge of the polished tip is in front of the newly formed frosting.
 dx=xr-q[0];dy=yr-q[1]
 mix=np.clip((38.-np.abs(dx))/4.,0.,1.)*np.clip((dy+26.)/4.,0.,1.)*np.clip((7.5-dy-.22*dx)/1.3,0.,1.)
 return over(obj,bg,(mask*mix).astype('f'))
def shot(i):
 left=hand(i)
 right=plate(track.get('09glance',i-60),i)
 im=join(resize(left,1024,1152),resize(right,1024,1152),.7)
 return finish(lens(im,.106,.71),i+240)
def export():
 from mux import Write,sequence
 paths=T/'制作'/'人物近景'
 paths.mkdir(exist_ok=True)
 both=Write(paths/'第二枚-同步收腕.mp4',2048,1152,12.5,2.5,14)
 L=Write(paths/'工坊-握袋.mp4',1024,1152,None,2.5,14)
 R=Write(paths/'住宅-机械腕.mp4',1024,1152,None,2.5,14)
 for i,a in enumerate(sequence(shot,range(60,120),workers=3)):
  both.add(a);L.add(a[:,:1024]);R.add(a[:,1024:])
  if os.getenv("TYB_PREVIEW"):
   d=Path("test/dual");d.mkdir(parents=True,exist_ok=True)
   cv.imwrite(str(d/('lr%03d.jpg'%(i+60))),resize(a,1264,711),[1,95])
   cv.imwrite(str(d/('tip%03d.jpg'%(i+60))),a[615:1051,154:897],[1,96])
 for w in [both,L,R]:w.close()
if __name__=='__main__':
 import os
 export()
