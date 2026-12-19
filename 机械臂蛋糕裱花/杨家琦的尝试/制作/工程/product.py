"""Product cutaway. The nozzle, articulated arm, plunger, dish and shadows are a single 3-D pass."""
import os,sys,json,math,cv2 as cv,numpy as np
from functools import lru_cache
from pathlib import Path
from timeline import T,HW,U,H,finish,titles,resize,u8,grade,raw,blur,paste,crop,join,lens
import post
from mux import Write,sequence
cv.setNumThreads(1)
@lru_cache(maxsize=3)
def decor(which=1):
 ref=raw('hero')
 # Camera from the same countertop. The top few centimetres of the oak are out of focus.
 y,x=np.ogrid[0:H,0:U]
 length=H*.524+x*.010
 offset=y-length
 f=np.clip((offset+7)/13.,0.,1.).astype('f')[:,:,None]
 # A broad light patch on the pouring side gradually falls out of focus.
 if which==1:
  plate=resize(ref[306:620,0:898],U,642)
  plate=blur(plate,8.5)
 elif which==2:
  plate=resize(raw('tabfull')[0:347,40:1175],U,642)
  plate=blur(plate,5.7)
 else:
  plate=resize(ref[170:624,0:909],U,642)
  plate=blur(plate,6.8)
 bg=cv.copyMakeBorder(plate,0,H-642,0,0,cv.BORDER_REPLICATE)
 bg=grade(bg,(.955,.962,.94),(1.,2.,3.))
 # A perspective sample of actual timber, with restored high frequency wood grain.
 coords=np.array([[13,642],[471,655],[536,931],[4,934]],'f')
 matrix=cv.getPerspectiveTransform(coords,np.float32([[0,597],[U,611],[U,1241],[0,1193]]))
 table=cv.warpPerspective(ref,matrix,(U,H),flags=cv.INTER_CUBIC,borderMode=cv.BORDER_REPLICATE)
 table=grade(table,(.98,.95,.918),(7,10,13))
 details=raw('album')[1040:1328,101:1062]
 details=resize(details,U,H-570)
 sub=cv.cvtColor(details,cv.COLOR_BGR2GRAY)
 sub=(sub.astype('f')-blur(sub,2.3))*.6
 table[570:]=u8(table[570:]+sub[:,:,None])
 # The reflected softbox is warm and slightly overexposed.
 l=.12*np.exp(-((x-1584-1.24*(y-1011))/346.)**2)*np.clip((y-583)/336,0.,1.)
 table=u8(table*(1-l[:,:,None])+l[:,:,None]*[253,251,248])
 return u8(table*f+bg*(1-f))
def plate(k,which=1):
 out=decor(which).copy()
 im,m=post.lay('product',k)
 dy=round((im.shape[0]-H)*.5)
 im=im[dy:dy+H]
 # Use ray traced occlusion beneath the equipment, lift shadow density to the room.
 a=im[:,:,3:].astype('f')/255.
 alpha=a*(.78+.22*a)
 base=im[:,:,:3].astype('f')
 v=np.mean(base,axis=2,keepdims=True)
 pr=base*.91+.09*v
 color=pr*[.922,.937,.962]+[5.8,6.2,7.2]
 comp=u8(out+alpha*(color-out))
 return comp
def angle(k,which=1):
 a=plate(k,which)
 # Full height for a tabletop portrait. Extend only the out-of-focus kitchen above.
 m=post.lay('product',k)[1]
 z=.616
 wide=resize(a,round(U*z),round(H*z))
 top=H-wide.shape[0]-135
 left=round((wide.shape[1]-HW)/2.)-30
 view=wide[:,left:left+HW].copy()
 aux=raw('hero')[:320,106:778]
 aux=blur(resize(aux,HW,top+85),5.5)
 a=cv.copyMakeBorder(view,top,135,0,0,cv.BORDER_REFLECT101)
 if which==1:
  f=np.clip((np.arange(top+85)-top)/83,0,1)[:,None,None]
  a[:top+85]=u8(a[:top+85]*f+aux*(1.-f))
 # Protect against a straight reflected edge in the foreground.
 low=resize(raw('hero')[839:936,50:511],HW,196)
 v=np.clip((np.arange(196)-38)/109.,0.,1.)[:,None,None]
 a[-196:]=u8(low*v+a[-196:]*(1.-v))
 return a
def export():
 p=T/'制作'/'分轨'/'B601-RS-五枚贝壳全景.mp4'
 output=Write(p,U,H,None,15.625,16,'medium')
 for i,im in enumerate(sequence(lambda n:finish(plate(n),n+240),range(-38,337),4)):
  output.add(im)
  if i%50==0:print('product',i,flush=True)
 output.close()
if __name__=='__main__':
 if '--export' in sys.argv:export()
 else:
  for n in [-38,-28,-21,-14,-8,0,34,65,87,131,177,217,234,264,305,330]:
   if not Path('render/product/%04d.png'%n).is_file():continue
   cv.imwrite(f'sample/p{n:04d}.jpg',resize(plate(n),1140,641),[1,95])
   if n<=0:
    cv.imwrite(f'sample/z{n:04d}.jpg',resize(angle(n),576,648),[1,95])
