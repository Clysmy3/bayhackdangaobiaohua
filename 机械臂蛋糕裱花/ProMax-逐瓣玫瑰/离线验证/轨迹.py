"""B601-RS six-axis geometry for an offline pastry animation. No device I/O."""
from 手法 import (CENTER, GRIP_HALF, GRIP_TO_HEEL, FPS, END, SPANS, STEPS, LIP, gesture, pose)
from pathlib import Path
import json, xml.etree.ElementTree as ET, os
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.optimize import least_squares

HERE = Path(__file__).resolve().parent
ASSET = Path(os.environ.get('B601_ASSET', HERE.parents[2]/'B601-RS/model'))
from hashlib import sha256
MODEL_XML = (ASSET/'00_arm_rs_asm_v3.xml').read_bytes()
MODEL_SHA = sha256(MODEL_XML).hexdigest()
DOC = ET.fromstring(MODEL_XML)
if DOC.get('model') != 'D17 B601-RS SDK':
    raise ValueError('B601_ASSET 需要使用本项目 SDK 版本模型')
DEFAULT_DIR = Path(os.environ.get('CAKE_TEMP','/tmp/bayhack-piping'))
def transform(p=(0,0,0), rotation=None):
    m = np.eye(4)
    if rotation is not None: m[:3,:3] = rotation
    m[:3,3] = p
    return m

def vec(s): return np.fromstring(s, sep=' ')

links, limits = [], []
for parent in DOC.find('worldbody').iter():
    for body in parent.findall('body'):
        q = np.roll(vec(body.get('quat','1 0 0 0')),-1)
        fixed = transform(vec(body.get('pos','0 0 0')),Rotation.from_quat(q).as_matrix())
        joint = body.find('joint')
        kind, axis, ind = None, None, None
        if joint is not None:
            kind, axis = joint.get('type'), vec(joint.get('axis'))
            lo,hi = vec(joint.get('range'))
            if kind == 'hinge':
                ind = len(limits)
                limits.append([lo,hi])
            elif kind == 'slide':
                assert lo <= GRIP_HALF <= hi
            else: raise ValueError(kind)
        links.append((parent.get('name','world'), body.get('name'), fixed, kind, axis, ind))
limits = np.asarray(limits).T
assert limits.shape == (2,6)

def fk(joints, full=False):
    frames={'world':np.eye(4)}
    for parent, name, fixed, kind, axis, ind in links:
        m=frames[parent]@fixed
        if kind=='hinge': m[:3,:3]=m[:3,:3]@Rotation.from_rotvec(axis*joints[ind]).as_matrix()
        elif kind=='slide': m[:3,3]+=m[:3,:3]@(axis*GRIP_HALF)
        frames[name]=m
        if name=='gripper_end' and not full: return m
    del frames['world']
    return frames

def fit(wrist, seed):
    def fun(q):
        m=fk(q)
        return np.r_[m[:3,3]-wrist[:3,3],.25*(m[:3,:3]-wrist[:3,:3]).ravel()]
    fit=least_squares(fun,seed,bounds=limits,xtol=1e-11,ftol=1e-11,gtol=1e-11)
    return fit.x

def run(out=DEFAULT_DIR):
    out.mkdir(parents=True,exist_ok=True)
    seed=[0,1.48,.52,.84,0,0]
    data=[]; qs=[]; err=[]; tilt=[]
    for i in range(END+1):
        event, state, stage=gesture(i)
        heel, r=pose(state)
        target=transform(heel-r@GRIP_TO_HEEL,r)
        seed=fit(target,seed)
        frames=fk(seed,True)
        tool=frames['gripper_end']@transform(GRIP_TO_HEEL)
        for p in (np.zeros(3),LIP*.001):
            err.append(np.linalg.norm(tool[:3,3]+tool[:3,:3]@p-heel-r@p))
        tilt.append(Rotation.from_matrix(r.T@tool[:3,:3]).magnitude())
        qs.append(seed)
        data.append({'id':event['id'], 'phase':stage, 'state':state.tolist(),
                     'frames':{name:m.tolist() for name,m in frames.items()},
                     'tool':tool.tolist()})
    qs=np.array(qs)
    dq=np.degrees(np.diff(qs,axis=0))
    stats={'frames':len(qs),'tip_error_mm':float(max(err))*1000, 'rotation_error_deg':float(np.degrees(max(tilt))),
           'angle_margin_deg':float(np.degrees(np.minimum(qs-limits[0],limits[1]-qs).min())),
           'max_step_deg':float(np.abs(dq).max()), 'max_sampled_speed_deg_s':np.max(np.abs(dq)*FPS,axis=0).tolist(),
           'joint_min_deg':np.degrees(qs.min(0)).tolist(),'joint_max_deg':np.degrees(qs.max(0)).tolist()}
    print(json.dumps(stats,ensure_ascii=False,indent=2))
    print('largest step at',np.unravel_index(np.abs(dq).argmax(),dq.shape),'max error at',np.argmax(err)//2)
    if max(err)>=1e-6 or max(tilt)>=1e-5 or stats['angle_margin_deg']<=0 or stats['max_step_deg']>=4.5:
        raise ValueError('未通过本轮离线姿态或连续性检查。')
    (out/'study.json').write_text(json.dumps({'model_sha256':MODEL_SHA,'stats':stats,'frames':data,'spans':SPANS,'steps':STEPS,
            'center':CENTER.tolist(),'fps':FPS,'duration':(END+1)/FPS},separators=(',',':'),ensure_ascii=False))
    return stats

if __name__=='__main__': run()
