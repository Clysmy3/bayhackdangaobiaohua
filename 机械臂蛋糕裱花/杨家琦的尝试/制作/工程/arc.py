"""A common contour for the graphite study, the preview and the swept buttercream.
All local dimensions in millimetres. Designed cake decoration, not a fluid model."""
import numpy as np
from math import sin, cos, pi, radians
R=56.0
PITCH=22.75
L=26.6
C=11.1
SIDES=120
az=np.linspace(0,2*pi,SIDES,endpoint=False)[None,:]
def smooth(t):
 t=np.clip(t,0,1)
 return t*t*(3-2*t)
def ease(t,a,b):return smooth((t-a)/(b-a))
def interp(u,*pairs):
 x,y=np.asarray(pairs,dtype=float).T
 m=np.diff(y)/np.diff(x)
 d=np.r_[m[0],np.zeros(len(x)-2),m[-1]]
 for j in range(1,len(x)-1):
  if m[j-1]*m[j]>0:d[j]=2/(1/m[j-1]+1/m[j])
 i=np.clip(np.searchsorted(x,u,side='right')-1,0,len(x)-2)
 h=x[i+1]-x[i];v=(u-x[i])/h
 return (1+2*v)*(1-v)**2*y[i]+v*(1-v)**2*h*d[i]+v*v*(3-2*v)*y[i+1]+v*v*(v-1)*h*d[i+1]
def angle(k,x):return ((k-2)*PITCH+x-C)/R
def oncake(k,x,y):
 a=angle(k,x)
 r=R+y
 return np.stack([r*np.sin(a),r*np.cos(a)],axis=-1)
def profile(k,u):
 u=np.clip(np.asarray(u),0.,1.)
 x=L*u
 f=interp(u,(0.,.007),(.012,.236),(.045,.516),(.16,.90),(.275,1.),(.36,.986),(.53,.818),(.695,.512),(.855,.218),(.966,.059),(1.,.002))
 g=interp(u,(0.,.01),(.02,.313),(.063,.641),(.173,.939),(.28,1.),(.385,.961),(.575,.665),(.725,.356),(.872,.141),(.965,.042),(1.,.003))
 return x,f*(9.2+.13*np.sin(3.2+k*4)),g*(11.9+.29*np.sin(k*5))
def surface(k,u,alpha):
 x,w,h=profile(k,u)
 a=alpha+.082*np.sin(u*3.53+k*.72)-.082*u+.021*np.sin(7*u+k)
 across=np.cos(a)
 top=np.maximum(0.,np.sin(a));bottom=np.maximum(0.,-np.sin(a))
 # The top of a soft fan spreads and the flutes fold over in pairs.
 phase=5*(alpha-pi/2)+.20*np.sin(4*alpha+1.14*k)+.13*np.sin(8*u+alpha)
 grooves=(np.sqrt(.008+np.sin(phase)**2)-.089)/.915
 # Piped shoulders fold over themselves. The lowest two fins form the rim.
 groove2=(np.sqrt(.005+np.sin(2*phase)**2)-.07)/.933
 fan=1.-.405*grooves-.071*groove2
 y=w*across*(.79+.21*fan)+.29*w/9*np.sin(4.7*u+2.36*k)
 z=h*(.22+top**.66*(.89*fan-.11)-.32*bottom**.48)+.52*u**9+.099*np.sin(u*16+alpha*4+k)*top+.03*np.sin(u*35+alpha*14+k)*top
 # The head has a subtle scallop at the starting rim.
 x=x+(.0207*y*y-.177*z-1.58*(fan-.70)*np.minimum(1.,w*.4))*(1-u)+.1*top*np.sin(4*k+6*u)*w/9
 xy=oncake(k,x,y)
 return np.concatenate([xy,z[...,None]],axis=-1)
def outline(k,n=230):
 u=np.linspace(0,1,n)
 return np.vstack((surface(k,u,np.pi)[:,:2],surface(k,u[::-1],0)[:,:2]))
def axis(k,u,d):
 a=np.arccos(np.clip(d,-1,1));return surface(k,u,a)[...,:2]
def motion(t):
 # The outlet rises as the head swells and accelerates only as pressure decays.
 return float(interp(np.clip(t,0.,1.),(0.,.093),(.077,.102),(.14,.125),(.218,.165),(.328,.239),(.425,.308),(.53,.424),(.647,.571),(.81,.796),(1.,1.)))
