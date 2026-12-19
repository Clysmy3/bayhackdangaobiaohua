#!/usr/bin/env python3
"""从主片与 2.5 秒近景生成展位版本。需 FFmpeg 或 Python 包 imageio-ffmpeg。"""
from pathlib import Path
import argparse,os,subprocess as sp,shutil
root=Path(__file__).resolve().parent
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--out',type=Path,help='输出一个新 MP4 文件')
parser.add_argument('--no-sub',action='store_true',help='保留人物近景，去掉两句对白字幕')
parser.add_argument('--keep-macro',action='store_true',help='保留原片里的 10 秒连续微距')
opts=parser.parse_args()
ff=os.getenv('FFMPEG_BINARY') or shutil.which('ffmpeg')
if not ff:
 try:
  import imageio_ffmpeg
  ff=imageio_ffmpeg.get_ffmpeg_exe()
 except ImportError:raise SystemExit('请先安装 FFmpeg 或 imageio-ffmpeg')
out=opts.out.resolve() if opts.out else root.parent/'同一笔-现场字幕版.mp4'
if out.exists():raise SystemExit('请用 --out 指定新文件名，避免覆盖旧剪辑。')
if out.suffix.lower()!='.mp4':raise SystemExit('输出文件扩展名应为 mp4。')
D=root/'人物近景'
cmd=[ff,'-loglevel','error','-nostdin','-n','-i',str(root.parent/'同一笔.mp4')]
filters=[]
idx=1;video='0:v'
if not opts.keep_macro:
 cmd+=['-i',str(D/'第二枚-同步收腕.mp4')]
 filters+=['[0:v]split=2[pre][post]',
 '[pre]trim=end_frame=300,setpts=PTS-STARTPTS[x]',
 '[post]trim=start_frame=360,setpts=PTS-STARTPTS[y]',
 '[1:v]trim=end_frame=60,setpts=PTS-STARTPTS[ins]',
 '[x][ins][y]concat=n=3:v=1:a=0[takes]']
 idx+=1;video='takes'
if not opts.no_sub:
 for j,(start,last)in enumerate([(24,95),(509,576)],1):
  cmd+=['-loop','1','-framerate','24','-t','30','-i',str(D/f'字幕-{j}.png')]
  filters.append(f'[{idx}:v]format=rgba,fade=t=in:s={start}:n=4:alpha=1,fade=t=out:s={last-4}:n=4:alpha=1[sub{j}]')
  filters.append(f'[{video}][sub{j}]overlay=shortest=1:format=yuv420[text{j}]')
  video=f'text{j}';idx+=1
filters.append(f'[{video}]scale=1920:1080:flags=lanczos:in_color_matrix=bt709:out_color_matrix=bt709,setsar=1,format=yuv420p,setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709[out]')
cmd+=['-filter_complex',';'.join(filters),'-map','[out]','-map','0:a:0','-c:a','copy','-t','30','-r','24','-c:v','libx264','-threads','8','-profile:v','high','-level:v','4.1','-crf','17','-preset','slow','-maxrate','16M','-bufsize','32M','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-movflags','+faststart',str(out)]
sp.run(cmd,check=True)
print(out)
