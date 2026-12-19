import os,sys,numpy as np,cv2 as cv,math
from functools import lru_cache
from pathlib import Path
from timeline import *
from post import scale_alpha,paste,place
from sketch import progress,tofig
import sketch
from scipy.interpolate import PchipInterpolator
@lru_cache(maxsize=2)
def data(name):
 f=Path('tracks')/(name+'.npy')
 if f.is_file():return np.load(f)
def fingerpose(x,pen=False):
 b,g,r=cv.split(x.astype('f'));ch=np.max(x,axis=2)-np.min(x,axis=2)
 pix=(r+g+b)/3
 # Keep a little soft light wrap from the white practical surface.
 a=np.clip((ch.astype('f')-8.5)/16.,0,1)
 if pen:
  mask=((pix<152)&(np.arange(x.shape[0])[:,None]>510)).astype('uint8')
  mask[:,:10]=0
  cnt,lab,stats,_=cv.connectedComponentsWithStats(mask)
  z=np.where((stats[:,4]>600)&(stats[:,1]>0))[0]
  if len(z)==0:tip=[122.,757.]
  else:
   v=np.where(lab==z[np.argmin(stats[z,0])]);p=np.argmin(v[1]-v[0]*.6)
   tip=[v[1][p],v[0][p]]
  y,xg=np.ogrid[:a.shape[0],:a.shape[1]]
  # The pencil is naturally desaturated, include it if geometrically contiguous.
  dark=np.clip((153.-pix)/48.,0,1)
  a=np.maximum(a,dark)
 else:
  mask=((r-b>29)&(r>80)&(r>g+5)).astype('uint8')
  mask[:,:20]=0
  cnt,lab,stats,_=cv.connectedComponentsWithStats(mask)
  z=1+np.argmax(stats[1:,4]);v=np.where(lab==z);p=np.argmin(v[1]+v[0])
  tip=[v[1][p],v[0][p]]
  # The desaturated area beside the palm is a shadow cast on the white plate.
  # Derive the matte only from the changing hue and knit fibre.
  y,xg=np.ogrid[:a.shape[0],:a.shape[1]]
  cuff=np.clip((xg+y-1456.)/51.,0,1)*np.clip((xg-605)/27.,0,1)
  a=np.clip(((r-b)-13.5)/18.,0.,1)
  a=np.maximum(a,np.clip((r-b-6)/13.,0,1)*cuff)
 mask=(a>.55).astype('uint8')
 # Flood-fill interiors, retaining the shadow separately.
 clos=cv.morphologyEx(mask,cv.MORPH_CLOSE,np.ones((5,5),'uint8'))
 cnt,lab,st,_=cv.connectedComponentsWithStats(clos)
 sel=(lab==1+np.argmax(st[1:,4])).astype('uint8')
 regions,_=cv.findContours(sel,cv.RETR_EXTERNAL,cv.CHAIN_APPROX_NONE)
 cv.drawContours(sel,regions,-1,1,-1)
 ext=cv.dilate(sel,np.ones((7,7),'uint8'))
 inner=cv.erode(sel,np.ones((3,3),'uint8'))
 a=blur(np.maximum(inner,((.46*a+.54*sel)*ext)),.57)
 # Unpremultiply the neutral white that the diffusion plate was photographed on.
 aa=np.maximum(a[:,:,None],.14)
 c=(x.astype('f')-(1.-aa)*(228. if pen else 203.))/aa
 im=np.dstack([u8(c),u8(a*255)])
 if not pen:
  # Extend the ribbed cuff along the grain, below and right of the camera gate.
  w=im.shape[1];h=im.shape[0];sz=290
  yy,xx=np.mgrid[0:h+sz,0:w+sz].astype('f')
  depth=np.maximum(0,np.maximum((xx-w+1)*.88,yy-h+1.))
  path=np.abs((depth+22)%44-22)
  _x=xx-(depth+path)/.88
  _y=yy-depth-path
  im=cv.remap(im,_x,_y,cv.INTER_LINEAR,borderMode=cv.BORDER_CONSTANT)
 return im,np.float32(tip)
@lru_cache(maxsize=32)
def part(pen,num):
 name='03pen' if pen else '04touch'
 coords=data(name)
 if coords is not None:
  fr=source(name,min(num,len(coords)-1))
  im=resize(fr,833 if pen else 831,941)
  rgba,tip=fingerpose(im,pen)
  tip=coords[min(num,len(coords)-1)].copy()
 else:
  im=raw('pen' if pen else 'finger')
  rgba,tip=fingerpose(im,pen)
  tip=np.float32([122,757] if pen else [109,310])
 return rgba,tip
