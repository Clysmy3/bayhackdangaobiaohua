"""Swept, closed petals in the rotating cake frame. Millimetres inside the model.

Each ring starts at the instantaneous slit. A short, local shape interpolation
suggests settling and a curled edge. This is an illustration, not a CFD solver.
"""
from math import pi
import numpy as np
from 手法 import CENTER, LIP, BEVEL, SLOT, free_span, SPANS, stroke, pose, zrot

SIDES = 40
SUB = 4
SETTLE = 5.5  # picture frames
# The full steel nozzle is shared with the offline intersection check.
def nozzle_sections():
    angle = np.linspace(0.,2*pi,64,endpoint=False)
    v = (.5-.5*np.cos(angle))[:,None]
    side = np.sin(angle)[:,None]
    # Rounded teardrop, with the wider end nearest the cake.
    w = np.sign(side)*np.abs(side)**.57 * (.38+1.55*(1.-v))
    face = v*LIP + w*np.array([0.,1.,0.])
    # Round back of the die, tilted up from the tangent plane.
    back = np.array([-40.,0.,21.]) + 10.8*(side*np.array([0.,1.,0.])
                     +(2*v-1)*np.array([.313,0.,.94975]))
    axis = np.array([-.95,0.,.312])
    b = face + 1.8*axis
    rings = [face, b]
    for t in (.12,.34,.62,.94,1.):
        rings.append(b*(1-t)+back*t)
    return np.array(rings)*.001

def faces(count,sides=SIDES,caps=True):
    idx = np.arange(sides)
    loop = np.stack([idx,idx+sides,(idx+1)%sides+sides,(idx+1)%sides],axis=1)
    chain = (loop[None,:,:]+np.arange(count-1)[:,None,None]*sides).reshape(-1,4).tolist()
    if caps:
        chain += [idx.tolist(), (idx[::-1]+(count-1)*sides).tolist()]
    return chain

def sample(event, frame):
    t = (frame-event['a'])/(event['b']-event['a'])
    q = stroke(event,t)
    heel,orientation = pose(q)
    to_local = zrot(q[5])
    return np.r_[to_local@((heel-CENTER)*1000.),to_local@orientation@LIP,
                 to_local@orientation[:,1],q[6],q[2]+q[5],t]

class Petal:
    def __init__(self,event):
        self.event = e = event
        self.times = np.arange(e['a']*SUB,e['b']*SUB+1)/SUB
        self.row = j = e['row']
        phase = e['id']*2.39996323
        sample_rows = np.array([sample(event,f) for f in self.times])
        heel = sample_rows[:,None,:3]
        lip = sample_rows[:,None,3:6]
        lateral = sample_rows[:,None,6:9]
        p = sample_rows[:,None,9:10]
        az = np.radians(sample_rows[:,None,10:11])
        t = sample_rows[:,None,11:12]
        e_r = np.concatenate([-np.cos(az),-np.sin(az),np.zeros_like(az)],axis=2)
        up = np.array([0.,0.,1.])
        gap = np.array([free_span(s) for s in t[:,0,0]])[:,None,None]
        heel = heel - gap*e_r
        phi = (2*pi/SIDES)*np.arange(SIDES)[None,:,None]
        v = (1.-np.cos(phi))*.5
        y = np.sin(phi)
        side = np.sign(y)*np.abs(y)**.51
        # Before settling, the front lies in the die plane and shares its heel
        # and lip. Pressure controls the section width, not an animated scale
        # on an already finished flower.
        opening = side*(.25+1.39*(1-v))
        arch = np.sin(t*pi)
        # Less cream reaches the narrow end at the start and finish.
        # The contracting footprint stays entirely inside the slot.
        taper = (.12 if not j else .51)*(1.-p)**1.38 + (.09 if not j else .24)*(1.-arch)**2
        flow_v = .105*taper + v*(1.-taper)
        sheet = heel+flow_v*lip
        self.raw = sheet + lateral*opening*(.04+.92*p)
        # At the die the thin, freshly pressed lip connects back to the steel.
        # As pressure falls the neck pinches off before retraction.
        self.jet = gap*e_r*np.minimum(1.,p/.16)*.001
        # A thicker load rests at the bottom, with a thin curled upper edge.
        ripple = .11*np.sin(t*45+phase)+.058*np.sin(t*98+phase*3)+.035*np.sin(t*205-1)
        crest = (.01,.27,1.17,1.71)[j]
        # Slight unevenness at the edge, and a fold in the shoulder.
        lip_r = crest*(.32+.68*arch)*v**6
        cheek = (.31,.74,1.04,1.12)[j]*np.sin(v*1.47*pi)*(1.+.33*np.sin(2*pi*t+phase))
        dr = cheek+lip_r+(ripple+.51*np.sin(9*t+phase))*v**3
        dr += (.12,.41,.73,1.18)[j]*np.sin(pi*(t+phase*.28)*2.4)*v**2
        dr -= (.08,.8,1.35,1.6)[j]*(1.-arch)**1.4*v
        dr -= (.25,.80,1.56,2.08)[j]*(1-v)**1.25
        dz = (ripple*1.31+.39*np.sin(t*10+phase))*v**4
        dz -= crest*.34*v**5 + (1.-arch)**1.5*(2.35 if j else .47)*v**2
        dz += .20*np.cos(t*27+phase)*v**4
        # The heel adheres to the prepared mound and to the preceding row.
        anchor = (4.30,1.24,.28,.06)[j]
        dz -= np.maximum(0.,heel[:,:,2:3]-anchor)*(1-v)**2.35
        # Approximate the radial normal of the curved wall.
        slope = (lip*e_r).sum(-1,keepdims=True)/SLOT
        normal = e_r - up*(slope+.15+.18*v**4)
        normal /= np.linalg.norm(normal,axis=-1,keepdims=True)
        thick = (.67+2.51*(1-v)**1.27)*(.16+.94*p**.54)
        if not j: thick *= .60
        thick *= 1. + .06*np.cos(v*34+phase) + .028*np.sin(az*23+v*.8)
        self.formed = sheet+dr*e_r+dz*up+side*normal*thick
        self.formed[:,:,2] = np.maximum(self.formed[:,:,2],0.)
        self.raw *= .001
        self.formed *= .001
        self.v = v.reshape(-1)
    def geometry(self,frame):
        n = int(np.searchsorted(self.times,frame,side='right'))
        if n<2:return None
        if frame >= self.times[-1]+SETTLE:return self.formed
        first = int(np.searchsorted(self.times,frame-SETTLE))
        out = self.formed[:n].copy()
        w = np.clip((frame-self.times[first:n])/SETTLE,0.,1.)[:,None,None]
        w = w*w*(3.-2*w)
        dt = (frame-self.times[first:n])[:,None,None]
        out[first:] = self.raw[first:n]*(1.-w) + w*self.formed[first:n]
        out[first:] += self.jet[first:n]*np.maximum(0.,1.-dt/2.75)**1.45
        return out
