from pathlib import Path
import post
from PIL import Image,ImageDraw
from interface import face
import hashlib
d=post.D;T=post.T
files=[list(d.glob(f'{j:02}-{k}帧-*.png'))[0] for j in range(1,6) for k in '首尾']
print([Image.open(f).size for f in files])
assert hashlib.sha256(files[7].read_bytes()).digest()==hashlib.sha256(files[8].read_bytes()).digest()
w=856;h=482;margin=28;g=12;y0=161;step=h+46
im=Image.new('RGB',(2*w+2*margin+g,y0+5*step+13),(28,29,29))
dr=ImageDraw.Draw(im)
dr.text((margin-5,20),'同一笔',fill='#fcf3e5',font=face(54,'Serif','SemiBold'))
dr.text((im.width-margin,75),'D17  莫比乌斯队     /     未来家居裱花',font=face(23,'Sans','Regular'),fill='#e0d2c5',anchor='rs')
dr.line((margin,108,im.width-margin,108),fill='#635b53',width=1)
for i,k in enumerate(['首 帧','尾 帧']):
 dr.text((margin+i*(w+g),115),k,font=face(21),fill='#dfc2a8')
for i,fp in enumerate(files):
 x=margin+(i%2)*(w+g);y=y0+i//2*step
 im.paste(Image.open(fp).resize((w,h),Image.Resampling.LANCZOS),(x,y))
 dr.text((x,y+h+4),fp.stem.split('-')[0]+'   '+fp.stem.split('-')[-1],font=face(19,'Sans','Regular'),fill='#e0d6c7')
im.save(T/'同一笔-首尾帧总览.jpg',quality=94,subsampling=0)
