"""Assemble the 24 fps split film, independently export the text-free left and right plates.
Frames are zero-based and all output ranges are exclusive at the right edge.
"""
from pathlib import Path
from functools import lru_cache
import os,sys,json,cv2 as cv,numpy as np
from timeline import *
import track,gestures,product
from mux import Write,sequence,middle,MEDIA,A
import subprocess as sp
import av
cv.setNumThreads(1)
SPLIT=T/'制作'/'分轨'
SPLIT.mkdir(parents=True,exist_ok=True)
F=T/'同一笔.mp4'
P=T/'同一笔-分享版.mp4'
@lru_cache(maxsize=32)
def count(name):return track.frames(name)
def idx(name,i,a,b,j=0,k=None):
 if k is None:k=count(name)-1
 return round(j+(k-j)*float(np.clip((i-a)/float(b-a),0.,1.)))
def read(name,i,full=False):
 return track.view(name,int(i),(1672,941) if full else (836,941))
def wide(im):return resize(im,HW,H)
def letter(im,j):
 if j<12:return im
 # The cover occludes the paper. Its spine and the nearest paper corner do not
 # move together until the old leaf turns. Track the drawing in page coordinates.
 quad=track.load('01album_paper')[j]
 a=post.recordR(im,1.,1,quad)
 b,g,r=cv.split(im.astype('f'))
 early=np.clip((g-43.)/46.,0.,1.)*np.clip((r-b-21.)/20.,0.,1.)
 mat=np.clip((b-67.)/51.,0.,1.)*np.clip((r-117.)/59.,0.,1.)*np.clip((110.-(r-b))/30.,0.,1.)
 t=ease(j,23,34)
 v=np.float32(blur(early*(1.-t)+mat*t,.79)*ease(j,12,19))
 return cv.blendLinear(a,im,v,1.-v)
def opening(i,left):
 if left:
  j=idx('02draw',i,0,53)
  a=read('02draw',j)
  im=post.recordL(a,0)
 else:
  j=idx('01album',i,0,53)
  a=read('01album',j)
  im=post.rear(letter(a,j))
 return wide(im)
def first(i,left):
 if i<54:return opening(i,left)
 return gestures.manuscript(i-54,left)
def lift(i):
 # Match across the cuts on the downward motion of the fingers.
 if i<147:
  name='05set'
  j=idx(name,i,120,146,0,min(count(name)-1,36))
  a=post.recordL(read(name,j),1.)
 elif i<194:
  name='06raise'
  j=idx(name,i,147,193)
  a=post.cornerL(read(name,j))
 else:
  name='07position'
  j=round(float(np.interp(i,[193,201,215,226],[0,4,36,66])))
  a=post.cornerL(read(name,j))
 return wide(a)
def choice(i):
 if i<132:
  n='06tap'; j=idx(n,i,120,131,0,14)
  im=post.rear(post.cornerR(read(n,j)),'tap')
  aq=track.load('06tap_tab')
  quad=aq[j] if aq is not None else np.float32(post.tabq)
  # This screen is already in her eyeline. UI typesetting is done after generation.
  mod=im.copy()
  patch=interface.frame(0,0,False,0)
  interface.place(mod,patch,quad)
  b,g,r=cv.split(im.astype('f'));m=blur(((r-b<23)&(g>74)&(b>93)).astype('f'),.82)
  return wide(cv.blendLinear(mod,im,m,1.-m))
 if i<209:return gestures.screen(i)
 return product.angle(i-240)
def second(i,left):
 if i>=227:return macro(i-240,left)
 if left:return lift(i)
 else:return choice(i)
END='08paper'
def final(i):
 q=(i-624)/95.
 f=idx(END,i,624,719)
 im=read(END,f,True)
 pts=track.load(END+'_paper')
 if pts is None:raise RuntimeError('missing final page track')
 return post.hero(source=im,q=q,track=pts[f],zoom=.004+.032*ease(q,0,1))
def clean_main(i):
 if i<120:im=join(first(i,True),first(i,False),.7)
 elif i<240:im=join(second(i,True),second(i,False),.7)
 elif i<624:return middle(i)
 else:im=final(i)
 im=lens(im,.106,.71) if i<54 or 120<=i<227 or i>=624 else im
 return finish(im,i)
def picture(i):return titles(clean_main(i),i)
def phone():
 # Make an H.264 level 4.1, 1080p copy that ordinary projector laptops will play.
 tmp=Path(P).with_name('.share.mp4')
 sp.run([MEDIA,'-v','error','-y','-i',str(F),'-map','0:v','-map','0:a','-vf','scale=1920:1080:flags=lanczos,setsar=1,setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709','-c:v','libx264','-pix_fmt','yuv420p','-profile:v','high','-level:v','4.1','-crf','18','-preset','slow','-threads','8','-maxrate','14M','-bufsize','28M','-c:a','copy','-movflags','+faststart',str(tmp)],check=True)
 tmp.replace(P)
def frames_export():
 selection=[0,12,23,38,52,54,72,96,118,120,131,140,152,168,177,181,193,201,207,209,217,226,227,236,240,258,281,355,458,480,521,557,566,573,599,623,624,644,663,684,700,719]
 d=Path('test/film');d.mkdir(exist_ok=True,parents=True)
 for i,img in zip(selection,sequence(picture,selection)):
  cv.imwrite(str(d/('%03d.jpg'%i)),resize(img,1152,648),[1,96])
def film():
 titles0=Write(F,2048,1152,0,30,15,'medium')
 shots={0:[('01-工坊落笔',True),('01-住宅翻册',False)],
   120:[('02-工坊起袋',True),('02-住宅构图',False)],624:[('05-手稿落桌',None)]}
 writers=[]
 for i,img in enumerate(sequence(clean_main,range(720),5)):
  if i in [120,240]:
   for w,left in writers:w.close()
   writers=[]
  if i in shots:
   writers=[(Write(SPLIT/(name+'.mp4'),2048 if left is None else 1024,1152,None,4 if left is None else 5,14,'fast'),left) for name,left in shots[i]]
  for w,left in writers:
   w.add(img if left is None else img[:,:1024] if left else img[:,1024:])
  titles0.add(titles(img,i))
  if not i%48:print('master',i,flush=True)
 for w,_ in writers:w.close()
 titles0.close()
def srt():
 (T/'同一笔.srt').write_text('1\n00:00:01,040 --> 00:00:03,940\n这张图，是我的祖辈画的。\n\n2\n00:00:21,270 --> 00:00:23,980\n今天，我添上最后一笔。\n',encoding='utf-8')
if __name__=='__main__':
 for task in sys.argv[1:]:
  dict(test=frames_export,film=film,phone=phone,srt=srt)[task]()
