"""Lossless transparent titles for use in an editor without the production fonts."""
from pathlib import Path
from timeline import T,U,H,font_layer,u8
import cv2 as cv,numpy as np,shutil
folder=T/'制作'/'字幕图层';folder.mkdir(exist_ok=True)
for name,typ in [('01-年代','era'),('02-片名','main'),('03-队名','footer')]:
 a=font_layer(typ)
 if typ=='main':
  # Title and its light scrim as one straight-alpha overlay.
  a=a.astype('f')/255.
  y,x=np.ogrid[:520,:940];mask=np.clip((1.-(x/940.)**1.8)*(1.-(y/520.)**2),0,1)
  region=a[:520,:940,:]
  opacity=region[:,:,3]
  comp=opacity+(1.-opacity)*mask*.4
  region[:,:,:3]=region[:,:,:3]*opacity[:,:,None]/np.maximum(1e-6,comp[:,:,None])
  region[:,:,3]=comp
  a=u8(np.rint(a*255))
 cv.imwrite(str(folder/(name+'.png')),a,[cv.IMWRITE_PNG_COMPRESSION,7])
d=T/'制作'/'机械臂动作';d.mkdir(exist_ok=True)
for fn,out in [('route.csv','B601-RS-动画关节角.csv'),('validated.json','B601-RS-几何检查.json')]:
 shutil.copy2(Path('arm')/fn,d/out)
