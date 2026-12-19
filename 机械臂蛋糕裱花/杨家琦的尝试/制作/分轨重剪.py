#!/usr/bin/env python3
"""用成片分轨重剪。默认保留片名和年代。只需要 FFmpeg 或 imageio-ffmpeg。"""
from pathlib import Path
import os,sys,subprocess as sp,shutil,argparse
root=Path(__file__).resolve().parent
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--clean',action='store_true',help='不叠加年代、片名和落款。保留平板上的操作文字。')
p.add_argument('--mute-voice',action='store_true',help='去掉旁白，只用动作、环境和首尾配乐。')
p.add_argument('--out',type=Path,help='另存为 .mp4 文件')
a=p.parse_args()
exe=os.getenv('FFMPEG_BINARY') or shutil.which('ffmpeg')
if not exe:
 try:
  import imageio_ffmpeg
  exe=imageio_ffmpeg.get_ffmpeg_exe()
 except ImportError:raise SystemExit('请先安装 FFmpeg，或运行 python3 -m pip install imageio-ffmpeg')
out=a.out.resolve() if a.out else root/('重剪-'+('净画面' if a.clean else '有片名')+('-无旁白' if a.mute_voice else '')+'.mp4')
if out.exists():raise SystemExit('文件已存在，请用 --out 指定一个新文件名。')
assert out.suffix.lower()=='.mp4'
def clip(k):return str(next((root/'分轨').glob(k+'*.mp4')))
c=[exe,'-nostdin','-v','error','-stats','-n']
for key in ['01-工坊','01-住宅','02-工坊','02-住宅','03-工坊','03-住宅','04-','05-']:
 c+=['-i',clip(key)]
filters=['[0:v][1:v]hstack=inputs=2[first]','[2:v][3:v]hstack=inputs=2[second]','[4:v][5:v]hstack=inputs=2[third]','[first][second][third][6:v][7:v]concat=n=5:v=1:a=0,setsar=1[seq]']
if a.mute_voice:
 for wav in ['动作及环境','首尾配乐']:c+=['-i',str(root/'声音'/(wav+'.wav'))]
 filters.append('[8:a][9:a]amix=inputs=2:normalize=0[mix]')
 audio='[mix]';n=10
else:
 c+=['-i',str(root/'声音'/'同一笔-合声.wav')];audio='8:a';n=9
video='seq'
if not a.clean:
 for i,(key,delay,rise) in enumerate([('01-',3,12),('02-',636,23),('03-',646,25)]):
  c+=['-loop','1','-framerate','24','-t','30','-i',str(next((root/'字幕图层').glob(key+'*.png')))]
  fade=f'fade=t=in:s={delay}:n={rise}:alpha=1'
  if i==0:fade+=',fade=t=out:s=40:n=13:alpha=1'
  filters.append(f'[{n+i}:v]format=rgba,{fade}[t{i}]')
  filters.append(f'[{video}][t{i}]overlay=shortest=1:format=auto[v{i}]')
  video=f'v{i}'
filters.append(f'[{video}]format=yuv420p,setsar=1,setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709[out]')
c+=['-filter_complex',';'.join(filters),'-map','[out]','-map',audio,'-t','30','-r','24','-c:v','libx264','-crf','16','-preset','fast','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-c:a','aac','-b:a','256k','-movflags','+faststart',str(out)]
sp.run(c,check=True)
print(out)
