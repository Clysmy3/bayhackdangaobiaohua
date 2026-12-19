from PIL import Image,ImageOps,ImageDraw,ImageFont
import sys,glob,os
def make(args,cols=3,w=400,h=430,dest='preview.jpg'):
 items=[p for f in args for p in sorted(glob.glob(f) or glob.glob('img/'+f+'.png'))]
 if not items:raise ValueError(args)
 font=ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',15,index=2)
 im=Image.new('RGB',(w*cols,(h+24)*((len(items)+cols-1)//cols)),(32,32,34));dr=ImageDraw.Draw(im)
 for n,f in enumerate(items):
  p=Image.open(f);p.thumbnail((w-2,h),Image.Resampling.LANCZOS)
  x=n%cols*w;y=n//cols*(h+24);pos=(x+(w-p.width)//2,y+(h-p.height)//2)
  im.paste(p,pos,p.getchannel('A') if 'A' in p.getbands() else None)
  dr.text((x+5,y+h),f.replace('img/','').replace('.png','').replace('render/','').replace('vid/','')[-28:], font=font, fill='#e5ddc9')
 im.save(dest,quality=93)
if __name__=='__main__':make(sys.argv[4:],*map(int,sys.argv[1:4]))