def measure(name):
 pts=[];pen=name=='03pen';Path('tracks').mkdir(exist_ok=True)
 for f in sorted(Path('vid',name).glob('???.jpg')):
  im=resize(cv.imread(str(f)),833 if pen else 831,941)
  p=fingerpose(im,pen=pen)[1];pts.append(p)
 if len(pts):
  pts=np.vstack(pts)
  from scipy.ndimage import median_filter
  best=median_filter(pts,(3,1))
  ok=np.linalg.norm(pts-best,axis=1)<9.
  print(name,len(pts),'bad',np.where(~ok)[0],pts.min(0),pts.max(0),pts[::6])
  pts[~ok]=best[~ok]
  np.save('tracks/'+name,gs(pts,.498,axis=0))
def practical(im,pen,frame,xy,scale=1.,lift=0.,old=False):
 partim,tip=part(pen,int(frame))
 h,w=im.shape[:2]
 x,y=np.float32(xy)-tip*scale
 f=scale_alpha(partim,scale,sigma=.43+1.06*lift)
 offset=np.array([8.+lift*23.,8.+lift*30.]) if pen else np.array([3+10*lift,4+18*lift])
 # Cast a soft shadow away from the window. The background at contact stays visible.
 mask=cv.warpAffine(f[:,:,3],np.float32([[.333,0,(x+offset[0])/3],[0,.333,(y+offset[1])/3]]),(w//3,h//3),flags=cv.INTER_LINEAR)
 alpha=cv.resize(blur(mask,((3.8 if pen else 3.3)+(15 if pen else 11)*lift)/3),(w,h))
 shade(im,alpha,(.88,.90,1.),.40-.145*lift)
 if pen:
  post.eshadow(im,(int(xy[0]+7),int(xy[1]+2)),(12,3),.4*(1.-lift),3.,-14)
  post.eshadow(im,(int(xy[0]+75),int(xy[1]-28)),(91,9),.22*(1.-lift),9.,-24)
  paste(im,f,x,y,level=(.69,.819,.946),add=(.5,1.,2.))
 else:
  post.eshadow(im,(int(xy[0]+27),int(xy[1]+35)),(44,28),.34*(1.-lift),10.,29)
  paste(im,f,x,y,level=(.919,.94,.951),add=(2.,4.,4.))
 return im
@lru_cache(maxsize=2)
def scene(left=True):
 m=cv.imread('paper0.png' if left else 'paper1.png')
 # Match the same physical drawing in each era. No artwork baked into the prop.
 im=resize(m[110:1011,248:1802],944,547)
 if left:
  # Use two actual board strips surrounding the plate, with no reflected pages.
  b=crop(m,1024,H,1024,565,.607,border=cv.BORDER_REPLICATE)
  for k in range(2):
   # Only take the unoccluded upper/lower part of the original dark timber.
   src=m[:106,22:1693] if k==0 else m[1061:1152,407:2012]
   strip=m[1062:1152,17:1482][::-1,::-1] if k==0 else m[:105,500:2040][::-1,::-1]
   panel=resize(src,1024,176)
   pad=resize(strip,1024,145)
   if k==1:panel=panel[::-1].copy()
   edge=np.linspace(0,1,53,dtype='f')[:,None,None]
   patch=np.vstack([pad[:-53],u8(pad[-53:]*(1-edge)+panel[:53]*edge),panel[53:]])
   target=b if k==0 else b[::-1]
   a=(1-np.clip((np.arange(len(patch))-223.)/(len(patch)-223),0.,1.))[:,None,None]
   target[:len(patch)]=u8(target[:len(patch)]*(1-a)+a*patch)
  b=grade(b,(.79,.883,1.),(.0,1,2))
  y,x=np.mgrid[:H,:1024]
  hot=np.clip(1-.24*((x-641.)/801)**2-.24*((y-230.)/996)**2,.52,1.01)
  b=u8(b.astype('f')*hot[:,:,None])
  # A subdued pool of lamplight near the upper right corner.
  g=np.exp(-(((x-930)/235.)**2+((y-30)/182.)**2)*.68)
  b=u8(b.astype('f')+g[:,:,None]*[2.2,10.1,22.6])
 else:
  b=resize(raw('album'),1024,H)
  # Match the fold, deckle and wear of the original drawing as one single prop.
  tex=m[136:995,278:1773]
  x,y,w,h=70,307,892,534
  b0=b.copy();p=resize(tex,w,h);l=b0[y:y+h,x:x+w].astype('f')
  b0[y:y+h,x:x+w]=u8(p.astype('f')*(.84+.19*l/243)+2.)
  mat=box(b,[(x+3,y+5),(x+w-5,y+1),(x+w-3,y+h-4),(x+2,y+h-1)],255,3.5).astype('f')/255.
  b=cv.blendLinear(b0,b,mat,1.-mat)
 return b
q0=np.float32([151,403]);size=np.float32([722,348.5]);pageq=np.float32([q0,q0+[722,0],q0+size,q0+[0,348.5]])
def manuscript(i,left=True):
 # i=0...65. The point and the reveal travel on the same arc-length parameter.
 i=int(min(i,57))
 im=scene(left).copy()
 if left:
  a=np.clip((i-1)/40.,0.,1.)
  q=a*.57+ease(a,0,1)*.43
  pos=q0+size*tofig(progress(q)[-1])
  sketch.put(im,pageq,q,1.06,.5,.39)
  lift=ease(i,41,55)
  pos+=np.array([50.,-100.])*lift
  practical(im,True,min(52,i),pos,.879,lift)
 else:
  sketch.put(im,pageq,1.,1.04,1,.41)
  # Eye follows the last shell and stops just below the empty linework.
  v=ease(i,-1,34)
  xy=np.float32([442,674])*(1-v)+np.float32([789,740])*v
  xy[1]+=np.sin(v*np.pi)*-102+11*ease(i,33,42)
  lift=1.-ease(i,10,29)+.18*ease(i,40,52)
  # Follow one slow extension of the index finger. Keep the nail at rest on
  # the paper for the hold. The source contains a series of taps for a tablet.
  choice=round(float(np.interp(i,[0,12,20,32,41,57],[47,48,50,54,57,60])))
  practical(im,False,choice,xy,.826,lift)
 return im
def screen(i):
 # i measured in movie frames. Primarily 148 to 215.
 m=raw('tabfull').copy()
 c=int(i>=139)+int(i>=153)
 if i<153:n=0
 else:n=min(4,1+int((i-153)/3))
 if i>=180:n=5
 confirm=i>=201
 u=interface.frame(n,int(confirm),False,c).copy()
 if i>=159 and i<181:
  f=math.sin(np.pi*(i-159)/22)**2
  layer=u.copy()
  cv.circle(layer,(575,243),59,(185,199,239),-1,cv.LINE_AA)
  u=mix(u,layer,f*.31)
 if i>=175 and i<193 or 198<=i<216:
  a=(i-180.) if i<194 else (i-201.)
  if a>0:
   x,y=(575,243) if i<194 else (1000,610)
   layer=u.copy();cv.circle(layer,(x,y),int(20+a*5), (204,196,128) if i>=194 else (124,86,154), 4,cv.LINE_AA)
   u=mix(u,layer,max(0.,1.-a*.079))
 interface.place(m,u,post.fulltab)
 h,w=m.shape[:2]
 z=1.123
 base=crop(m,1024,H,w/2,654,z)
 # 180..192: she watches the filled shell before confirming the composition.
 ts=[127,133,139,145,153,158,165,174,180,184,189,196,201,206,210]
 points=np.float32([[1472,228],[1188,211],[1036,234],[1101,300],[1042,374],[1073,350],[923,316],[633,310],[576,232],[876,437],[1214,641],[1177,676],[1004,601],[1191,654],[1446,765]])
 x,y=PchipInterpolator(ts,points)(i)
 mapping=cv.getPerspectiveTransform(np.float32([[0,0],[1280,0],[1280,748],[0,748]]),post.fulltab)
 xy=cv.perspectiveTransform(np.array([[[x,y]]],dtype='f'),mapping)[0,0]
 pos=(xy-[w/2,654])*z+[512,576]
 lift=min(1.,min(abs(i-139)/4.2,abs(i-153)/5.,abs(i-180)/5.,abs(i-201)/6.))
 pos-=np.float32([4,6])+np.float32([1,7])*lift
 cycle=round(float(np.interp(i,[132,139,145,153,158,166,175,180,185,192,201,208],[0,5,11,17,22,25,37,41,46,49,55,60])))
 return practical(base,False,cycle,pos,.877+.022*lift,lift)
if __name__=='__main__':
 for i in [0,9,17,26,33,42,50,57]:
  im=join(manuscript(i),manuscript(i,False),.6)
  cv.imwrite('sample/g%02d.jpg'%i,resize(im,1216,684),[1,95])
 for i in [132,139,145,153,163,171,180,184,188,192,195,198,201,206,209]:
  cv.imwrite('sample/t%03d.jpg'%i,screen(i),[1,96])
