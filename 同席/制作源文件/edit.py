"""Edit & typography pass. Render from project root after the two Blender passes."""
from PIL import Image,ImageDraw,ImageFont,ImageFilter
from functools import lru_cache
from pathlib import Path
import os, sys, math, cv2, numpy as np, imageio_ffmpeg,subprocess
from math import pi,sin,cos
P=Path(os.environ.get('TX_TEMP','/tmp/txfilm'))
sound=Path(os.environ.get('TX_AUDIO','/tmp/txsound'))
video=Path('output/video')
video.mkdir(parents=True,exist_ok=True)
W,H=1920,1080
cv2.setNumThreads(3)
cream='#fff8e8';green='#123b33';orange='#eb5d36'
captions=[
 (.38,2.43,'朋友来家里吃火锅'),
 (2.43,5.45,'总有一个人，忙得顾不上聊天'),
 (6,8.00,'我们想让他也坐下来'),
 (8,10.97,'所以，我们给餐桌加了一只手'),
 (12.05,14.16,'帮我涮一下茼蒿'),
 (14.7,16.80,'同席认出了这篮茼蒿'),
 (16.8,19.04,'等你轻点屏幕确认'),
 (20.9,22.65,'机械臂夹住篮柄'),
 (22.65,24.10,'提起整篮菜'),
 (24.1,26.13,'慢慢放进锅里'),
 (27.65,29.98,'篮子入水，才开始计时'),
 (30.08,31.50,'聊得正开心'),
 (31.5,33.96,'抬眼就能看见还要等多久'),
 (33.99,35.63,'如果有人伸手进来'),
 (35.63,37.15,'机械臂就先停下'),
 (37.15,39.50,'等人确认再继续'),
 (39.85,42.97,'时间到了，先在锅上方沥一沥水'),
 (45.85,48.02,'把篮子放稳，退开'),
 (48.02,49.72,'再轻轻提醒一声'),
 (53,54.00,'同席'),
 (54,55.98,'把看锅的活儿交给餐桌'),
 (55.98,58.47,'把聊天的时间还给大家')]
