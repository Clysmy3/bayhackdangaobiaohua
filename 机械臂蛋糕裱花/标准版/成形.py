"""Parametric illustrations of a six-tooth star, shell and rosette.

The geometric front follows the die until pressure release. Behind the die,
material spreads onto the board and keeps its ridges. No fluid dynamics.
All local dimensions are in mm, output positions in metres above cake centre.
"""
from math import pi
import numpy as np
from 手法 import SIDES, R_OUT, N_TEETH, stroke, pose, SHELL_R

SUB=3
RELAX=6.
AZ=np.linspace(0,2*pi,SIDES,endpoint=False)
C,S=np.cos(AZ),np.sin(AZ)
def ridges(angle,depth=.55):
    # Slightly rounded peaks and deep V cuts, repeating once per tooth.
    return 1.-depth*(np.sqrt(np.sin(N_TEETH*angle*.5)**2+.004)-.063)/.939

def die():
    """Thin, folded stainless opening, tapering into a round base."""
    rings=[]
    for z,r,h,notch in [(0.,R_OUT,.55,2.34),(1.,R_OUT+.18,.48,2.08),
                         (3.,R_OUT+.5,.28,1.48),(6.5,R_OUT+1.0,.065,.3),
                         (9.,R_OUT+1.42,0.,0.),(28.,11.3,0.,0.),(33.,11.8,0.,0.)]:
        a=r*ridges(AZ,h)
        rings.append(np.stack([a*C,a*S,z+notch*(1.-ridges(AZ,1.))],axis=1))
    return np.array(rings)*.001

def faces(rows,sides=SIDES,caps=True):
    j=np.arange(sides)
    strip=np.stack([j,(j+1)%sides,sides+(j+1)%sides,j+sides],axis=1)
    f=(strip[None,:,:]+sides*np.arange(rows-1)[:,None,None]).reshape(-1,4).tolist()
    if caps:f.extend([j[::-1].tolist(),(j+(rows-1)*sides).tolist()])
    return f

def interp(u,*pairs):
    # Monotone cubic Hermite interpolation without a Blender SciPy dependency.
    x,y=np.asarray(pairs,dtype=float).T
    m=np.diff(y)/np.diff(x)
    d=np.r_[m[0],np.zeros(len(x)-2),m[-1]]
    for j in range(1,len(x)-1):
        if m[j-1]*m[j]>0:d[j]=2/(1/m[j-1]+1/m[j])
    i=np.clip(np.searchsorted(x,u,side='right')-1,0,len(x)-2)
    h=x[i+1]-x[i]
    v=(u-x[i])/h
    return (1.+2*v)*(1.-v)**2*y[i]+v*(1.-v)**2*h*d[i]+v*v*(3.-2*v)*y[i+1]+v*v*(v-1.)*h*d[i+1]

def smooth_array(a):
    v=np.clip(a,0.,1.)
    return v*v*(3.-2.*v)