def tool(k,t):
 u=motion(t)
 a=angle(k,L*u)
 tilt=radians(27.-9*ease(t,.00,.38)+11*ease(t,.39,.86))
 alpha=-a
 twist=radians(-4.-14*ease(t,.12,.89)+1.4*sin(k))-.65*alpha
 z=4.51+7.32*ease(t,.018,.385)-7.32*ease(t,.426,.965)+.20*ease(t,.704,.99)
 if k==4:z+=.64
 x=L*u+.4+1.0*ease(t,.08,.43)-1.1*ease(t,.49,1)
 xy=oncake(k,x,.2*sin(5*t+k))
 p=np.array([*xy,z])
 def rz(b):return np.array([[cos(b),-sin(b),0.],[sin(b),cos(b),0.],[0.,0.,1.]])
 def ry(b):return np.array([[cos(b),0.,sin(b)],[0.,1.,0.],[-sin(b),0.,cos(b)]])
 rot=rz(alpha)@ry(-tilt)@rz(twist)
 return p,lastrot(t) if k==4 else rot
def lastrot(t):
 # The wrist rotates clear of the top camera before the fifth shell.
 a=radians(81-10*ease(t,.08,.87));b=radians(49.-6*ease(t,.01,.35)+7*ease(t,.4,.95))
 c=radians(-111.-5*float(np.clip(t,0,1)))
 def rz(y):return np.array([[cos(y),-sin(y),0],[sin(y),cos(y),0],[0,0,1.]])
 return rz(a)@np.array([[cos(b),0.,sin(b)],[0.,1.,0.],[-sin(b),0.,cos(b)]])@rz(c)
