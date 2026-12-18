"""Two MuJoCo cameras and synchronized telemetry for the five-shell study."""
from pathlib import Path
import os
from functools import lru_cache
import subprocess
import sys

from PIL import Image, ImageFont, ImageDraw
import imageio_ffmpeg
import numpy as np
import mujoco as mj

from simulate import run
from view import at, camera, draw_paths, guide_paths
from 手法 import EVENTS, FPS

HERE=Path(__file__).resolve().parent
OUTPUT=HERE.parent/'演示'
FONT=Path(os.environ.get('CAKE_FONTS','/usr/share/fonts/opentype/noto'))
PAPER='#f7f3ee'
ROSE='#a72d4f'
INK='#2f2531'
FINE='#6f6666'
TEAL='#08766a'
GREY='#d6ccc7'
W,H=1920,1080

@lru_cache(None)
def font(sz,bold):
    return ImageFont.truetype(str(FONT/f'NotoSansCJK-{"Bold" if bold else "Regular"}.ttc'),sz,index=2)


def label(d,x,y,text,sz=30,c=INK,b=True,align='lm'):
    d.text((x,y),text,font=font(sz,b),fill=c,anchor=align)


def pill(d,x,y,msg):
    w=font(25,True).getlength(msg)+44
    d.rounded_rectangle((x,y,x+w,y+52),26,fill='#272331')
    label(d,x+22,y+24,msg,25,PAPER)


def chart(im,tr):
    d=ImageDraw.Draw(im)
    d.rounded_rectangle((56,823,1864,1037),25,fill='#fffdf9')
    t=tr.t
    xx=np.linspace(362,1829,len(t))
    for event in tr.plan.recipe.items:
        ids=np.flatnonzero((tr.frame>=event['a']) & (tr.frame<=event['b']))
        d.rectangle((xx[ids[0]],846,xx[ids[-1]],1009),fill='#f8edea')
    height=tr.xyz[:,2]*1000-tr.plan.recipe.center[2]*1000
    for base,vs,col,limit,title in [(912,height,TEAL,50,'出口高度'),(1008,tr.state[:,6],ROSE,1,'相对挤压')]:
        label(d,86,base-34,title,25,col,False)
        d.line((362,base,1829,base),fill=GREY,width=2)
        d.line(list(zip(xx[::6],base-68*vs[::6]/limit)),fill=col,width=4,joint='curve')
    return xx,height


def studio():
    model,tr,_=run('shell')
    data=mj.MjData(model)
    paths=guide_paths(tr)
    detail=camera(tr,True)
    wide=camera(tr,False)
    length=int(np.ceil(tr.t[-1]*FPS))
    plate=Image.new('RGB',(W,H),PAPER)
    d=ImageDraw.Draw(plate)
    label(d,57,70,'MuJoCo',48,ROSE)
    d.line((296,50,296,97),fill=GREY,width=2)
    label(d,327,71,'贝壳边   /   运动规划与跟踪',43)
    label(d,1860,71,'D17    莫比乌斯队      /      B601-RS    动力学仿真',29,FINE,False,'rm')
    xx,height=chart(plate,tr)
    label(d,1283,541,'目标轨迹',27,TEAL)
    label(d,1530,541,'仿真出口轨迹',27,ROSE)
    for x in [1424,1442,1460,1478]:
        d.ellipse((x-5,537,x+5,547),fill=TEAL)
    d.line((1734,542,1832,542),fill=ROSE,width=8)
    d.line((1283,575,1862,575),fill=GREY,width=2)
    label(d,1283,693,'花嘴倾角',23,FINE,False)
    label(d,1476,693,'齿尖间隙',23,FINE,False)
    label(d,1678,693,'位置误差',23,FINE,False)
    label(d,54,1059,'轨迹标示花嘴出口中心的位置。挤压为相对指令，未模拟奶油流动。',19,FINE,False)
    label(d,1862,1059,'1 ms 仿真步长   ·   固定底托   ·   假设末端 160 g',19,FINE,False,'rm')
    goals=tr.plan.recipe.items
    snapshots=Path(os.environ['MJ_STILLS']) if os.environ.get('MJ_STILLS') else None
    if snapshots: snapshots.mkdir(exist_ok=True,parents=True)
    OUTPUT.mkdir(exist_ok=True)
    if not snapshots:
        file=OUTPUT/'MuJoCo-贝壳边运动规划.mp4'
        args=[imageio_ffmpeg.get_ffmpeg_exe(),'-y','-loglevel','error','-f','rawvideo',
              '-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-an',
              '-vcodec','libx264','-pix_fmt','yuv420p','-threads','7','-preset','medium',
              '-crf','16','-movflags','+faststart',str(file)]
        proc=subprocess.Popen(args,stdin=subprocess.PIPE)
    with mj.Renderer(model,height=666,width=1184) as render:
        for f in ([10,78,199,256,381] if snapshots else range(length)):
            k=round(f/FPS/model.opt.timestep)
            img=plate.copy()
            d=ImageDraw.Draw(img)
            at(model,data,tr,k)
            for cam,pos,dim in [(detail,(56,133),None),(wide,(1272,133),(592,333))]:
                render.update_scene(data,cam)
                draw_paths(render.scene,tr,k,paths)
                pic=Image.fromarray(render.render())
                if dim: pic=pic.resize(dim,Image.Resampling.LANCZOS)
                img.paste(pic,pos)
            event=EVENTS[tr.motif[k]]
            u=(tr.frame[k]-event['a'])/(event['b']-event['a'])
            if u<0: verb='停压落嘴'
            elif u<.19: verb='起挤蓄料'
            elif u<.40: verb='带料提腕'
            elif u<1.: verb='压低收尾'
            elif event==goals[-1]: verb='停压退出'
            else: verb='停压换位'
            pill(d,82,159,'花嘴近景')
            pill(d,1296,158,'全臂视角')
            pill(d,82,719,f'{tr.t[k]:05.2f}   /   {tr.t[-1]:05.2f} s')
            label(d,1283,624,f"第 {event['k']} 枚    /    共 5 枚",33)
            label(d,1861,623,verb,33,ROSE if tr.state[k,6]>1e-6 else TEAL,True,'rm')
            label(d,1283,750,f'{tr.state[k,3]:.1f}°',38)
            label(d,1476,750,f'{tr.gap_mm[k]:.2f} mm',30)
            label(d,1678,750,f'{tr.e_mm[k]:.3f} mm',30)
            label(d,335,878,f'{height[k]:.1f} mm',26,TEAL,True,'rm')
            label(d,335,974,f'{tr.state[k,6]*100:.0f} %',26,ROSE,True,'rm')
            x=xx[k]
            d.line((x,842,x,1014),fill=INK,width=2)
            for y,c in [(912-68*height[k]/50,TEAL),(1008-68*tr.state[k,6],ROSE)]:
                d.ellipse((x-8,y-8,x+8,y+8),fill=c,outline=PAPER,width=3)
            if snapshots: img.save(snapshots/f'frame{f}.jpg',quality=95)
            else:
                if f==206: img.save(OUTPUT/'MuJoCo-贝壳边.jpg',quality=94)
                proc.stdin.write(img.tobytes())
    if not snapshots:
        proc.stdin.close()
        if proc.wait(): sys.exit('Encoding failed')
        print(file,length)


if __name__=='__main__': studio()
