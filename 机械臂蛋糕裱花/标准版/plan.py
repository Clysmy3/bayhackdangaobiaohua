"""Offline motion planning for B601-RS cake piping. No hardware I/O.

Cartesian recipes -> MuJoCo site Jacobian IK -> cubic joint path -> uniform
time scaling. Zero-velocity approach/retract, with squeeze disabled in transit.
"""
from dataclasses import dataclass
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.spatial.transform import Rotation
import mujoco as mj

from 手法 import FPS, EVENTS, COUNT, CENTER, gesture, stroke, pose, soft
from workcell import GRIP

TASKS = {'all': None, 'star': 0, 'shell': 1, 'swirl': 2}
SUB = 3  # Cartesian targets per animation frame
HZ = FPS*SUB
HOVER = 40.   # additional mm in stand-alone practice mode
RAMP = 40     # nominal frames from rest to first squeeze or back to rest


class PlanningError(RuntimeError):
    pass


@dataclass
class Recipe:
    task: str
    center: np.ndarray
    count: int = 0

    def __post_init__(self):
        self.row = TASKS[self.task]
        items = [e for e in EVENTS if self.row is None or self.row == e['row']]
        if self.count:
            if self.row is None or self.count < 1 or self.count > len(items):
                raise PlanningError('Choose a single technique and a valid --count.')
            items = items[:self.count]
        self.items = items
        self.start = 0 if self.row is None else items[0]['a']-RAMP
        self.end = COUNT-1 if self.row is None else items[-1]['b']+RAMP

    def at(self, frame):
        first, last = self.items[0], self.items[-1]
        if self.row is not None and frame < first['a']:
            state = stroke(first, 0.)
            state[2] += HOVER*soft((first['a']-frame)/RAMP)
            return first, state, 1
        if self.row is not None and frame > last['b']:
            state = stroke(last, 1.)
            state[2] += HOVER*soft((frame-last['b'])/RAMP)
            return last, state, 7 if frame < self.end else 8
        return gesture(frame)

    def target(self, frame):
        event, state, phase = self.at(frame)
        p, r = pose(state)
        return p+(self.center-CENTER), r, state[6], event, phase


def solve_ik(model, data, target, rotation, seed):
    """Six-axis constrained continuation using the actual MuJoCo nozzle site."""
    pos = data.site('nozzle')
    lo, hi = model.jnt_range[:6].T
    jac = np.zeros((6,model.nv))
    data.qpos[:6] = seed
    data.qpos[6:] = GRIP
    # Scale rotation so a radian of orientation error costs 0.15 m.
    for _ in range(65):
        mj.mj_fwdPosition(model,data)
        dp = target-pos.xpos
        dr = Rotation.from_matrix(rotation @ pos.xmat.reshape(3,3).T).as_rotvec()
        if np.linalg.norm(dp)<1e-8 and np.linalg.norm(dr)<1e-7:
            return data.qpos[:6].copy()
        mj.mj_jacSite(model,data,jac[:3],jac[3:],pos.id)
        jac[3:] *= .15
        J = jac[:,:6]
        e = np.r_[dp,.15*dr]
        dq = np.linalg.solve(J.T@J+np.eye(6)*2e-6,J.T@e)
        trial = data.qpos[:6]+dq/max(1.,np.max(np.abs(dq))/.19)
        next_q = np.clip(trial,lo+1e-4,hi-1e-4)
        if np.max(np.abs(next_q-data.qpos[:6]))<1e-10: break
        data.qpos[:6] = next_q
    raise PlanningError(f'Unreachable tip pose {np.round(target*1000,2)} mm, '
                        f'residual {np.linalg.norm(dp)*1000:.3f} mm, '
                        f'{np.degrees(np.linalg.norm(dr)):.3f} deg.')


def check_contact(model, data, where):
    if data.ncon:
        a,b = data.contact[0].geom
        def label(index):
            return model.geom(index).name or model.body(model.geom_bodyid[index]).name
        raise PlanningError(f'{where}: contact {label(a)} / {label(b)}.')


