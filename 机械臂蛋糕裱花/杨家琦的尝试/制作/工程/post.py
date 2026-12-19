from pathlib import Path
import os,math,shutil,sys,json,functools
import cv2 as cv,numpy as np
from PIL import Image,ImageDraw,ImageFont
from sketch import put,u8,resize,blur
import sketch,interface as ui,arc
T=Path(os.environ['T'])
D=T/'首尾帧'
E=T/'制作'
D.mkdir(exist_ok=True)
U=2048;V=1152;A=836;B=941
cv.setNumThreads(1)
@functools.lru_cache(maxsize=36)
def raw(name):return cv.imread(f'img/{name}.png',cv.IMREAD_COLOR)
def pic(name):return raw(name).copy()
@functools.lru_cache(maxsize=64)
def lay(group,num):
 f='render/%s/%04d'%(group,num)
 return cv.imread(f+'.png',-1),json.load(open(f+'.json'))
def box(im,pts,v=255,feather=1.):
 mask=np.zeros(im.shape[:2],'uint8');cv.fillPoly(mask,[np.int32(pts)],v,lineType=cv.LINE_AA)
 return blur(mask,feather) if feather>0 else mask
def shade(bg,mat,color=(.38,.46,.52),power=1.):
 p=mat.astype('f')*(float(power)/255.)
 for i,k in enumerate(color):bg[:,:,i]=cv.convertScaleAbs(cv.multiply(bg[:,:,i].astype('f'),1.-k*p))
