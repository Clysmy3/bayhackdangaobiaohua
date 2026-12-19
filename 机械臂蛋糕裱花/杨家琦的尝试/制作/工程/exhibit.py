"""Create two fine-grained Mandarin lower thirds for the 1080p projection cut."""
from pathlib import Path
from PIL import Image, ImageDraw,ImageFilter
import os
import numpy as np
from interface import face
import cv2 as cv
T=Path(os.environ['T'])
D=T/'制作'/'人物近景'
D.mkdir(exist_ok=True,parents=True)
W,H=2048,1152
def subtitle(i,s):
 rgba=Image.new('RGBA',(W,H))
 y,x=np.ogrid[:H,:W]
 # A feathered, low-contrast falloff underneath the letters only.
 y0=1043
 fade=.185*np.exp(-((x-W/2)/1780.)**4-((y-1143.)/164.)**2)
 strip=Image.new('RGBA',(W,H),(23,14,10,0))
 strip.putalpha(Image.fromarray((fade*255).astype('uint8')))
 rgba=Image.alpha_composite(rgba,strip)
 pencil=Image.new('RGBA',(W,H))
 font=face(50,'Sans','Medium')
 d=ImageDraw.Draw(pencil)
 d.text((W//2+1,y0+2),s,font=font,anchor='mm',fill=(12,8,4,235),stroke_width=3,stroke_fill=(29,21,15,180))
 rgba=Image.alpha_composite(rgba,pencil.filter(ImageFilter.GaussianBlur(2.7)))
 d=ImageDraw.Draw(rgba)
 d.text((W//2,y0-2),s,font=font,anchor='mm',fill=(255,252,243,255),stroke_width=2,stroke_fill=(54,43,35,219))
 rgba.save(D/f'字幕-{i}.png',optimize=True)
if __name__=='__main__':
 for i,t in enumerate(['这张图，是我的祖辈画的。','今天，我添上最后一笔。'],start=1):subtitle(i,t)