def extrema(spline):
    """Exact per-axis bounds of a piecewise cubic, including possible overshoot.

    Check the position at every velocity root, velocity at the acceleration
    roots, and both endpoints for acceleration. A sampled maximum alone could
    miss a limit at an interior extremum.
    """
    A,B,C,D = spline.c
    h = np.diff(spline.x)[:,None]
    def pos(t): return ((A*t+B)*t+C)*t+D
    def vel(t): return (3*A*t+2*B)*t+C
    def div(a,b):
        return np.clip(np.divide(a,b,out=np.zeros_like(A),where=abs(b)>1e-13),0,h)
    roots = np.sqrt(np.maximum(0.,B*B-3*A*C))
    x = [D,pos(h),pos(div(-B+roots,3*A)),pos(div(-B-roots,3*A)),pos(div(-C,2*B))]
    v = [C,vel(h),vel(div(-B,3*A))]
    acc = [2*B,6*A*h+2*B]
    return np.min(x,axis=(0,1)),np.max(x,axis=(0,1)),np.max(np.abs(v),axis=(0,1)),np.max(np.abs(acc),axis=(0,1))


@dataclass
class Plan:
    recipe: Recipe
    q: np.ndarray
    reference: CubicSpline
    duration: float
    dilation: float
    steps: int
    summary: dict

    def frame_at(self, seconds):
        return np.clip(self.recipe.start + np.asarray(seconds)*FPS/self.dilation,
                       self.recipe.start, self.recipe.end)

    def evaluate(self, seconds):
        t = np.clip(np.asarray(seconds)/self.dilation,0,self.reference.x[-1])
        return (self.reference(t),self.reference(t,1)/self.dilation,
                self.reference(t,2)/(self.dilation**2))


def make_plan(model, recipe, speed=1., max_velocity=75., max_acceleration=420.):
    if not np.all(np.isfinite([speed,max_velocity,max_acceleration])) or not (
            .1<=speed<=2. and 5<=max_velocity<=150 and 25<=max_acceleration<=900):
        raise PlanningError('Invalid time or joint derivative limits.')
    # A sheet flush with the table has no tray or cake. Never accept a
    # zero-height target in the original raised cake scene.
    on_table = (recipe.center[2] == 0 and
                mj.mj_name2id(model, mj.mjtObj.mjOBJ_GEOM, 'table') >= 0 and
                all(mj.mj_name2id(model, mj.mjtObj.mjOBJ_GEOM, name) < 0
                    for name in ('cake', 'tray')))
    if not np.isfinite(recipe.center).all() or not (on_table or .027<=recipe.center[2]<=.180):
        raise PlanningError('Invalid cake pose.')
    data=mj.MjData(model)
    q = np.array([0.,1.45,.54,.8,0.,0.])
    count=(recipe.end-recipe.start)*SUB
    qs=[]
    for k in range(count+1):
        frame=recipe.start+k/SUB
        p,r,_,_,_=recipe.target(frame)
        try:
            new=solve_ik(model,data,p,r,q)
            check_contact(model,data,f'IK at {frame:.2f}')
        except PlanningError as err:
            raise PlanningError(f'Frame {frame:.2f}. {err}') from err
        if k and np.max(np.abs(new-q))>np.deg2rad(5):
            raise PlanningError(f'IK discontinuity at {frame:.2f}.')
        qs.append(new)
        q=new
    qs=np.array(qs)
    spline=CubicSpline(np.arange(count+1)/HZ,qs,axis=0,bc_type='clamped')
    lower,upper,vmax,amax=extrema(spline)
    margin=np.minimum(lower-model.jnt_range[:6,0],model.jnt_range[:6,1]-upper)
    # Simulation design budgets. They are intentionally distinct from the
    # vendor's URDF bounds, and have not been calibrated on an actual arm.
    if margin.min()<np.radians(1.): raise PlanningError('Joint path comes within 1 degree of a limit.')
    dilation=max(1./speed,np.degrees(vmax.max())/max_velocity,
                 np.sqrt(np.degrees(amax.max())/max_acceleration))
    dt=float(model.opt.timestep)
    steps=int(np.ceil((count/HZ)*dilation/dt-1e-8))
    duration=dt*steps
    dilation=duration/(count/HZ)
    stats=dict(ik_targets=len(qs), nominal_s=count/HZ, duration_s=duration,
               time_scale=dilation, requested_speed=speed,
               velocity_limit_deg_s=max_velocity, acceleration_limit_deg_s2=max_acceleration,
               max_velocity_deg_s=np.degrees(vmax/dilation).tolist(),
               max_acceleration_deg_s2=np.degrees(amax/(dilation**2)).tolist(),
               min_joint_margin_deg=float(np.degrees(margin.min())))
    return Plan(recipe,qs,spline,duration,dilation,steps,stats)