def geo(k,t):
 if t<=0.:return
 n=152;u=(.5-.5*np.cos(np.linspace(0,np.pi,n)))[:,None]
 if t>=1.034:return surface(k,u,az)
 # A soft fan of cream fills an increasingly wide footprint. The angle at
 # the lip changes independently of deposition at the base of the shell.
 puff=ease(t,-.014,.26)*(1-ease(t,.36,.814))
 progress=motion(t)+.155*puff
 # A small overshoot underneath the lip rounds the base as the flutes fold.
 a=u*progress;v=surface(k,a,az)
 peak=interp(np.clip(t,0,1),(0.,.10),(.035,.27),(.109,.45),(.188,.67),(.251,.799),(.345,.971),(.429,1.),(.691,1.),(1.,1.))
 opening=interp(np.clip(t,0,1),(0.,.254),(.062,.525),(.127,.749),(.201,.903),(.314,.963),(.409,1.),(1.,1.))

 c0=oncake(k,2.86,0)
 v[:,:,:2]=v[:,:,:2]*opening+(1-opening)*c0
 # A rounded leading edge rolls back over the previous tail. The back of
 # this fold is already resting on the cake when the second ridge rises.
 head=1.-ease(t,.331,.816)
 direct=angle(k,L*a)
 nx=np.cos(direct);ny=-np.sin(direct)
 shift=(1.22*head+.46*puff)*ease(t,.005,.16)*np.sin(np.pi*u)**1.65
 shift=shift+.93*puff*ease(u,.36,.91)*np.maximum(0,-np.sin(az))
 shift+=.77*puff*(1.-np.cos(az*2))*.5*ease(u,.07,.4)
 v[:,:,0]-=shift*nx;v[:,:,1]-=shift*ny
 v[:,:,2]*=peak
 v[:,:,2]+=puff*(.10*np.sin(np.pi*u)**1.8)*np.maximum(v[:,:,2],0)
 # Match the throat of the steel star, then reduce the connected area
 # through the final, much faster, draw of the tail.
 p,r=tool(k,t)
 flow=ease(t,-.047,.133)*(1.-ease(t,0.2060,1.))
 flow*=1.-.411*ease(t,.046,.306)*(1.-ease(t,.76,1.0))
 # The end of the sweep has the same winding as the nozzle cross section.
 # Align a radial guide with the star contour before turning towards the lip.
 rdir=np.r_[np.sin(angle(k,L*motion(t))),np.cos(angle(k,L*motion(t))),0.]
 phi=np.arctan2(rdir@r[:,1],rdir@r[:,0])
 aa=az+phi
 flute=1.-.536*(np.sqrt(.004+np.sin(aa*3)**2)-.063)/.939
 lip=np.stack([6.026*flute*np.cos(aa),6.026*flute*np.sin(aa),4.25*(1.-flute)],axis=-1)
 q=p+lip@r.T*flow**.49
 # The section passes through the diaphragm, the outlet never floats above the stream.
 q+=r[:,2]*(.597*flow+.10)
 w=ease(a,progress-min(progress*0.573,0.173),progress)*(1-ease(t,.980,1.034))
 # Fold from the flared skirt to the steel opening along a rounded path.
 phase=np.sin(np.pi*w)**1.03
 mid=v*(1.-w[...,None])+q*w[...,None]
 bottom=np.maximum(0,-np.sin(az))**.61
 lift=ease(t,.006,.254)*(1-ease(t,.43,.864))
 top=np.maximum(0,np.sin(az))**.52
 lobe=1.-.11*np.sin(az*3)**2
 b=(bottom*.72+.28)*lift*phase*lobe
 mid[:,:,0]+=b*1.52*nx;mid[:,:,1]+=b*1.52*ny;mid[:,:,2]-=b*2.11
 mid[:,:,2]+=top*phase*lift*.40
 mid[:,:,0]+=.39*lift*np.cos(az)*phase*np.sin(direct)
 mid[:,:,1]+=.39*lift*np.cos(az)*phase*np.cos(direct)
 # Surface tension rounds the front of the mound at the cake. Limit the
 # narrow metal end to the open section on screen.
 mid[:,:,2]+=np.maximum(0,.24-mid[:,:,2])*.28*np.sin(w*np.pi)
 # The six grooves turn towards the orifice at the neck. Gravity presses a
 # larger area of the bottom and sides onto the icing while the outlet rises.
 free=mid[:,:,2]-v[:,:,2]
 squash=np.clip(1.-v[:,:,2]/11.2,0.,1.)**.51
 flat=(1-ease(t,.66,.997))*ease(t,-.08,.183)
 mid[:,:,2]-=free*w*(1.-w)*squash*flat*1.38

 # Let the bottom flutes settle early, without moving the upper crest
 # or the point where the frosting exits the steel.
 spread=interp(np.clip(t,0.,1.),(0.,0.),(.08,.42),(.22,1.),(.32,.81),(.48,.62),(.68,.26),(.85,0.),(1.,0.))
 heel=np.maximum(0.,-np.sin(az))**.55
 bias=np.maximum(0.,np.sin(w*np.pi))**.78*spread*heel
 mid[:,:,0]+=bias*1.02*nx;mid[:,:,1]+=bias*1.02*ny
 mid[:,:,2]-=bias*np.maximum(mid[:,:,2]+.07,0.)*np.clip(1.38-1.36*w,0.,1.)*.65
 # Mounding from the centre out over the footprint, then a long tail.
 swelling=spread*np.sin(np.pi*u)**.9*np.maximum(np.cos(az)*np.cos(az),0.)
 mid[:,:,0]+=swelling*.35*np.cos(az)*np.sin(direct)
 mid[:,:,1]+=swelling*.35*np.cos(az)*np.cos(direct)
 # Last turn up into the star. A small, damped ridge stays against the board.
 comp=ease(t,.01,.22)*(1-ease(t,.56,.9)) * np.maximum(0,1.-w)
 inner=(.73-.45*np.sin(az)) * np.sin(np.pi*u)**1.4 * comp
 mid[:,:,0]+=1.08*inner*nx
 mid[:,:,1]+=1.08*inner*ny
 # Settle the fluted footprint. As the pressure drops, the low lip narrows
 # into one point supported by the frosting already on the board.
 floor=ease(t,.006,.226)*(1.-ease(t,.595,.96))
 low=1.-ease(mid[:,:,2],.06,3.41)
 angle0=angle(k,L*a)
 bulge=.65*floor*low*np.maximum(np.sin(np.pi*u),0.)**.56
 mid[:,:,0]+=bulge*np.sin(angle0)*np.cos(az)
 mid[:,:,1]+=bulge*np.cos(angle0)*np.cos(az)
 mid[:,:,2]-=np.maximum(mid[:,:,2]-.03,0.)*low*floor*.35
 return mid
def spin(k,t,lift=0):
 p,r=tool(k,t);p[2]+=lift
 m=np.eye(4);m[:3,:3]=r;m[:3,3]=p*.001
 return m
