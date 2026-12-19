"""Tablet display plates. Coordinates in a 1280 x 748 screen."""
from PIL import Image, ImageDraw, ImageFont,ImageFilter
import numpy as np
import math,os,cv2 as cv
import functools
from pathlib import Path
import arc
import sketch
W,H=1280,748
T=Path(os.environ['T'])
fontdir='/usr/share/fonts/opentype/noto/'
def face(sz,name='Sans',weight='Medium'):
 return ImageFont.truetype(fontdir+'Noto'+name+'CJK-'+weight+'.ttc',sz,index=2)
@functools.lru_cache(maxsize=32)
def frame(n=4,confirm=0,icons=False,state=2):
 # Direct manipulation of a single overhead preview, as few controls as possible.
 warm=(247,246,243)
 ink=(39,59,58);green=(30,88,83);flour=(244,233,234)
 rose=(180,80,103);pale=(237,237,233);silver=(137,143,136)
 image=Image.new('RGB',(W,H),(235,234,228))
 d=ImageDraw.Draw(image)
 def softellipse(box,color,sd):
  bg=Image.new('RGBA',(W,H),(0,0,0,0))
  ImageDraw.Draw(bg).ellipse(box,fill=color)
  image.paste(bg.filter(ImageFilter.GaussianBlur(sd)),(0,0),bg.filter(ImageFilter.GaussianBlur(sd)))
 def icon(x,y,r,angle,filled=True,outlinecolor=rose):
  v=arc.outline(2);v-=np.array([0.,56.])
  rot=np.array([[math.cos(angle),-math.sin(angle)],[math.sin(angle),math.cos(angle)]])
  a=(v@rot.T*[1,-1]*r/11.2)+[x,y]
  if filled:d.polygon([tuple(p) for p in a],fill=outlinecolor)
  else:
   l=a[0]
   for p in a[1:]:
    if np.linalg.norm(l-p)>17:
     q=l+(p-l)*.56
     d.line([tuple(l),tuple(q)],fill=outlinecolor,width=4)
     l=p
 def check(x,y,color,width=5,size=1.):
  d.line([(x-13*size,y),(x-3*size,y+9*size),(x+15*size,y-11*size)],color,width=width,joint='curve')
 cx,cy=420,385
 if icons:cx=508;cy=388
 radius=314 if not icons else 341
 b=radius
 softellipse((cx-b-9,cy-b+3,cx+b+31,cy+b+46),(64,50,31,56),23)
 d.ellipse((cx-b-7,cy-b-7,cx+b+7,cy+b+7),fill=(252,252,249),outline=(249,248,246),width=3)
 b=b*.916
 softellipse((cx-b-3,cy-b+5,cx+b+11,cy+b+18),(113,92,71,47),10)
 d.ellipse((cx-b,cy-b,cx+b,cy+b),fill=(255,250,244),outline=(244,237,227),width=3)
 # The original mesh supplies the exact cool-pink preview and highlights.
 for k in range(5):
  if k<n:continue
  a=arc.outline(k)
  q=a*[b/75.,-b/75.]+[cx,cy]
  length=np.cumsum(np.r_[0,np.linalg.norm(np.diff(q,axis=0),axis=1)])
  for z in np.arange(0,length[-1],15):
   v=q[(length>=z)&(length<z+9)]
   if len(v)>1:d.line([tuple(p) for p in v],fill=(163,118,126) if k==4 and state>=2 else (204,179,177),width=4,joint='curve')
 if n>0:
  raw=Image.open('render/uishell/%04d.png'%n).convert('RGBA')
  sz=round(2*b*.164/.15)
  raw=raw.resize((sz,sz),Image.Resampling.LANCZOS)
  m=raw.getchannel('A')
  a=np.asarray(raw)[:,:,:3].astype('f')
  a=sketch.u8(a*[1.,.89,.93])
  x0,y0=round(cx-sz/2),round(cy-sz/2)
  image.paste((138,99,81),(x0+3,y0+5,x0+3+sz,y0+5+sz),m.filter(ImageFilter.GaussianBlur(7)).point(lambda v:v*.43))
  image.paste(Image.fromarray(a),(x0,y0),m)
 if not icons:
  d.text((823,89),'花边',font=face(41,'Sans','Medium'),fill=ink)
  for idx,txt in enumerate(['贝壳花','弧形排列']):
   x=815;y=191+idx*139
   selected=state>=idx+1
   d.rounded_rectangle((x,y,x+380,y+114),36,fill=(255,253,251) if selected else (243,242,238),outline=(194,204,200) if not selected else green,width=3 if selected else 2)
   if idx==0:
    icon(x+58,y+55,26,-.65,True,rose)
    for k in (-1,0,1):
     v=arc.axis(2,np.linspace(.03,.91,25),k*.48)-[0,56]
     a=v@np.array([[.796,.605],[-.605,.796]])*26/11.2+[x+58,y+55]
     d.line([tuple(p)for p in a],(254,220,225),width=2)
   else:
    v=np.linspace(-1.06,1.06,5)
    for a in v:d.ellipse((x+58+32*math.sin(a)-6,y+77-32*math.cos(a)-6,x+58+32*math.sin(a)+6,y+77-32*math.cos(a)+6),fill=rose)
   d.text((x+111,y+53),txt,anchor='lm',font=face(41),fill=ink)
   if selected:
    d.ellipse([x+300,y+35,x+346,y+81],fill=green)
    check(x+323,y+58,'white',4,.73)
  d.line((826,493,1185,493),fill=(213,213,205),width=2)
  x=815;y=554
  d.rounded_rectangle((x,y,x+380,y+119),59,fill=(21,73,67) if confirm else (green if n==5 else (185,193,186)))
  if confirm:
   check(x+190,613,'white',10,2.15)
  else:d.text((x+190,609),'确认构图',font=face(44),fill=(255,255,252),anchor='mm')
 else:
  # Title-free covers retain only the two selected graphics and the check.
  d.rounded_rectangle((948,113,1162,458),73,fill=(252,251,247))
  icon(1051,195,44,-.58,True,rose)
  for k in (-1,0,1):
   v=arc.axis(2,np.linspace(.05,.94,24),k*.48)-[0,56]
   a=v@np.array([[.837,.548],[-.548,.837]])*44/11.2+[1051,195]
   d.line([tuple(p) for p in a],(255,226,232),width=4)
  d.line((978,281,1125,281),fill=(210,204,199),width=3)
  for a in np.linspace(-1.16,1.16,5):
   x=1052+67*np.sin(a);y=414-67*np.cos(a);d.ellipse((x-12,y-12,x+12,y+12),fill=rose)
  d.ellipse((984,522,1125,663),fill=green if confirm else (184,192,185))
  check(1054,592,'white',10,2.17)
 return np.asarray(image)[:,:,::-1].copy()
