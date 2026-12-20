"""B601-RS six-axis geometry for an offline pastry animation. No device I/O."""
GRIP_HALF = .016
from pathlib import Path
import json, xml.etree.ElementTree as ET, os
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.optimize import least_squares

HERE = Path(__file__).resolve().parent
ASSET = Path(os.environ.get('B601_ASSET', HERE.parents[1]/'B601-RS/model'))
from hashlib import sha256
MODEL_XML = (ASSET/'00_arm_rs_asm_v3.xml').read_bytes()
MODEL_SHA = sha256(MODEL_XML).hexdigest()
DOC = ET.fromstring(MODEL_XML)
if DOC.get('model') != 'D17 B601-RS SDK':
    raise ValueError('B601_ASSET 需要使用本项目 SDK 版本模型')
DEFAULT_DIR = Path(os.environ.get('CAKE_TEMP','/tmp/bayhack-star'))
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

def fk(joints, full=False, slides=None):
    frames={'world':np.eye(4)}
    openings=iter([GRIP_HALF,GRIP_HALF] if slides is None else slides)
    for parent, name, fixed, kind, axis, ind in links:
        m=frames[parent]@fixed
        if kind=='hinge': m[:3,:3]=m[:3,:3]@Rotation.from_rotvec(axis*joints[ind]).as_matrix()
        elif kind=='slide': m[:3,3]+=m[:3,:3]@(axis*next(openings))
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


def solve():
    from 手法 import EVENTS, COUNT, FPS, PHASES, CENTER, pose, gesture, R_MOUNT, TO_GRIP
    frames=[]; q=[0.,1.45,.54,.8,0,0]
    for i in range(COUNT):
        e,state,phase=gesture(i)
        p,r=pose(state)
        target=transform(p+r@TO_GRIP,r@R_MOUNT)
        q=fit(target,q)
        m=fk(q,True)
        grip=m['gripper_end']
        die=grip @ transform(-R_MOUNT.T@TO_GRIP,R_MOUNT.T)
        frames.append(dict(id=e['id'],phase=phase,state=state.tolist(),tool=die.tolist(),
                           q=q.tolist(),frames={k:v.tolist() for k,v in m.items()}))
    Q=np.array([f['q'] for f in frames])
    err=np.array([np.linalg.norm(np.asarray(f['tool'])-transform(*pose(np.asarray(f['state'])))) for f in frames])
    margin=np.degrees(np.minimum(Q-limits[0],limits[1]-Q))
    dq=np.abs(np.degrees(np.diff(Q,axis=0)))
    stats={'frames':len(frames),'max_transform_residual':err.max(),'worst_frame':int(err.argmax()),
           'nearest_limit_deg':margin.min(),'closest_frame':int(margin.argmin()//6),
           'max_joint_step_deg':dq.max(),'max_step_frame':int(dq.argmax()//6),
           'max_speed_deg_s':(dq.max(0)*FPS).tolist()}
    print(json.dumps(stats,indent=2))
    if err.max()>1.e-6 or margin.min()<=0 or dq.max()>4.5:raise ValueError('姿态求解或连续性检查未通过')
    study=dict(model_sha256=MODEL_SHA,frames=frames,stats=stats,center=CENTER.tolist(),steps=PHASES,spans=EVENTS,fps=FPS)
    DEFAULT_DIR.mkdir(exist_ok=True,parents=True)
    (DEFAULT_DIR/'study.json').write_text(json.dumps(study,ensure_ascii=False,separators=(',',':')))
    return study

if __name__=='__main__':solve()
