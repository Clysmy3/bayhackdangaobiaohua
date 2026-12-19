"""Restore the *inputs* from the two credited originals and split pairs."""
import shutil
from pathlib import Path
import os
from PIL import Image
import json
T=Path(os.environ['T']);D=T/'制作'
Path('img').mkdir(exist_ok=True)
for src,n in [('01-双人定妆原图.png','actors'),('02-旧册展开原图.png','open')]:
 if not Path('img',n+'.png').exists():shutil.copy2(D/src,'img/'+n+'.png')
for n in ['actors','open','pick','picked','macro','macroA','macroB']:
 a=Image.open('img/'+n+'.png')
 for side,x,y in [('L',0,a.width//2),('R',a.width//2,a.width)]:
  p=Path('img')/(n+side+'.png')
  if not p.exists():a.crop((x,0,y,a.height)).save(p)
for folder in ['motion','arm','render','vid','sample','test','tracks','sound','review']:
 Path(folder).mkdir(exist_ok=True)
for f in (D/'提示词'/'动态镜头').glob('*.json'):
 p=Path('motion')/f.name
 if not p.with_suffix('.done').exists():shutil.copy2(f,p)
