"""Concept shot blocking only. Offline render data, never robot commands."""
import os, json, math
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.optimize import least_squares
from pathlib import Path
import xml.etree.ElementTree as ET
from math import pi, sin, cos, atan2
ASSET=Path(os.environ.get('TX_ASSET',Path(__file__).resolve().parents[2] / 'B601-RS/model'))
OUT=Path(os.environ.get('TX_TEMP','/tmp/txfilm'))
from hashlib import sha256
model_bytes=(ASSET/'00_arm_rs_asm_v3.xml').read_bytes()
doc=ET.fromstring(model_bytes)
if doc.get('model') != 'D17 B601-RS SDK':
    raise ValueError('TX_ASSET 需要使用本项目 SDK 共享模型')
root=doc.find('worldbody')
def mat(r=np.eye(3),p=(0,0,0)):
    m=np.eye(4);m[:3,:3]=r;m[:3,3]=p;return m
def rz(a):return np.array([[cos(a),-sin(a),0],[sin(a),cos(a),0],[0,0,1.]])
parts=[]
for parent in root.iter():
    for b in parent.findall('body'):
        rot=Rotation.from_quat(np.roll(np.fromstring(b.get('quat','1 0 0 0'),sep=' '),-1)).as_matrix()
        og=mat(rot,np.fromstring(b.get('pos'),sep=' '))
        joint=b.find('joint')
        axis=0 if joint is None else np.fromstring(joint.get('axis'),sep=' ')[2]
        parts.append((parent.get('name','world'),b.get('name'),og,axis))
def fk(q,pad=0.020,all_joints=False):
    d={'world':np.eye(4)}
    for i,(parent,name,og,axis) in enumerate(parts):
        d[name]=d[parent]@og
        if i in range(1,7):d[name]=d[name]@mat(rz(axis*q[i-1]))
        if name=='gripper_end' and not all_joints:return d[name]
        if 'gripper_' in name and name!='gripper_end':d[name]=d[name]@mat(p=(0,0,pad))
    return {k:v.tolist() for k,v in d.items() if k!='world'}
bounds=np.array([np.fromstring(j.get('range'),sep=' ') for j in root.iter('joint') if j.get('type')=='hinge']).T
def smooth(t,a,b):
    u=min(1,max(0,(t-a)/(b-a)))
    return u*u*u*(10+u*(-15+6*u))
def target(t):
    def z(a,b):return smooth(t,a,b)
    # Arm rotates around its base. The grip bar is tangentially aligned to the finger pads.
    angle=.58
    r=.46
    th=angle*(1-z(23.25,25.75)-z(43.0,45.5))
    h=.016+.158*(z(21.8,23.25)-z(45.5,47.1))-.135*(z(25.75,27.5)-z(39.5,41.3))
    b=mat(rz(th),(r*cos(th),r*sin(th),h))
    extra=.094*(1-z(19.35,21.25)+z(47.6,49.35))
    pad=.017+.019*(1-z(21.25,21.7)+z(47.13,47.55))
    g=b@mat(p=(.021-extra,0,.148))
    return b,g,pad
if __name__=='__main__':
    output={};errs=[];qs=[];prev=[-.58,1.4,1.35,.05,0,0]
    # Cache holds, sample all moving frames at 24 fps
    cache={}
    for i in range(1441):
        b,g,pad=target(i/24)
        key=g.tobytes()
        if key not in cache:
            def loss(a):
                d=fk(a)
                return np.r_[d[:3,3]-g[:3,3],.25*(d[:3,:3]-g[:3,:3]).flatten()]
            result=least_squares(loss,prev,bounds=bounds,ftol=1e-12,xtol=1e-12,gtol=1e-12)
            cache[key]=result.x
            errs.append(np.linalg.norm(loss(result.x)))
        prev=cache[key];qs.append(prev)
        output[i]={'arm':fk(prev,pad,True),'basket':b.tolist()}
        if i in (0,21*24,23*24,27*24,30*24,46*24,48*24): print(i/24,prev,np.round(g[:3,3],3),errs[-1])
    print('max error',max(errs),'range',np.min(qs,axis=0),np.max(qs,axis=0),'max frame step',np.max(np.abs(np.diff(qs,axis=0)),axis=0))
    assert max(errs)<1e-5
    output['model_sha256']=sha256(model_bytes).hexdigest()
    (OUT/'motion.json').write_text(json.dumps(output,separators=(',',':')))