def timecode(t):
 v=round(t*1000)
 return '00:%02d:%02d,%03d'%(v//60000,v//1000%60,v%1000)
(video/'同席-中文字幕.srt').write_text(''.join('%d\n%s --> %s\n%s\n\n'%(i+1,timecode(a),timecode(b),text)for i,(a,b,text) in enumerate(captions)),encoding='utf-8')
@lru_cache(128)
def font(size,weight='Medium',serif=False):
    return ImageFont.truetype('/usr/share/fonts/opentype/noto/Noto'+('Serif' if serif else 'Sans')+'CJK-'+weight+'.ttc',size,index=2)
def txt(d,pos,text,size,c=cream,weight='Medium',anchor='lm',serif=False,shadow=False):
    face=font(size,weight,serif)
    if shadow:d.text((pos[0]+1,pos[1]+3),text,(15,22,12,150),face,anchor=anchor,stroke_width=2,stroke_fill=(26,26,18,130))
    d.text(pos,text,fill=c,font=face,anchor=anchor)
def sat(x):return min(1,max(0,x))
def ease(t):
    w=sat(t);return w*w*(3-2*w)
def loadnum(i):
    if i<138:return 'film',0
    if i<282:return 'orbit',i
    if i<348:return 'film',300
    if i<465:return 'film',400
    if i<661:return 'film',i
    if i<720:return 'film',660
    if i<948:
        k=720 if i<732 else 732+24*((i-732)//24)
        if 847<=i<929:
            k=max(n for n in (847,852,876,891,900,924)if i>=n)
            return 'orbit',k
        return 'film',k
    if i<1185:return 'film',i
    return ('film',1188 if i<1260 else 1260)
@lru_cache(14)
def get(folder,i):
    f=P/folder/('%04d.jpg'%i)
    if not f.is_file():raise RuntimeError(f)
    return cv2.cvtColor(cv2.imread(str(f)),cv2.COLOR_BGR2RGB)
def shot(i):
    frame=get(*loadnum(i))
    t=i/24
    z=1;cx=960;cy=540
    if i<138:z=1.155-.152*ease(i/138)
    elif 282<=i<348:z=1.01+.064*ease((i-282)/66);cx=1090
    elif 348<=i<465:z=1.01+.096*ease((i-348)/117)
    elif 661<=i<720:z=1+.055*ease((i-661)/59)
    elif 720<=i<948:z=1.026+.09*ease((i-720)/228)
    elif 1185<=i<1260:z=1+.055*ease((i-1185)/75)
    elif 1260<=i:z=1.066-.056*ease((i-1260)/150)
    if z!=1:
        M=np.array([[z,0,(1-z)*cx],[0,z,(1-z)*cy]])
        frame=cv2.warpAffine(frame,M,(1920,1080))
    return Image.fromarray(frame)
def grad(horizontal,start,end,high,tint=(7,26,20)):
    a=np.arange(W if horizontal else H)
    alpha=(np.clip((a-start)/(end-start),0,1)**1.35*high).astype('uint8')
    layer=Image.new('RGBA',(W,H),tint)
    layer.putalpha(Image.fromarray(alpha.reshape((1,W) if horizontal else (H,1))).resize((W,H)))
    return layer
shade=grad(False,757,1080,211)
left=grad(True,1310,0,244)
def marker(im,label,index=None):
    d=ImageDraw.Draw(im,'RGBA')
    d.rounded_rectangle((62,52,391,122),35,fill=(13,44,36,213))
    d.ellipse((90,78,108,96),fill='#ff8056')
    txt(d,(124,85),'同席',32,cream,'Bold')
    d.line((213,70,213,105),(232,236,224,130),2)
    txt(d,(235,85),'概念演示',31)
    if not label:return
    w=round(font(34,'Bold').getlength(label))+73+(66 if index else 0)
    x=1858-w
    d.rounded_rectangle((x,52,1858,122),35,fill=(255,250,237,239))
    if index:
        txt(d,(x+32,85),index,33,'#c94928','Black')
        d.line((x+87,71,x+87,103),'#e2c9ab',2)
    txt(d,(x+34+(74 if index else 0),84),label,34,green,'Bold')
def icon(im,x,y,k):
    d=ImageDraw.Draw(im,'RGBA')
    def coords(a,b):return round(x+a*k),round(y+b*k)
    def curve(p,w,c):
        d.line([coords(a,b) for a,b in p],fill=c,width=int(w*k),joint='curve')
    curve([(47*math.sin(a/40*pi),-26+14*math.sin(a/20*pi)) for a in range(82)],7,cream)
    d.pieslice((*coords(-58,-44),*coords(58,55)),0,180,orange)
    curve([(-61,5),(61,5)],7,cream)
    curve([(-15,61),(15,61)],6,cream)
def pulse(im,x,y,t):
    if 0<=t<=.63:
        d=ImageDraw.Draw(im,'RGBA')
        r=26+ease(t/.63)*159
        d.ellipse((x-r,y-r,x+r,y+r),fill=(255,248,230,int(66*(1-t/.63))),outline=(255,248,230,int(238*(1-t/.63))),width=8)
def titlecard(t):
    im=Image.new('RGB',(W,H),'#143d34')
    d=ImageDraw.Draw(im,'RGBA')
    for r in [753,802,870,972]:
        r+=int((t-56)*7)
        d.ellipse((960-r,515-r,960+r,515+r),outline=(255,250,221,17),width=2)
    offset=round(33*(1-ease((t-55.8)/.87)))
    icon(im,766,350+offset,1.39)
    txt(d,(899,325+offset),'同席',155,cream,'Black','lm',True)
    txt(d,(1048,458+offset),'T  O  N  G  X  I',30,'#eacfa4','Bold','mm')
    txt(d,(960,620),'你们聊，我来涮。',79,cream,'Bold','mm',True)
    d.line((907,727,1013,727),fill='#ef6c44',width=7)
    txt(d,(960,812),'D17  莫比乌斯队      /      生活方式主题 · 硬件赛道',37,'#ebdfc8','Medium','mm')
    txt(d,(960,895),'未来智能家居：让空间理解人的需求',34,'#d6d7be','Regular','mm')
    return im
def annotate(i):
    t=i/24
    im=shot(i)
    if i<138:
        im.paste(left,(0,0),left)
        d=ImageDraw.Draw(im,'RGBA')
        y=round(28*(1-ease(t/.7)))
        txt(d,(102,215+y),'D17   /   莫比乌斯队',39,'#ffcf9d','Bold')
        d.rounded_rectangle((105,286+y,212,294+y),4,orange)
        txt(d,(91,417+y),'吃火锅，',130,cream,'Black','lm',True)
        if t>=0:
            layer=Image.new('RGBA',(W,H))
            txt(ImageDraw.Draw(layer),(91,613+round(36*(1-ease(t/.68)))),'谁来看锅？',130,cream,'Black','lm',True)
            layer.putalpha(layer.getchannel('A').point(lambda a:round(a*(.84+.16*ease(t/.55)))))
            im.paste(layer,(0,0),layer)
        txt(d,(1835,88),'三维概念演示',32,green,'Bold','rm')
    elif i<282:marker(im,'B601-RS  智能餐桌机械臂')
    elif i<348:
        marker(im,'语音点菜模拟')
        amp=ease((t-11.76)/.32)
        if amp:
            panel=Image.new('RGBA',(864,171));d=ImageDraw.Draw(panel,'RGBA')
            d.rounded_rectangle((0,0,780,135),67,fill=(255,250,233,249))
            for k in range(11):
                v=(12+23*sin(k*pi/10))*(.68+sin(t*18+k*.83)*.38)
                d.rounded_rectangle((47+9*k,68-v,52+9*k,68+v),3,orange)
            txt(d,(177,64),'帮我涮一下茼蒿。',63,green,'Bold')
            im.paste(panel,(round(85*amp),550),panel)
    elif i<465:
        marker(im,'按登记匹配 A 盘')
        z=1.01+.096*ease((i-348)/117)
        pulse(im,960+300*z,540+28*z,t-18.67)
    elif i<532:marker(im,'夹稳篮柄','01')
    elif i<615:marker(im,'提篮越过锅沿','02')
    elif i<660:marker(im,'缓慢下放','03')
    elif i<720:marker(im,'入水计时  ·  还剩 %d 秒'%math.ceil(39.5-t),'04')
    elif i<847:marker(im,'演示计时不代表熟度')
    elif i<891:marker(im,'模拟有人伸手')
    elif i<929:marker(im,'移开后人工复核')
    elif i<948:marker(im,'已确认继续')
    elif i<1032:marker(im,'提篮沥水','05')
    elif i<1092:marker(im,'移向取餐托盘','06')
    elif i<1185:marker(im,'落稳后松夹退回','07')
    elif i<1260:
        marker(im,'交接完成','08')
        if t>49.48:
            d=ImageDraw.Draw(im,'RGBA')
            x=round(111-120*(1-ease((t-49.48)/.32)))
            d.rounded_rectangle((x,418,x+508,609),36,(13,55,43,237))
            txt(d,(x+47,468),'机械臂已退回',36,'#f9cb91','Medium')
            txt(d,(x+43,551),'请到托盘取篮',64,cream,'Bold')
    else:marker(im,'D17   莫比乌斯队')
    line=next((text for a,b,text in captions if a<=t<b),'')
    if not 282<=i<348 and not 1194<=i<1260:
        im.paste(shade,(0,0),shade)
        if line and t<55.73:txt(ImageDraw.Draw(im,'RGBA'),(960,965),line,54,cream,'Bold','mm',False,True)
    if t>=55.73:
        card=titlecard(t)
        u=ease((t-55.73)/.64)
        im=Image.blend(im,card,u)
        if line:txt(ImageDraw.Draw(im,'RGBA'),(960,976),line,48,cream,'Bold','mm',False,True)
    return im
def review():
    rows=[0,88,150,312,390,454,514,563,627,680,802,862,909,961,1007,1061,1126,1166,1216,1294,1370]
    sheet=Image.new('RGB',(1500,282*7))
    for j,i in enumerate(rows):
        try:a=annotate(i)
        except RuntimeError:continue
        a.thumbnail((500,282),Image.Resampling.LANCZOS)
        sheet.paste(a,(j%3*500,j//3*282))
    sheet.save(P/'edit.jpg',quality=96)
def encode(clean=False):
    out=video/('同席-无旁白版.mp4' if clean else '同席-概念演示.mp4')
    wav='music.wav' if clean else 'final.wav'
    ff=[imageio_ffmpeg.get_ffmpeg_exe(),'-nostdin','-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1920x1080','-r','24','-i','-', '-i',str(sound/wav),'-c:v','libx264','-threads','10','-preset','fast','-crf','16','-pix_fmt','yuv420p','-vf','scale=out_color_matrix=bt709','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-movflags','+faststart','-c:a','aac','-b:a','224k','-metadata','title=同席｜智能餐桌机械臂 · 三维概念演示','-metadata','artist=D17 莫比乌斯队',str(out)]
    writer=subprocess.Popen(ff,stdin=subprocess.PIPE)
    for i in range(1440):
        if i%120==0:print(i,flush=True)
        if clean:
            a=shot(i)
            if i>=1344:a=Image.blend(a,titlecard(i/24),ease((i-1344)/12))
            else:marker(a,None)
        else:a=annotate(i)
        writer.stdin.write(a.tobytes())
    writer.stdin.close();assert writer.wait()==0
if __name__=='__main__':
    if 'review' in sys.argv:review()
    else:encode('clean' in sys.argv)
