from pathlib import Path
import av,numpy as np, cv2 as cv, json,os,hashlib,sys
from qc import parade,T
D=T/'制作'/'人物近景'
def compare(fname,show=True,words=True):
 def hashes(f):
  with av.open(str(f)) as c:
   return [hashlib.sha256(bytes(p)).hexdigest() for p in c.demux(audio=0) if p.size]
 assert hashes(fname)==hashes(T/'同一笔.mp4')
 txt=[];deltas=[];ins=[];regular=[]
 masks=[cv.resize(cv.imread(str(D/('字幕-%s.png'%i)),-1)[:,:,3],(1920,1080),interpolation=cv.INTER_AREA)>221 for i in (1,2)]
 with av.open(str(T/'同一笔.mp4')) as c, av.open(str(fname)) as showfile,av.open(str(D/'第二枚-同步收腕.mp4')) as other:
  frames=iter(other.decode(video=0))
  special=[24,29,41,53,54,73,92,96,119,202,226,227,240,299,300,345,359,360,419,440,479,480,510,520,532,557,574,576,581,620,624,708]
  for i,(ref,play) in enumerate(zip(c.decode(video=0),showfile.decode(video=0))):
   assert abs(ref.time-play.time)<.00001
   replacement=300<=i<360 and show
   if replacement:ref=next(frames)
   if i in special or i%5==0 or replacement:
    b=play.to_ndarray(format='bgr24')
    a=cv.resize(ref.to_ndarray(format='bgr24'),(1920,1080),interpolation=cv.INTER_LANCZOS4)
    delta=cv.absdiff(b,a)
    level=float(delta.mean())
    if replacement:ins.append(level)
    else:regular.append(float(delta[:875].mean()))
    if 29<=i<=90 or 514<=i<=571:
     mask=masks[int(i>300)];ink=float(delta[mask].mean());txt.append(ink)
    if i in special:
     cv.imwrite('review/exhibit/'+str(i)+'_large.jpg',cv.resize(b,(1280,720),interpolation=cv.INTER_AREA),[1,95])
  assert i==719
 assert max(regular)<5.4 and (not show or max(ins)<5.4)
 assert (min(txt)>30. if words else max(txt)<8.)
 print('Reel 720 frames, audio identical. Subtitle min/peak difference',round(min(txt),2),round(max(txt),2),'Average diff in general views',np.mean(regular),'in new shot',np.mean(ins) if ins else 'NA')
 return True
if __name__=='__main__':
 f=Path(sys.argv[1]) if len(sys.argv)>1 else T/'同一笔-现场字幕版.mp4'
 parade(f,720,(1920,1080),True,'exhibit')
 compare(f)
