"""Actual-size A4 practice sheet using the XY projections of the film recipe."""
from pathlib import Path
import math
import numpy as np
from reportlab.lib.units import mm
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.pagesizes import A4
from 手法 import EVENTS, stroke

out=Path(__file__).resolve().parent.parent/'演示'/'裱花练习纸-A4.pdf'
out.parent.mkdir(exist_ok=True)
pdfmetrics.registerFont(TTFont('C','/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf'))
pdfmetrics.registerFont(TTFont('L','/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf'))
c=Canvas(str(out),pagesize=A4)
c.setTitle('一只花嘴，三种手法 · 等比例练习纸')
c.setAuthor('D17 莫比乌斯队')
c.setCreator('D17 莫比乌斯队')
c.setViewerPreference('PrintScaling','None')
ink='#452337'
red='#aa2c4e'
green='#217367'
mid='#82646a'
soft='#cebbb7'


def xy(x,y):return x*mm,(297-y)*mm


def text(x,y,msg,size=10,col=ink,right=False):
    pieces=[]
    for ch in msg:
        f='L' if ord(ch)<128 else 'C'
        if not pieces or pieces[-1][0]!=f: pieces.append([f,ch])
        else: pieces[-1][1]+=ch
    width=sum(pdfmetrics.stringWidth(t,f,size) for f,t in pieces)/mm
    if right: x-=width
    assert 9<x and x+width<201,(msg,x+width)
    o=c.beginText(*xy(x,y))
    o.setFillColor(HexColor(col))
    for f,t in pieces:
        o.setFont(f,size)
        o.textOut(t)
    c.drawText(o)


def line(a,b,col=soft,w=.22):
    c.setStrokeColor(HexColor(col))
    c.setLineWidth(mm*w)
    c.line(*xy(*a),*xy(*b))


def circle(a,r,col=soft,w=.23,solid=False):
    c.setStrokeColor(HexColor(col))
    c.setFillColor(HexColor(col))
    c.setLineWidth(mm*w)
    c.circle(*xy(*a),r*mm,stroke=1,fill=int(solid))


def route(points,col=red,mark=.8):
    for a,b in zip(points,points[1:]):line(a,b,col,.33)
    circle(points[0],mark,col,.2,True)
    i=int(.64*len(points))
    x,y=points[i]
    angle=math.atan2(y-points[i-1][1],x-points[i-1][0])
    for sign in (1,-1):
        a=angle+.52*sign
        line((x,y),(x-2.4*math.cos(a),y-2.4*math.sin(a)),col,.32)


text(14,18,'一只花嘴，三种手法',22)
text(196,17,'D17   /   莫比乌斯队     01',10,red,True)
line((14,24),(196,24))
text(14,33,'按实际大小 100% 打印，关闭适应页面。先核对标尺，再盖上烘焙油纸，在硬板上固定。',9.6)
text(14,44,'01   定点星花',13,red)
text(196,44,'垂直挤提，松压收尖',10,mid,True)
text(14,53,'02   贝壳边',13,red)
text(196,53,'斜挤厚头，向前压尾。下一枚从前一枚尾部起挤',10,mid,True)
text(14,62,'03   旋花',13,red)
text(196,62,'从外向内，边绕边提，收在中心',10,mid,True)
circle((105,148),75,mid,.3)
for e in EVENTS:
    points=[(105+s[1],148+s[0]) for s in (stroke(e,t) for t in np.linspace(0,1,181))]
    if e['row']==0:
        x,y=points[0]
        ring=[(x+(10 if k%2==0 else 5.5)*math.cos(k*math.pi/6),
               y+(10 if k%2==0 else 5.5)*math.sin(k*math.pi/6)) for k in range(13)]
        for a,b in zip(ring,ring[1:]):line(a,b)
        circle((x,y),.85,red,.2,True)
        text(x-1.1,y+4.8,str(e['k']),7.7,mid)
    else:
        route(points,green if e['row']==2 else red)
        if e['row']==1:
            x,y=points[0]
            circle((x,y),9.7,soft,.17)
            text(x-1,y-3,str(e['k']),8,mid)
text(14,234,'外圈直径 150 mm。实点为起挤位置，箭头为移动方向，浅色轮廓仅提示占位。',10)
text(14,243,'弧线上相邻起点约隔 22.9 mm，每枚向前约 25.4 mm。先做一枚，再连做五枚。',9.6,mid)
line((14,251),(196,251))
text(14,261,'花嘴型号 __________    材料 __________    温度 _______    日期 __________',10)
text(14,271,'鼓头饱满 ____ / 5      齿纹清楚 ____ / 5      尾部收细 ____ / 5      搭接完整 ____ / 4',10)
for i in range(11):
    line((14+i*5,283),(14+i*5,283-(4 if i%2==0 else 2)),ink,.26)
line((14,283),(64,283),ink,.26)
text(70,284,'50 mm 标尺',9,ink)
text(196,284,'原型试料不食用    /    手工练习用',9,red,True)
c.showPage()
c.save()