def eshadow(im,center,diam,strength=.34,sd=6,angle=0):
 x,y=np.round(center).astype(int);w,h=np.round(diam).astype(int)
 X=max(0,x-w-round(sd*3));Y=max(0,y-h-round(sd*3))
 patch=im[Y:y+h+round(sd*3),X:x+w+round(sd*3)]
 if patch.size<2:return
 ma=np.zeros(patch.shape[:2],'uint8')
 cv.ellipse(ma,(x-X,y-Y),(w,h),angle,0,360,238,-1,cv.LINE_AA)
 if sd>4:ma=resize(blur(resize(ma,max(3,ma.shape[1]//4),max(3,ma.shape[0]//4)),sd/4),ma.shape[1],ma.shape[0])
 else:ma=blur(ma,sd)
 shade(patch,ma,(.91,1,.95),strength)
def paste(bg,fg,x,y,strength=1,level=1.,add=0,feather=.0,limit=None):
 x=round(x);y=round(y)
 h,w=bg.shape[:2];yy=max(0,y);xx=max(0,x)
 edge=min(y+fg.shape[0],h);right=min(x+fg.shape[1],w)
 if edge<=yy or right<=xx:return bg
 s=fg[yy-y:edge-y,xx-x:right-x];base=bg[yy:edge,xx:right]
 col=s[:,:,:3].astype('f')*np.float32(level)+np.float32(add)
 a=s[:,:,3].astype('f')*(strength/255)
 if feather:
  col=blur(col,feather);a=blur(a,feather)
 if limit is not None:a*=limit[yy:edge,xx:right]/255.
 base[:]=u8(base+(col-base)*a[:,:,None]);return bg
def scale_alpha(im,r,sigma=0):
 w,h=[max(1,round(r*c)) for c in im.shape[:2][::-1]]
 if sigma<=0 and abs(r-1)<.001:return im
 if sigma<.35:return resize(im,w,h)
 x=im.astype('f');x[:,:,:3]*=x[:,:,3:]/255
 x=blur(cv.resize(x,(w,h),interpolation=cv.INTER_AREA if r<1 else cv.INTER_LINEAR),sigma)
 x[:,:,:3]*=255./np.maximum(1,x[:,:,3:]);return u8(x)
def place(bg,fg,src,dest,scale=1.0,sigma=0.,**kwargs):
 x,y=np.float32(dest)-np.float32(src)*scale
 return paste(bg,scale_alpha(fg,scale,sigma),x,y,**kwargs)
def grade(im,gain=(1.,1.,1.),lift=(0.,0.,0.)):
 return u8(im.astype('f')*np.float32(gain)+np.float32(lift))
def lens(im,amount=.18,r=.64):
 return cv.addWeighted(im,1.+amount,blur(im,r),-amount,0)
def split(a,b,line=0):
 left=resize(a,1024,V);right=resize(b,1024,V)
 out=np.hstack([left,right])
 if line>0:out[:,1023:1025]=u8(out[:,1023:1025]*.24+np.array([178,198,211])*.76)
 return out
def get(name,subs=None):
 if subs is not None:return subs.copy()
 return pic(name)
def rear(im,opt='book',arm=0):
 # Robot partially behind the shoulder and the white cake.
 img,meta=lay('table',arm)
 a=img[:,::-1].copy()
 src=np.float32([a.shape[1]-1-meta['base'][0],meta['base'][1]])
 early=opt in ['book','book2']
 if early:
  base=(204,620);scale=.462
  edge=[[0,0],[456,0],[356,169],[316,243],[283,340],[269,399],[250,457],[237,470],[231,489],[212,522],[206,543],[210,562],[211,585],[200,601],[197,644],[98,643],[108,627],[141,614],[165,605],[169,591],[146,583],[111,578],[111,531],[80,525],[0,520]]
 else:
  base=(190,543);scale=.384
  edge=[[0,0],[237,0],[209,90],[202,201],[177,257],[178,342],[189,377],[197,414],[212,441],[220,457],[195,487],[186,510],[182,558],[85,559],[121,538],[151,526],[170,513],[167,497],[120,483],[116,426],[83,417],[0,416]]
 matte=box(im,edge,255,3.6)
 sh=im.copy()
 eshadow(sh,base,(round(172*scale),round(34*scale)),.35,6)
 place(sh,a,src,base,scale,2.36 if early else 2.62,level=(.82,.86,.915),add=(14,14,14))
 cv.blendLinear(sh,im,matte.astype('f')/255.,1.-matte.astype('f')/255.,im)
 return im
origQ=[[162,807],[461,780],[552,846],[209,878]]
albumQ=[[1108-836,755],[1420-836,767],[1340-836,840],[988-836,817]]
def recordL(im,q=0):
 im=im.copy()
 c=im.copy();put(c,origQ,q,1.,2,.55)
 # preserve hand and the graphite point
 f=np.clip((np.min(im[:,:,:3],axis=2).astype('f')-43)/37.,0.,1.)
 p0=blur(f,.82)
 return cv.blendLinear(c,im,p0,1-p0)
def recordR(im,alpha=1,q=1,quad=albumQ):
 c=im.copy()
 put(c,quad,q,1.06,2,.5)
 return cv.addWeighted(c,alpha,im,1.-alpha,0.)
def opening(n=0):
 L=recordL(pic('openL' if n else 'actorsL'),n)
 R=pic('openR' if n else 'actorsR')
 if n:R=recordR(R)
 return split(L,rear(R))
def cornerL(im):
 put(im,[[-84,835],[153,819],[300,906],[57,942]],1,.77,1,.56)
 return im
def cornerR(im):
 put(im,[[-69,662],[74,646],[193,670],[45,699]],1,.67,1,.7)
 return im
tabq=np.float32([[1080,596],[1477,610],[1414,843],[986,812]])-[836,0]
fulltab=np.float32([[198,449],[995,449],[1018,925],[181,925]])
def tablet(im,confirm=False,icons=True,n=None,quad=None):
 if n is None:n=5 if confirm else 4
 if quad is None:quad=tabq.copy()
 mask=cv.inRange(im,(90,90,89),(216,217,216))
 b,g,r=cv.split(im.astype('f'))
 mask=cv.bitwise_and(mask,((r-b<14)&(b-g>=-6)).astype('uint8')*255)
 mask=blur(mask,.85)
 ui.place(im,ui.frame(n,int(confirm),icons=icons),quad,mask)
 return im
def selection(n=0):
 name='picked' if n else 'pick'
 L=cornerL(pic(name+'L'))
 R=rear(pic(name+'R'),'tap',48 if n else 0)
 return split(L,tablet(cornerR(R),n))
def shell(im,grp,count,mid,factor,old=False,force=None,shadow=True):
 layer,meta=lay(grp,count);src=np.float32(meta['cake'])
 x,y=mid
 r=factor
 a=scale_alpha(layer,r,sigma=.46 if grp=='iced' else .59)
 o=np.rint(np.float32(mid)-src*r).astype(int)
 if force is not None:
  iy,ix=np.where(a[:,:,3]>100);right=np.max(ix)
  ays=iy[ix>right-5]
  t=np.r_[right,int(np.median(ays))]
  o=np.int32(force)-t
 if shadow:
  h,w=a.shape[:2]
  edge=np.zeros(im.shape[:2],'uint8')
  ma=cv.warpAffine(a[:,:,3],np.float32([[1,0,o[0]+r*11],[0,1,o[1]+r*10]]),im.shape[1::-1])
  shade(im,blur(ma,max(1.,7.*r)),(.85,.84,.79),.44)
  ma2=cv.warpAffine(a[:,:,3],np.float32([[1,0,o[0]-r*4],[0,1,o[1]+r*3.3]]),im.shape[1::-1])
  shade(im,blur(ma2,max(1.,2.15*r)),(.77,.80,.74),.48)
 if old:paste(im,a,*o,level=(.684,.77,.988),add=(4,3,2))
 else:paste(im,a,*o,level=(.85,.872,.978),add=(4,5,7))
 return im
def armclose(im,dest,n=211,ratio=.827):
 b,m=lay('wrist',n)
 eshadow(im,(dest[0]-30,dest[1]+7),(54,9),.27,7,3.)
 place(im,b,m['noz'],dest,ratio,.7,level=(.92,.936,.95),add=(8,9,10))
 return im
def close(n=0):
 name='macroB' if n else 'macroA'
 a=pic(name+'L');b=pic(name+'R')
 k=4 if n else 1
 x,y=(671,798) if n else (350,786)
 s=.579
 for i,im in enumerate([a,b]):
  shell(im,'curl',k,(416,828),s,old=i==0,force=(x,y+5))
 armclose(b,(x+5,y-3),743,.595 if n else .64)
 return split(a,b)
@functools.lru_cache(maxsize=10)
def rig_patch(which='parked',n=0,r=.696):
 im,meta=lay(which,n);base=np.float32(meta['base'])
 return scale_alpha(im,r,1.13),base,np.float32(meta['pump'])
def parked(bg,which='parked',n=0,r=.68,x=220,y=729):
 a,base,pump=rig_patch(which,n,r)
 xy0=np.int32([x,y]-base*r)
 px,py=np.int32(xy0+pump*r)
 # soft ambient and local contact shadows
 eshadow(bg,(x+47,y+3),(167*r,35*r),.31,17)
 eshadow(bg,(x,y+5),(147*r,35*r),.56,5.)
 eshadow(bg,(px+43,py+7),(165*r,32*r),.25,12,-3)
 eshadow(bg,(px+4,py+9),(150*r,33*r),.54,6,-4)
 eshadow(bg,(x+122,y+20),(235*r,30*r),.105,24,-3)
 place0=paste(bg,a,*xy0,level=(.81,.855,.904),add=(9,9,9))
 return place0
heroQ=np.float32([[1132,777],[1430,784],[1395,875],[1050,858]])
smileQ=np.float32([[1109,765],[1437,778],[1400,868],[998,852]])
def hero(source=None,q=0.,n=5,frame=0,track=None,zoom=0):
 im=get('smile' if q>.56 else 'hero',source)
 Q=heroQ*(1.-q)+smileQ*q if track is None else track
 im=parked(im,'parked',frame)
 shell(im,'iced',n,(766,668),.258)
 put(im,Q,1,.99,2,.42)
 return crop_hero(im,zoom)
def crop_hero(im,zoom):
 z=1.+float(zoom)
 scale=U/1672*z
 m=np.float32([[scale,0,U/2.-766*scale],[0,scale,V/2.-470*scale]])
 # Extra breathing space at the left edge is all out-of-focus set.
 X=(np.arange(U,dtype='f')-m[0,2])/scale;Y=(np.arange(V,dtype='f')-m[1,2])/scale
 X=np.where(X<240,240*(X+70.)/310.,X)
 return cv.remap(im,*np.meshgrid(X.astype("f"),Y.astype("f")),interpolation=cv.INTER_LANCZOS4,borderMode=cv.BORDER_REPLICATE)
def halftime():
 # Camera match on the third, extended paper fills the nearer field of view.
 right=hero(n=4)
 a=pic('workshop')
 # the paper's rear edge starts just behind the original cake rim
 scale=1.272
 m=np.float32([[scale,0,7],[0,scale,-27]])
 left=cv.warpAffine(a,m,(1024,V),flags=cv.INTER_LANCZOS4,borderMode=cv.BORDER_REFLECT101)
 put(left,[[873,761],[1175,761],[1175,846],[873,846]],1,1.04,2,.43)
 return split(left,right[:,1024:])
def gallery():
 d=D
 names=['她翻开家里的旧册','纸上的空位','她选花','确认构图','两只花嘴','同一个收腕动作','一半手稿，一半蛋糕','窗光落在完整的蛋糕上','接镜','传下来的一笔']
 items=[lambda:opening(0),lambda:opening(1),lambda:selection(0),lambda:selection(1),lambda:close(0),lambda:close(1),halftime,lambda:hero(),None,lambda:hero(q=1,zoom=.043)]
 ordered=[]
 for i,f in enumerate(items):
  j=i//2+1
  name=f'{j:02d}'+('-首帧-' if not i%2 else '-尾帧-')+names[i]+'.png'
  if i==8:shutil.copyfile(ordered[-1],d/name)
  else:
   im=lens(f(),.13,.61)
   assert im.shape==(1152,2048,3)
   cv.imwrite(str(d/name),im,[cv.IMWRITE_PNG_COMPRESSION,4])
  ordered.append(d/name)
  cv.imwrite(f'cover{i}.jpg',resize(cv.imread(str(d/name)),1184,666),[1,95])
 print('created',len(ordered),'shots')
if __name__=='__main__':
 gallery()