class Icing:
    def __init__(self,e):
        self.e=e
        self.times=np.arange(e['a']*SUB,e['b']*SUB+1)/SUB
        u=(self.times-e['a'])/(e['b']-e['a'])
        self.t=t=u[:,None]
        samples=np.array([stroke(e,s) for s in u])
        self.p=p=samples[:,6:7]
        self.pts=xyz=samples[:,:3]
        rotation=np.array([pose(q)[1] for q in samples])
        self.rot=rotation
        # The extrusion follows the six modelled flutes, including
        # the cutback between teeth. Taper as the pressure drops.
        profile=die()[0]*1000.
        spread=(np.minimum(1.,p*3.2)**.55)
        q=np.einsum('rij,kj->rki',rotation,profile)
        self.raw=xyz[:,None,:]+q*spread[:,:,None]
        self.raw[:,:,2]-=.07
        self.settled=self.make(e,samples)
        if e['row']==1:
            # Accumulation during the first squeeze fans out over the board.
            # The raised end retracts into the shoulder as we pull the tail.
            direction=np.arctan2(xyz[:,1:2],xyz[:,0:1])+pi/2.
            rise=self.settled[:,:,2]
            pad=np.maximum(0.,(1.-(np.maximum(0.,rise)/14.)**1.5))
            front=smooth_array((t-.015)/.20)*(1.-smooth_array((t-.36)/.20))
            self.pad=np.stack([np.cos(direction)*pad*front,np.sin(direction)*pad*front,np.zeros_like(pad)],axis=2)*.001
            # Keep corresponding teeth of the raw and compressed rings close
            # as the die moves across the cake. Reversed vertical projection
            # keeps the leading edge facing the direction of movement.
            a=np.arctan2(xyz[0,1],xyz[0,0])
            offset=int(round((a+pi/6)/(pi/3)))*(SIDES//6)
            self.raw=np.roll(self.raw,-offset,axis=1)
        elif e['row']==2:
            # Align the ring seam to the local normal as the spiral turns.
            # Resample the exact folded opening continuously around its rim.
            tangent=np.gradient(xyz[:,:2],axis=0)
            az=np.unwrap(np.arctan2(tangent[:,1],tangent[:,0]))
            idx=np.arange(SIDES)[None,:]+(az[:,None]+pi/2)*SIDES/(2*pi)
            base=np.floor(idx).astype(int)
            w=(idx-base)[:,:,None]
            rows=np.arange(len(xyz))[:,None]
            self.raw=(1.-w)*self.raw[rows,base%SIDES]+w*self.raw[rows,(base+1)%SIDES]
        self.settled[:,:,2]=np.maximum(-.13,self.settled[:,:,2])
        self.raw*=.001
        self.settled*=.001

    def make(self,e,samples):
        t=self.t
        twist=np.radians(samples[:,5:6])
        if e['row']==0:
            # At a fixed centre build a flared footprint, deeply ribbed walls
            # and a short peak. Slight twist of each ridge softens the fold.
            h=interp(t,(0,0),(.12,.5),(.4,3.5),(.63,7.8),(.80,11.0),(1.,14.3))
            angle=AZ+twist+.12*t**1.22
            r=interp(t,(0,6),(.09,8.7),(.215,10.2),(.35,10.78),(.50,10.4),
                     (.62,9.1),(.77,6.34),(.87,3.4),(.96,.84),(1.,.06))
            r=r*ridges(AZ,.48-.13*(1.-t)**3)
            # A tiny asymmetric break at the apex is left by pressure release.
            x=r*np.cos(angle)+samples[:,0:1]-.46*t**6
            y=r*np.sin(angle)+samples[:,1:2]+.38*t**5
            h=h+np.zeros_like(r)+.39*np.sin(pi*t)*np.cos(6.*AZ)
        elif e['row']==1:
            # Cross sections spread into a fat fan at the head then taper
            # into the tangential lift-off. The next head buries this seam.
            a=np.arctan2(samples[:,1:2],samples[:,0:1])
            # A gently domed fan shell, constricted as the wrist moves on.
            # Project a fluted half-section onto the plate; unlike a circular
            # tube the footprint spreads more widely during the early squeeze.
            arc=interp(t,(0,-7.25),(.12,-4.4),(.25,-2.65),(.44,-1.25),
                       (.54,-1.1),(.69,-.7),(.89,-.15),(1.,0.))
            th=a+arc/SHELL_R
            r=interp(t,(0,.18),(.075,6.95),(.21,10.1),(.32,10.66),(.41,10.26),(.50,8.81),
                     (.62,6.38),(.75,3.83),(.86,2.15),(.945,.88),(1.,.065))
            # Broaden the face of the fan nearest the board. Three prominent
            # top crests correspond to the upper half of the six-point die.
            angle=AZ+pi/6+twist*.55-.034*np.sin(t*pi)
            side=np.cos(angle)
            # The upper half of the fluted opening flattens against the
            # cake. The lobes sweep from the rounded head to the thin tail.
            amp=np.clip(-np.sin(angle),0.,1.)
            fan=1.-.56*np.sqrt(.025+np.sin(3*AZ)**2)
            w=r*side*(.77+.23*fan)
            h=r*(.24+amp**.45*fan*1.235)
            h-=r*.32*np.maximum(np.sin(angle),0.)**.55
            h*=.75+.25*smooth_array(t/.32)
            h+=t**7*.58+.08*np.sin(6*AZ+e['k'])*amp
            # Fold a rounded leading edge back over the previously laid tip.
            th=th+(.014*w*w-.63*np.sin(t*pi)-.092*h*(1.-t))/SHELL_R
            cr=SHELL_R+w
            x=cr*np.cos(th)
            y=cr*np.sin(th)
        else:
            # Overlapping fluted coils, with a broad foot, a soft crest and a
            # taper that trails off along the final tangent of the spiral.
            xy=samples[:,:2]
            tangent=np.gradient(xy,axis=0)
            tangent/=np.linalg.norm(tangent,axis=1,keepdims=True)
            normal=np.stack([-tangent[:,1],tangent[:,0]],axis=1)
            az=np.unwrap(np.arctan2(tangent[:,1],tangent[:,0]))[:,None]
            angle=AZ+0.74*twist-.011*(az-az[0])+.03+.034*np.sin(3*az)
            r=(10.65+.51*np.sin(pi*t))*interp(t,(0,.007),(.032,.93),(.085,1.),(.758,1.),(.868,.847),(.943,.424),(.983,.114),(1.,.018))
            fold=ridges(AZ,0.468)
            # Tilt the crests inward, so adjacent turns overlap like folded silk.
            w=r*fold*(np.cos(angle)+0.3*np.sin(angle))
            x=xy[:,0:1]+w*normal[:,0:1]
            y=xy[:,1:2]+w*normal[:,1:2]
            u=(np.unwrap(np.arctan2(xy[:,1],xy[:,0]))[:,None]-np.radians(120.))/np.radians(752.)
            # Let the first coil rest on the surface; later turns sit on it.
            base=3.55+7.93*u+8.23*smooth_array((u-.19)/.73)+10.98*smooth_array((t-.829)/.171)
            h=base+r*0.98*fold*np.sin(angle)
            h*=smooth_array(t/.043)
            # Pinch to a tip as the spiral tightens. Rotate the last section
            # progressively into the vertical frame of the lifting nozzle.
            blend=smooth_array((t-.797)/.166)
            x=(1.-blend)*x+blend*(xy[:,0:1]+ridges(AZ,.42)*r*np.cos(AZ+twist))
            y=(1.-blend)*y+blend*(xy[:,1:2]+ridges(AZ,.42)*r*np.sin(AZ+twist))
            h=base*blend+h*(1.-blend)
            h+=.84*np.sin(t*9.2)*np.sin(pi*t)
        return np.stack([x,y,h],axis=2)

    def geometry(self,f):
        n=int(np.searchsorted(self.times,f,side='right'))
        if n<2:return None
        if f>=self.e['b']+RELAX:return self.settled
        dt=f-self.times[:n,None]
        a=self.settled[:n].copy()
        weight=smooth_array(dt/RELAX)
        if self.e['row']==1:
            weight=smooth_array(dt/5.)
            push=1.-smooth_array((f-self.e['a']-15)/13.)
            a+=self.pad[:n]*push*5.25
        if self.e['row']==0:
            # Accumulated cream first fans out under the die, then forms a peak.
            weight=smooth_array(dt/4.)
        # Keep the first tiny section planted. At the other end the last
        # thread narrows and separates from the mouth as the squeeze ends.
        weight=np.maximum(weight,smooth_array((.045-self.p[:n])/.045))
        return self.raw[:n]*(1.-weight[:,:,None])+a*weight[:,:,None]
