"""Fixed cake, six-point open-star tip. Dimensions mm, angles deg, time in frames.
All parameters describe a design animation. Never sent to a device.
"""
from math import pi, sin, cos, radians, degrees
import numpy as np

FPS=24
CENTER=np.array([.441,0.,.077])
SHELL_R=55.
R_OUT=6.25
N_TEETH=6
SIDES=96
PITCH=24.
NAMES=['星花','贝壳边','旋花']
PHASES=['接近','落嘴','起挤','成形','收压','离开','空移','退出','完成']

def soft(t):
    t=min(1.,max(0.,t))
    return t**3*(10.+t*(-15.+6.*t))

def ease(t,left,right):
    x=min(1.,max(0.,(t-left)/(right-left)))
    return x*x*(3.-2.*x)

def ramp(t,a=.18):
    if t>.5:return 1-ramp(1.-t,a)
    return (t*t/(2*a) if t<a else t-a/2)/(1.-a)

def radial(a):
    return np.array([cos(radians(a)),sin(radians(a))])

def turn(a):
    c,s=cos(radians(a)),sin(radians(a))
    return np.array([[c,-s,0],[s,c,0],[0,0,1.]])

def lean(a):
    c,s=cos(radians(a)),sin(radians(a))
    return np.array([[c,0,s],[0,1.,0],[-s,0,c]])

def events():
    out=[]
    f=72
    for row,(count,on,off,last) in enumerate([(5,30,23,72),(5,44,23,68),(1,146,0,124)]):
        for i in range(count):
            out.append(dict(id=len(out),row=row,k=i+1,n=count,name=NAMES[row],a=f,b=f+on))
            f+=on+(last if i==count-1 else off)
    return out,f

EVENTS,COUNT=events()
LAST=EVENTS[-1]['b']

def stroke(e,t):
    """[x, y, height above cake, lean, lean azimuth, axial twist, squeeze]."""
    row,k=e['row'],e['k']-1
    if row==0:
        # The star grows at one XY, finishes in a small peak after pressure falls.
        xy=48.*radial(241.-30.5*k)
        z=2.95+2.3*ease(t,.03,.47)+6.95*ease(t,.35,.84)+2.35*ease(t,.79,1.)
        tilt=0.
        yaw=0.
        twist=-9.+4.5*k
        p=ease(t,0,.23)*(1.-ease(t,.61,1.))*(.88+.12*sin(pi*t)**2)
    elif row==1:
        # Build a fan first, flatten it and accelerate into the tail.
        theta=-69.+k*23.9
        d=4.3*ease(t,.04,.53)+21.1*ease(t,.32,1.)
        a=theta+degrees(d/SHELL_R)
        xy=SHELL_R*radial(a)
        # The tool body leads the outlet along the tangent.
        z=7.7+7.4*ease(t,.045,.395)-9.55*ease(t,.405,.971)
        tilt=34.-9.*ease(t,0.,.42)+8.*ease(t,.45,.93)
        yaw=a+90.
        twist=5.1-10.2*ease(t,.17,.95)
        p=ease(t,0.,.185)*(1.-ease(t,.35,1.))**.94
    else:
        # A fluted swirl coils from outside in. The centreline orbits, while
        # the tool itself turns only through a short arc about its own axis.
        u=ramp(t,.13)
        a=120.+752.*u
        r=20.1*(1.-u)**.92+.35
        xy=r*radial(a)
        z=4.1+7.35*ease(t,0.,.112)+14.9*u+6.25*ease(t,.80,.999)
        tilt=4.2*sin(pi*u)**2
        yaw=a
        twist=-24.+48.*ease(t,.03,.96)
        p=ease(t,0,.074)*(1.-ease(t,.868,1.))*(.935+.065*sin(pi*u))
    return np.array([*xy,z,tilt,yaw,twist,p])

def pose(q):
    # A swing about the horizontal normal and an independent twist about the die.
    opt=turn(q[4]) @ lean(q[3]) @ turn(-q[4]) @ turn(q[5])
    return CENTER+q[:3]*.001,opt

# A rigid 24-degree adapter between holder and straight steel tip.
R_MOUNT=lean(PITCH)
TO_GRIP=np.array([0.,0.,.097])+R_MOUNT@np.array([.021,0.,.025])

def gesture(frame):
    for i,e in enumerate(EVENTS):
        if frame<e['a']:
            q1=stroke(e,0.)
            if i==0:
                q=q1.copy()
                u=soft((frame-6)/47.)
                q[:2]=np.array([-69.,82.])*(1.-u)+q1[:2]*u
                q[2]+=74.*(1.-soft((frame-32)/40.))
                return e,q,0 if frame<44 else 1
            prev=EVENTS[i-1]
            t=(frame-prev['b'])/(e['a']-prev['b'])
            q0=stroke(prev,1.)
            major=prev['row']!=e['row']
            v=soft((t-.06)/.88)
            q=q0+(q1-q0)*v
            q[4]=q0[4]+((q1[4]-q0[4]+180)%360-180)*v
            q[2]+=(43. if major else 10.65)*sin(pi*t)**2
            return (prev if t<.5 else e),q,5 if t<.34 else 6 if t<.66 else 1
        if frame<=e['b']:
            t=(frame-e['a'])/(e['b']-e['a'])
            lo=[.21,.19,.09][e['row']]
            hi=[.61,.43,.84][e['row']]
            return e,stroke(e,t),2 if t<lo else 3 if t<hi else 4
    q=stroke(EVENTS[-1],1.)
    q[2]+=75.*soft((frame-LAST)/42.)
    v=soft((frame-LAST-17)/53.)
    q[:2]+=v*np.array([-113.,-92.])
    q[5]-=31*v
    return EVENTS[-1],q,5 if frame<LAST+13 else 7 if frame<LAST+71 else 8
