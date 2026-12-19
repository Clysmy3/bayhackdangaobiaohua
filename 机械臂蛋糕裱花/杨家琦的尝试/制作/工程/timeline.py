"""24fps offline compositing for the D17 dual timeline. All video coordinates in output pixels."""
import os,sys
from pathlib import Path
import math
from functools import lru_cache
import cv2 as cv,numpy as np
from PIL import Image, ImageDraw, ImageFont
import post,interface,arc,sketch
from post import T,D,raw,pic,lay,grade,resize,blur,u8,box,shade,paste,place,lens
from arc import ease
from interface import face
from time import monotonic
from scipy.ndimage import gaussian_filter1d as gs
U=2048;H=1152;HW=1024;fps=24
cv.setNumThreads(1)
def mix(a,b,t):
 if t<=0:return a.copy()
 if t>=1:return b.copy()
 return cv.addWeighted(a,1-t,b,t,0)
def join(l,r,line=0):
 im=np.hstack([l,r])
 if line>0:im[:,1023:1025]=mix(im[:,1023:1025],np.full_like(im[:,1023:1025],(171,197,216)),line*.67)
 return im
def source(name,i):
 p=f'vid/{name}/{int(i):03d}.jpg'
 if not Path(p).is_file():raise FileNotFoundError(p)
 return cv.imread(p)
def crop(im,w,h,x,y,scale,flag=cv.INTER_CUBIC,border=cv.BORDER_REFLECT_101):
 return cv.warpAffine(im,np.float32([[scale,0,w*.5-x*scale],[0,scale,h*.5-y*scale]]),(w,h),flags=flag,borderMode=border)
@lru_cache(maxsize=20)
def bokeh(name,w,h,x,y,rad):
 im=cv.resize(raw(name),(w,h),interpolation=cv.INTER_CUBIC)
 k=np.zeros((2*rad+1,2*rad+1),'f');cv.circle(k,(rad,rad),rad,1.,-1)
 im=cv.filter2D(im,-1,k/k.sum())
 return im[y:y+H,x:x+HW].copy()
@lru_cache(maxsize=8)
def macback(L,k):
 if L:
  a=bokeh('openL',1700,1914,[673,565,649,575][k],[180,76,124,158][k],41)
  a=grade(a,(.76,.79,.78),(1,1,2))
  # Candle reflection and circles of confusion, outside the plane of focus.
  buf=np.zeros_like(a)
  for x,y,r,c in [(864,342,47,(51,149,239)),(796,560,24,(35,102,148)),(824,668,61,(7,25,58)),(1012,274,64,(17,39,82)),(657,569,31,(10,29,47)),(957,575,32,(22,79,135)),(652,179,12,(32,56,96))]:
   cv.circle(buf,(x+[-17,31,3,-41][k],y+[9,-42,11,25][k]),r,c,-1,cv.LINE_AA)
  return a,blur(buf,7)
 else:
  a=bokeh('hero',2440,1373,[366,388,321,264][k],[93,5,53,97][k],51)
  a=grade(a,(.99,.96,.93),(0,2,5))
  return a,None
