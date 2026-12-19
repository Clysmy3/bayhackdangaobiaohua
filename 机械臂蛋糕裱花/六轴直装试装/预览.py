"""Assemble the Blender frames and motion labels at 24 fps."""
from pathlib import Path
import os,json,subprocess,functools
from PIL import Image,ImageFont,ImageDraw
import imageio_ffmpeg
HERE=Path(__file__).parent
folder=Path(os.environ['B601_RENDER'])
frames=json.loads((HERE/'动作.json').read_text())
@functools.lru_cache(None)
def font(n,bold=False):
    return ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-'+('Bold' if bold else 'Regular')+'.ttc',n,index=2)
path=HERE/'J6直装与M7推料.mp4'
w=imageio_ffmpeg.write_frames(str(path),(1280,920),fps=24,codec='libx264',pix_fmt_out='yuv420p',macro_block_size=1,quality=None,output_params=['-crf','16','-movflags','+faststart'],ffmpeg_log_level='error')
w.send(None)
def paint(x,y,line,size,color,b=False,anchor='lm'):
    d.text((x,y),line,fill=color,font=font(size,b),anchor=anchor)
for i,r in enumerate(frames,1):
    im=Image.new('RGB',(1280,920),'#152C33')
    im.paste(Image.open(folder/f'{i:03}.jpg'),(0,0))
    d=ImageDraw.Draw(im)
    if i<34:title='B601-RS    /    六轴运嘴，独立供料';info='青绿色延长臂固定在第六轴，原夹爪电机移到桌面。'
    elif i<98:title='J6    /    支架直连法兰';info='斜握起挤，提腕堆出花头，再压低花嘴带出细尾。'
    elif i<164:title='M7    /    电机驱动丝杆';info='看青绿色横梁沿导杆下压。停推后反转，活塞短程回退。'
    elif i<225:title='J6    /    同步收尾';info='花嘴拉细尾巴，活塞停止推进。回退效果待试料验证。'
    else:title='D17    /    三枚贝壳边';info='结构与动作预演，未连接实机。位移为设计值。'
    paint(40,840,title,31,'#fff9e8',True)
    paint(40,886,info,22,'#c6d8db')
    a='下压' if any(start<i<start+44 for start in [36,103,170]) else '回退' if any(start<i<=start+12 for start in [80,147,214]) else '保持'
    paint(1238,842,'活塞'+a+'     %.2f mm'%r['travel'],30,'#ffca81' if a=='下压' else '#8ee8d6',True,'rm')
    paint(1238,886,'相对起点位移   /   仿真示意',21,'#c6d8db',False,'rm')
    d.rectangle((0,800,round(1279*i/250),803),'#4ac4ae')
    w.send(im.tobytes())
w.close()
assert imageio_ffmpeg.count_frames_and_secs(str(path))[0]==250
