"""Inspect colour, sync and programme duration by decoding the delivered containers."""
from pathlib import Path
import os,json,sys,hashlib
import cv2 as cv,numpy as np,scipy.signal as ss
import av
from PIL import Image
import soundfile as sf
import subprocess as sp
from mux import MEDIA,A,sequence
T=Path(os.environ['T'])
def digest(name):
 with open(name,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def parade(fn,expected,dim=(2048,1152),voice=False,subdir=None,start=0):
 fn=Path(fn)
 samples=[];preview=Path('review')/str(subdir or fn.stem)
 preview.mkdir(parents=True,exist_ok=True)
 frames=[];last=None;lum=[];delta=[]
 with av.open(str(fn)) as c:
  s=c.streams.video[0]
  assert s.codec_context.name=='h264' and s.codec_context.format.name=='yuv420p'
  assert s.frames==expected and float(s.average_rate)==24 and (s.codec_context.width,s.codec_context.height)==dim
  assert abs(float(c.duration)/1e6-expected/24.)<.0015
  for i,f in enumerate(c.decode(video=0)):
   assert not f.is_corrupt and abs(f.time-i/24.)<.00001
   img=f.to_ndarray(format='bgr24')
   h,w=img.shape[:2]
   small=cv.resize(img,(192,108),interpolation=cv.INTER_AREA);l=cv.cvtColor(small,cv.COLOR_BGR2GRAY)
   lum.append([round(float(l.mean()),2),round(float(l.std()),2)])
   if last is not None:delta.append(round(float(cv.absdiff(l,last).mean()),3))
   if i%12==0 or i==expected-1 or (start+i) in [48,53,54,56,77,100,111,119,120,139,142,153,163,180,190,201,207,210,218,221,226,228,239,258,287,299,358,363,468,479,480,555,565,574,585,598,613,623,624,640,675,693,709]:
    g=cv.resize(img,(648,round(648*h/w)),interpolation=cv.INTER_AREA)
    cv.imwrite(str(preview/f'{i+start:03d}.jpg'),g,[1,94])
   last=l;frames.append(i)
  assert len(frames)==expected and min(v[0] for v in lum)>10 and min(v[1] for v in lum)>3
  clips=sorted([(n+1+start,k)for n,k in enumerate(delta)],key=lambda v:v[1],reverse=True)[:18]
  data=dict(filename=fn.name,codec=s.codec_context.name,resolution=dim,frames=expected,fps=24,duration_s=expected/24,
  min_luma=min(v[0]for v in lum),max_luma=max(v[0]for v in lum),changes=clips,sha256=digest(fn))
  print(fn.name,expected,dim,'cuts',clips[:10],flush=True)
  if voice:
   s=c.streams.audio[0]
   assert s.codec_context.name=='aac' and s.codec_context.sample_rate==48000 and s.codec_context.channels==2
   data.update(audio='AAC 48 kHz stereo')
 if voice:
  raw=sp.check_output([MEDIA,'-loglevel','error','-i',str(fn),'-vn','-f','f32le','-ac','2','-ar','48000','-'])
  decoded=np.frombuffer(raw,'<f4').reshape(-1,2)
  n=round(48000*expected/24)
  assert n<=len(decoded)<n+1200
  decoded=decoded[:n]
  master,sr=sf.read(str(A));a=master[round(start/24*sr):round(start/24*sr)+n]
  assert len(a)==len(decoded)
  corr=np.corrcoef(decoded.flatten(),a.flatten())[0,1]
  print('audio peak',round(abs(decoded).max(),4),'correlation',round(corr,5),flush=True)
  assert corr>.985 and abs(decoded).max()<1.
  quiet=[]
  if start==0:
   for i,(t1,t2) in enumerate([(.76,4.20),(21,24.39)]):
    sf.write(str(preview/('spoken%d.wav'%i)),decoded[round(t1*sr):round(t2*sr)],sr)
  for k in range(4):
   pause=12.+2.5*k-start/24
   q=decoded[round((pause+.038)*sr):round((pause+.167)*sr)]
   if pause<0 or pause+.167>expected/24.:continue
   peak=float(np.max(abs(q)));quiet.append(peak)
   assert peak<.0001
  data['audio_similarity']=round(float(corr),6);data['lift_pauses_peak']=quiet
 (preview/'report.json').write_text(json.dumps(data,indent=2,ensure_ascii=False))
 return data
def stills():
 f=T/'首尾帧';frames=sorted(f.glob('*.png'))
 assert len(frames)==10
 assert digest(next(f.glob('04-尾帧-*')))==digest(next(f.glob('05-首帧-*')))
 for p in frames+list((T/'参考图').glob('*.png'))+[T/'同一笔-封面.png']:
  with Image.open(p) as im:
   assert im.size==(2048,1152)
   im.verify()
 print('Frames, cover, references OK')
def mid():
 return parade(T/'制作'/'同一笔-10至26秒动作预览.mp4',384,voice=True,subdir='mid',start=240)
def workcell():
 return parade(T/'制作'/'分轨'/'B601-RS-五枚贝壳全景.mp4',375,subdir='product',start=202)
def feature():
 return parade(T/'同一笔.mp4',720,voice=True,subdir='full')
def cuts():
 clips=sorted((T/'制作'/'分轨').glob('[0-9]*.mp4'))
 assert [f.name[:2] for f in clips]==['01','01','02','02','03','03','04','05']
 for f in clips:
  j=int(f.name[:2])
  n=[120,120,240,144,96][j-1];dim=(1024 if j<4 else 2048,1152)
  parade(f,n,dim,False,f.stem,[0,120,240,480,624][j-1])
def paired():
 d=T/'制作'/'人物近景'
 for f in ['工坊-握袋','住宅-机械腕']:
  parade(d/(f+'.mp4'),60,(1024,1152),False,f,start=300)
 return parade(d/'第二枚-同步收腕.mp4',60,(2048,1152),True,'dual',start=300)
def exhibit():
 return parade(T/'同一笔-现场字幕版.mp4',720,(1920,1080),True,'exhibit')
def phone():
 return parade(T/'同一笔-分享版.mp4',720,(1920,1080),True,'phone')
if __name__=='__main__':
 for k in sys.argv[1:]:globals()[k]()
