import subprocess as sp,sys,os,time
import cv2 as cv, numpy as np
import imageio_ffmpeg as ff
from pathlib import Path
import json
from concurrent.futures import ThreadPoolExecutor
import av
from post import T
A=T/'制作'/'声音'/'同一笔-合声.wav'
MEDIA=ff.get_ffmpeg_exe()
class Write:
 def __init__(self,out,w,h,start=None,duration=30,crf=15,preset='fast',rate=24,src=A):
  self.out=Path(out);self.tmp=self.out.parent/('.'+self.out.stem+'-composing.mp4')
  self.out.parent.mkdir(exist_ok=True,parents=True)
  self.n=0
  cmd=[MEDIA,'-loglevel','error','-y','-f','rawvideo','-vcodec','rawvideo','-r',str(rate),'-pix_fmt','bgr24','-s',f'{w}x{h}','-i','-']
  if start is not None:cmd+=['-ss',str(start),'-t',str(duration),'-i',str(src),'-map','0:v:0','-map','1:a:0','-c:a','aac','-b:a','256k','-ar','48000','-ac','2']
  cmd+=['-vf','scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p,setsar=1,setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-c:v','libx264','-threads','6','-profile:v','high','-crf',str(crf),'-preset',preset,'-movflags','+faststart','-metadata','title=同一笔','-metadata','artist=D17 莫比乌斯队',str(self.tmp)]
  self.ps=sp.Popen(cmd,stdin=sp.PIPE)
 def add(self,im):
  self.ps.stdin.write(np.ascontiguousarray(im).data);self.n+=1
 def close(self):
  self.ps.stdin.close();assert self.ps.wait()==0
  with av.open(str(self.tmp)) as f:
   assert f.streams.video[0].frames==self.n
   print(self.out.name,self.n,f.duration/1e6,self.tmp.stat().st_size,'bytes',flush=True)
  os.replace(self.tmp,self.out)
def sequence(fn,series,workers=5):
 it=iter(series)
 from collections import deque
 with ThreadPoolExecutor(workers) as pool:
  q=deque()
  for i in it:
   q.append(pool.submit(fn,i))
   if len(q)>workers+1:yield q.popleft().result()
  while q:yield q.popleft().result()
def middle(i):
 from timeline import finish,macro,overhead,join
 if i<480:im=join(macro(i-240,True),macro(i-240,False),.7)
 else:im=overhead(i-480)
 return finish(im,i)
def build_middle():
 preview=Write(T/'制作'/'同一笔-10至26秒动作预览.mp4',2048,1152,10,16,16)
 left=Write(T/'制作'/'分轨'/'03-工坊微距.mp4',1024,1152,None,10,14)
 right=Write(T/'制作'/'分轨'/'03-住宅微距.mp4',1024,1152,None,10,14)
 last=Write(T/'制作'/'分轨'/'04-手稿与蛋糕合屏.mp4',2048,1152,None,6,14)
 for i,im in enumerate(sequence(middle,range(240,624))):
  preview.add(im)
  if i<240:left.add(im[:,:1024]);right.add(im[:,1024:])
  else:last.add(im)
  if i%32==0:print('frame',i,flush=True)
 for f in [left,right,last,preview]:f.close()
if __name__=='__main__':build_middle()
