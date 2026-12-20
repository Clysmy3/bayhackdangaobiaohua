"""Edit a Blender frame sequence, narration and procedural score into H.264."""
from pathlib import Path
from functools import lru_cache
import os, json, subprocess
from PIL import Image, ImageDraw, ImageFont, ImageOps
import imageio_ffmpeg

from soundtrack import narration, score, srt

S=(1920,1080)
INK='#401d31'
RED='#ab274b'
PAPER='#fff8ef'
MINT='#207265'
FINE='#875f68'
FONT=Path(os.environ.get('CAKE_FONTS','/usr/share/fonts/opentype/noto'))


@lru_cache(None)
def font(sz,weight='Medium',serif=False):
    return ImageFont.truetype(str(FONT/f'Noto{"Serif" if serif else "Sans"}CJK-{weight}.ttc'),sz,index=2)


def text(d,x,y,s,sz,c=INK,weight='Medium',serif=False,anchor='lm'):
    d.text((x,y),s,fill=c,font=font(sz,weight,serif),anchor=anchor)


def bubble(d,x,y,s,sz=29,fill=(255,249,240,227),fg=INK):
    w=round(font(sz,'Bold').getlength(s))+54
    d.rounded_rectangle((x,y,x+w,y+66),33,fill=fill)
    text(d,x+27,y+31,s,sz,fg,'Bold')
    return x+w


def photo(im,pic,rect,r=30,b=0):
    x,y,w,h=rect
    tile=ImageOps.fit(pic,(w,h),method=Image.Resampling.LANCZOS)
    mask=Image.new('L',(w,h))
    ImageDraw.Draw(mask).rounded_rectangle((0,0,w-1,h-1),r,fill=255)
    if b: ImageDraw.Draw(im).rounded_rectangle((x-b,y-b,x+w+b,y+h+b),r+b,fill=PAPER)
    im.paste(tile,(x,y),mask)


def caption(d,words):
    f=font(43,'Bold')
    width=f.getlength(words)+90
    d.rounded_rectangle((960-width/2,943,960+width/2,1024),27,fill=(49,23,39,221))
    d.text((960,981),words,fill=PAPER,font=f,anchor='mm')


def pressure(d,x,y,p):
    d.rounded_rectangle((x,y,x+283,y+66),33,fill=(255,249,240,232))
    text(d,x+24,y+31,'挤压' if p>.0001 else '停压',27,RED if p>.0001 else MINT,'Bold')
    d.rounded_rectangle((x+104,y+26,x+257,y+41),7,fill='#e1cec8')
    if p>.002:
        d.rounded_rectangle((x+104,y+26,x+104+max(3,round(p*153)),y+41),7,fill=RED)


