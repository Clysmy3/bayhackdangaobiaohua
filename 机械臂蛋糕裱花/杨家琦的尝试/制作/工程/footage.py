"""Store the individual portrait and wide plates for re-compositing off-line."""
from pathlib import Path
import os,sys,cv2 as cv,subprocess as sp,imageio_ffmpeg,av,shutil,json
V=Path('vid');P=Path(os.environ['T'])/'制作'/'人物动作'
ff=imageio_ffmpeg.get_ffmpeg_exe()
FIRST=['01album','02draw','03pen','04touch','05set','06raise','06tap','07position']
def pack(names):
 P.mkdir(exist_ok=True)
 for name in names:
  src=V/name;file=P/(name+'.mp4');temp=P/('.'+name+'.mp4')
  if not src.is_dir():raise FileNotFoundError(name)
  n=len(list(src.glob('???.jpg')))
  if not file.is_file():
   sp.run([ff,'-v','error','-y','-framerate','24','-i',str(src/'%03d.jpg'),'-vf','scale=in_range=full:in_color_matrix=bt601:out_color_matrix=bt709:out_range=tv,format=yuv420p,setsar=1,setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709','-c:v','libx264','-threads','5','-preset','slow','-crf','12','-color_primaries','bt709','-colorspace','bt709','-color_trc','bt709','-g','24','-movflags','+faststart','-an',str(temp)],check=True)
   temp.replace(file)
  with av.open(str(file)) as c:
   assert c.streams.video[0].frames==n
   for i,f in enumerate(c.decode(video=0)):
    assert not f.is_corrupt and abs(f.time-i/24.)<.00001
    assert f.width and f.height
   assert i+1==n
   print(name,f.width,f.height,n,round(file.stat().st_size/1e6,2),'MB',flush=True)
def restore():
 files=sorted(P.glob('*.mp4'))
 if not files:raise IOError('未找到人物动作素材。')
 for file in files:
  name=file.stem
  d=V/name;d.mkdir(exist_ok=True,parents=True)
  with av.open(str(file)) as c:
   n=c.streams.video[0].frames
   params=Path('motion')/(name+'.json')
   if params.is_file():assert json.loads(params.read_text())['length']==n
   if len(list(d.glob('???.jpg')))==n:continue
   for i,f in enumerate(c.decode(video=0)):
    x=f.to_ndarray(format='bgr24')
    out=d/('%03d.jpg'%i)
    if not out.is_file():
     assert cv.imwrite(str(out),x,[cv.IMWRITE_JPEG_QUALITY,99,cv.IMWRITE_JPEG_SAMPLING_FACTOR,cv.IMWRITE_JPEG_SAMPLING_FACTOR_444])
   assert len(list(d.glob('???.jpg')))==n
  print('Ready',name,n)
if __name__=='__main__':
 if len(sys.argv)>1 and sys.argv[1]=='pack':pack(sys.argv[2:] if len(sys.argv)>2 else FIRST)
 else:restore()