def macro(i,L):
 k=min(3,max(i//60,0))
 name='left' if L else 'right'
 path=f'render/{name}/{i:04d}.png'
 v=cv.imread(path,-1)
 h,w=v.shape[:2]
 plate=resize(v,HW,H)
 bg,glints=macback(L,k)
 if L:bg=cv.addWeighted(bg,1.,glints,.70+.07*np.sin(.139*i)+.035*np.sin(.424*i),0.)
 else:bg=bg.copy()
 paste(bg,plate,0,0)
 if L:
  return grade(bg,(.97,1.008,1.045),(-1.,0.,1.))
 return bg
@lru_cache(maxsize=1)
def leftpaper():
 p=cv.imread('paper0.png')[164:943,318:1421].copy()
 p=grade(p,(.852,.913,.964))
 # The manuscript is registered to cake coordinates at 21.05 px/mm.
 p=cv.copyMakeBorder(p,371,1440,1375,1375,cv.BORDER_REFLECT101)
 # centre (2000,1400) in the paper.
 px=15
 W=p.shape[1];x=W//2;y=1460
 y1=round(y-73.55*px);y2=round(y-17.55*px)
 sketch.put(p,[[x-58*px,y1],[x+58*px,y1],[x+58*px,y2],[x-58*px,y2]],1,1.,0,.19)
 return p,x,y,px
@lru_cache(maxsize=1)
def top():
 return cv.imread('render/beauty/0005.png')
def overhead(i):
 # The first three seconds are framed for the last bead. A matching pullback
 # makes room for the plate and the old page. Both cameras share world scales.
 z0=1.410-1.001*ease(i,67,141)
 # width in mm when fully open 379 and brightest shot is same projected diameter
 z=z0*13.18 if i<0 else (16.08-10.676*ease(i,74,141))
 center=45.9*(1.-ease(i,74,141))
 right=resize(cv.imread('render/overhead/%04d.png'%i),U,H)
 if i>=107:return right
 a,x,y,pix=leftpaper()
 left=crop(a,HW,H,x-512.*pix/z,y-center*pix,z/pix)
 cross=ease(i,81,106)
 right[:,:HW]=mix(left,right[:,:HW],cross)
 if cross<1:
  b=right[:,HW-1:HW+1];b[:]=mix(b,np.full_like(b,(216,230,243)),.8*(1-cross))
 return right
@lru_cache(maxsize=3)
def _vign(w):
 y,x=np.mgrid[:H,:w].astype('f')
 d=((x-w*.5)/(w*.5))**2+((y-H*.48)/(H*.56))**2
 f=(1.-.087*(d*.76)**1.7)
 return cv.merge([f,f,f])
def finish(a,i):
 # Fine 35 mm luminance grain is regenerated, held still over deliberate freezes.
 rng=np.random.default_rng(1601+min(i,111) if 109<=i<120 else 1601+i)
 w=a.shape[1]
 field=rng.normal(0,1.47,(H,w)).astype('f')
 grain=field*.45+blur(field,.72)*1.25
 v=cv.multiply(a.astype('f'),_vign(w))
 v+=grain[:,:,None]
 return u8(v)
@lru_cache(maxsize=8)
def font_layer(typ):
 layer=Image.new('RGBA',(U,H),(0,0,0,0))
 d=ImageDraw.Draw(layer)
 if typ=='era':
  for x,txt in [(80,'18 世纪末  ·  手作工坊'),(1104,'未来  ·  家中')]:
   if x<1000:
    d.text((x+1,81),txt,font=face(38,'Serif','Medium'),fill=(21,14,10,120),anchor='lt')
    d.text((x,79),txt,font=face(38,'Serif','Medium'),fill=(255,246,221,245),anchor='lt')
   else:
    d.text((x,79),txt,font=face(38,'Serif','SemiBold'),fill=(34,48,47,238),anchor='lt')
 elif typ=='main':
  x,y=113,150
  for i,c in enumerate('同一笔'):
   d.text((x+i*128,y),c,font=face(108,'Serif','Medium'),fill=(255,249,237,252),anchor='lt')
 elif typ=='footer':
  d.text((119,309),'D17  莫比乌斯队  ·  未来家居裱花',font=face(28,'Sans','Regular'),fill=(254,243,225,242),anchor='lt')
 raw=np.asarray(layer)[:,:,[2,1,0,3]].copy()
 return raw
def titles(im,num):
 if num<56:
  opacity=ease(num,3,15)*(1.-ease(num,40,53))
  paste(im,font_layer('era'),0,0,strength=opacity)
 if num>=635:
  q=ease(num,636,659);r=ease(num,646,671)
  cola=im[:520,:940]
  y,x=np.ogrid[:520,:940];mask=np.clip((1.-(x/940.)**1.8)*(1.-(y/520.)**2),0,1)
  cola[:]=u8(cola*(1.-q*mask[:,:,None]*.4))
  paste(im,font_layer('main'),0,0,strength=q)
  paste(im,font_layer('footer'),0,0,strength=r)
 return im
def sample():
 for i in (0,18,42,53,87,133,174,226):
  im=finish(join(macro(i,True),macro(i,False),.8),i+240)
  cv.imwrite('sample/%03d.jpg'%(i+240),resize(im,1248,702),[1,95])
 for i in (0,34,62,78,83,90,96,103,112,128,143):
  im=finish(overhead(i),480+i)
  cv.imwrite('sample/%03d.jpg'%(480+i),resize(im,1248,702),[1,95])
 cv.imwrite('sample/704.jpg',titles(finish(post.hero(q=1,zoom=.04),704),704),[1,95])
 cv.imwrite('sample/013.jpg',titles(finish(post.opening(),13),13),[1,95])
if __name__=='__main__':
 Path('sample').mkdir(exist_ok=True);sample()