class Film:
    def __init__(self,folder,rose):
        self.rose=rose
        self.out=folder.parent/'演示'
        self.out.mkdir(exist_ok=True)
        self.tmp=Path(os.environ.get('CAKE_TEMP','/tmp/bayhack-piping' if rose else '/tmp/bayhack-star'))
        data=json.loads((self.tmp/'study.json').read_text(encoding='utf8'))
        from hashlib import sha256
        model = Path(__file__).resolve().parents[2] / 'B601-RS/model/00_arm_rs_asm_v3.xml'
        if data.get('model_sha256') != sha256(model.read_bytes()).hexdigest():
            raise ValueError('先用当前 SDK 模型重算轨迹')
        self.signature = sha256((self.tmp / 'study.json').read_bytes()).hexdigest()
        self.verified = set()
        self.frames=data['frames']
        self.events=data['spans']
        self.fps=data['fps']
        self.rows=narration(folder/'配音')
        self.name='逐瓣裱花-玫瑰' if rose else '一嘴三花-标准版'
        self.end=len(self.frames)
        self.duration=self.end/self.fps
        self.title='逐瓣裱花' if rose else '一嘴三花'
        self.subtitle='花瓣嘴   /   转台配合手腕' if rose else '六齿开星嘴   /   固定底托'
        assert self.fps==24 and self.end==(1184 if rose else 1036)

    def frame(self,i,subdir='final'):
        if subdir not in self.verified:
            stamp = self.tmp / subdir / 'study.sha256'
            if not stamp.is_file() or stamp.read_text() != self.signature:
                raise ValueError(f'请先重渲染当前 SDK 轨迹的 {subdir} 帧')
            self.verified.add(subdir)
        with Image.open(self.tmp/subdir/f'{i:04d}.jpg') as src:
            return src.convert('RGB')

    def feature(self,i):
        rose=self.rose
        im=Image.new('RGB',S,'#f9f1e7')
        d=ImageDraw.Draw(im)
        text(d,89,103,'D17    /    莫比乌斯队',34,RED,'Bold')
        d.line((92,167,602,167),fill='#dccac1',width=2)
        text(d,82,306,self.title,118,INK,'Black',True)
        text(d,90,446,'机械臂蛋糕裱花',54,RED,'Bold',True)
        text(d,92,573,self.subtitle,35,INK,'Medium')
        text(d,92,649,'B601-RS    ·    三维仿真',34,FINE)
        if not rose:
            photo(im,self.frame(i,'opening-final'),(90,738,226,226),113,4)
            text(d,350,810,'1M 型',42,INK,'Bold')
            text(d,350,883,'出口特写',31,FINE)
        else:
            text(d,91,818,'Pro Max',43,RED,'Bold')
            text(d,92,896,'进阶手法研究',33,FINE)
        photo(im,self.frame(i),(680,0,1240,1080),0)
        return im

    def make(self,i):
        rose=self.rose
        t=i/self.fps
        intro=i<(51 if rose else 55)
        if intro: im=self.feature(i)
        else:
            im=self.frame(i)
            d=ImageDraw.Draw(im,'RGBA')
            r=self.frames[i]
            event=self.events[r['id']]
            p=r['state'][-1]
            last=i>=(1082 if rose else 936)
            if last:
                msg='花心   +   3 / 5 / 7 瓣' if rose else '星花   ·   贝壳边   ·   旋花'
                bubble(d,60,54,msg,30,(73,24,47,221),PAPER)
                bubble(d,1450,54,'D17   /   莫比乌斯队   ·   仿真',26)
            else:
                if rose:
                    title=['卷花心','合内瓣','叠中瓣','展外瓣'][event['row']]
                    index='' if event['row']==0 else f"    {event['k']}/{event['n']}"
                else:
                    title=['定点星花','贝壳边','旋花'][event['row']]
                    index=f"    {event['k']}/{event['n']}" if event['row']<2 else ''
                number=event['row']+1
                if not rose and 322<=i<364:
                    title,index,number='斜握花嘴','',2
                if not rose and 720<=i<762:
                    title,index,number='移到中心','',3
                prefix=f"0{number}    "
                bubble(d,60,54,prefix+title+index,31,(75,22,49,222),PAPER)
                bubble(d,60,134,'Pro Max   ·   三维仿真' if rose else '标准版   ·   三维仿真',25)
                pressure(d,1577,54,p)
                if (763<=i<885 if rose else 510<=i<646):
                    x,y=1392,166
                    photo(im,self.frame(i,'wrist'),(x,y,464,261),28,5)
                    bubble(d,x+9,y+194,'同步看手腕',23)
        for a,b,words,_ in self.rows:
            if a<=t<=b+.065:
                if intro:
                    sub=ImageDraw.Draw(im,'RGBA')
                    # Set the opening sentence under the kitchen shot.
                    f=font(40,'Bold')
                    w=f.getlength(words)+88
                    sub.rounded_rectangle((1300-w/2,931,1300+w/2,1012),25,fill=(49,23,39,220))
                    sub.text((1300,969),words,font=f,fill=PAPER,anchor='mm')
                else: caption(ImageDraw.Draw(im,'RGBA'),words)
                break
        return im

    def poster(self):
        if self.rose:
            self.frame(1162).save(self.out/'玫瑰裱花.jpg',quality=95)
            return
        im=Image.new('RGB',(1920,864),'#f8f1ea')
        d=ImageDraw.Draw(im)
        text(d,60,83,'一只花嘴，三种手法',63,INK,'Black',True)
        text(d,1857,89,'B601-RS    /    六齿开星嘴    /    三维仿真',31,FINE,'Bold',False,'rm')
        for j,(frame,heading,notes,center) in enumerate([
                (108,'定点星花','对准一点，先松压再提嘴',.28),
                (492,'贝壳边','抬腕堆出鼓头，压低带出细尾',.43),
                (915,'旋花','由外向内，边绕边提',.50)]):
            x=56+j*611
            shot=ImageOps.fit(self.frame(frame),(586,481),method=Image.Resampling.LANCZOS,centering=(center,.5))
            photo(im,shot,(x,165,586,481),29)
            text(d,x+8,714,f'0{j+1}',31,RED,'Bold')
            text(d,x+72,710,heading,47,INK,'Bold',True)
            text(d,x+9,789,notes,32,FINE)
        im.save(self.out/'一嘴三花.jpg',quality=96)

    def encode(self):
        if os.environ.get('CAKE_STILLS'):
            dest=Path(os.environ['CAKE_STILLS'])
            dest.mkdir(exist_ok=True,parents=True)
            selection=[32,60,146,200,342,425,640,698,779,809,913,1045,1170] if self.rose else [
                17,50,59,82,120,172,234,338,397,434,475,540,567,605,643,693,750,801,877,914,949,1020]
            for i in selection: self.make(i).save(dest/f'{i:04d}.jpg',quality=93)
            self.poster()
            return
        self.poster()
        score(self.tmp,self.duration,self.rows,self.rose)
        srt(self.out/(self.name+'.srt'),self.rows)
        path=self.out/(self.name+'.mp4')
        ff=[imageio_ffmpeg.get_ffmpeg_exe(),'-nostdin','-loglevel','error','-y','-f','rawvideo',
            '-pix_fmt','rgb24','-s','1920x1080','-r','24','-i','-', '-i',str(self.tmp/'mix.wav'),
            '-c:v','libx264','-threads','8','-preset','medium','-crf','17','-pix_fmt','yuv420p',
            '-vf','scale=out_color_matrix=bt709','-colorspace','bt709','-color_primaries','bt709',
            '-color_trc','bt709','-movflags','+faststart','-c:a','aac','-b:a','192k',
            '-metadata','title='+self.name+' · 三维仿真','-metadata','artist=D17 莫比乌斯队',str(path)]
        writer=subprocess.Popen(ff,stdin=subprocess.PIPE)
        try:
            for i in range(self.end):
                writer.stdin.write(self.make(i).tobytes())
        finally:
            writer.stdin.close()
            status=writer.wait()
        if status: raise RuntimeError('FFmpeg 编码失败')
        print(path,self.end,'frames')