def place(bg,ui,quad,mask=None):
 x,y,w,h=cv.boundingRect(np.float32(quad));x=max(0,x);y=max(0,y);h=min(h+2,bg.shape[0]-y);w=min(w+2,bg.shape[1]-x)
 v=np.float32(quad)-np.float32([x,y])
 m=cv.getPerspectiveTransform(np.float32([[0,0],[W,0],[W,H],[0,H]]),v)
 q=cv.warpPerspective(ui,m,(w,h),flags=cv.INTER_LANCZOS4,borderMode=cv.BORDER_REPLICATE)
 box=bg[y:y+h,x:x+w];shadow=box.astype('f')
 b=Image.new('L',(W,H));ImageDraw.Draw(b).rounded_rectangle((0,0,W-1,H-1),18,fill=255)
 mat=cv.warpPerspective(np.asarray(b),m,(w,h))
 if mask is not None:mat=cv.min(mat,mask[y:y+h,x:x+w])
 f=sketch.blur(mat,.47).astype('f')[:,:,None]/255
 # A little window reflection, warm LCD and neutral gloss.
 yy,xx=np.ogrid[:h,:w]
 a=(np.exp(-((xx+.46*yy-w*.15)/(w*.26))**2)*.06)[:,:,None]
 q=(q.astype('f')*[.80,.82,.83]+8.)+shadow*.06
 q=q*(1.-a)+a*[243,248,254]
 bg[y:y+h,x:x+w]=sketch.u8(shadow+(q-shadow)*f)
 return m
if __name__=='__main__':
 d=T/'制作'/'平板界面';d.mkdir(exist_ok=True)
 for i,(n,st,cf) in enumerate([(0,1,0),(4,2,0),(5,2,0),(5,2,1)]):
  p=frame(n,cf,False,st);cv.imwrite(str(d/(str(i+1)+'-'+['贝壳花','弧形排列','第五枚','确认构图'][i]+'.png')),p)
  cv.imwrite('ui'+str(i)+'.jpg',p)
 cv.imwrite('uiCover.jpg',frame(4,0,True))
 im=cv.imread('img/tabfull.png');print(im.shape)
 for pos in [i for i in range(100,im.shape[0],100)]:
  cv.line(im,(0,pos),(im.shape[1],pos),(255,128,30))
  cv.line(im,(pos,0),(pos,im.shape[0]),(255,128,30))
  cv.putText(im,str(pos),(pos,600),0,.7,(0,255,255),2);cv.putText(im,str(pos),(150,pos),0,.7,(0,255,255),2)
 cv.imwrite('tabgrid.jpg',im)
