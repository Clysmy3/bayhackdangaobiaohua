"""Closed-loop offline MuJoCo tracking. All internal distances use metres."""
from dataclasses import dataclass
import numpy as np
import mujoco as mj
from scipy.spatial.transform import Rotation
from 成形 import die
from 手法 import pose
from workcell import GRIP
from plan import check_contact, PlanningError, Plan


@dataclass
class Trace:
    plan: Plan
    t: np.ndarray
    frame: np.ndarray
    qref: np.ndarray
    q: np.ndarray
    v: np.ndarray
    torque: np.ndarray
    target: np.ndarray
    xyz: np.ndarray
    rot: np.ndarray
    e_mm: np.ndarray
    e_deg: np.ndarray
    gap_mm: np.ndarray
    state: np.ndarray
    motif: np.ndarray
    phase: np.ndarray
    summary: dict


def track(model, plan, nominal=None):
    """Set qpos once at rest. All subsequent poses are integrated by MuJoCo."""
    data=mj.MjData(model)
    site=data.site('nozzle')
    controller=model if nominal is None else nominal
    estimate=data if nominal is None else mj.MjData(nominal)
    t=np.arange(plan.steps+1)*model.opt.timestep
    frame=plan.frame_at(t)
    n=len(t)
    qref,vref,aref=plan.evaluate(t)
    qref=np.column_stack([qref,np.full((n,2),GRIP)])
    vref=np.column_stack([vref,np.zeros((n,2))])
    aref=np.column_stack([aref,np.zeros((n,2))])
    q=np.empty_like(qref)
    v=np.empty_like(q)
    torque=np.zeros_like(q)
    xyz=np.empty((n,3))
    rot=np.empty((n,3,3))
    data.qpos[:]=qref[0]
    lo,hi=model.actuator_ctrlrange.T
    # PD gains are for this simplified offline actuator model only.
    kp=np.array([135.,172.,143.,51.,37.,28.,230.,230.])
    kd=np.array([12.4,14.2,10.,2.7,1.71,1.19,5.,5.])
    inertial=np.empty(model.nv)
    saturations=0
    peak_ratio=0.
    for k in range(n):
        # Update kinematics and velocity-dependent terms at t[k].
        mj.mj_step1(model,data)
        if data.ncon: check_contact(model,data,f't={t[k]:.3f} s')
        q[k]=data.qpos
        v[k]=data.qvel
        xyz[k]=site.xpos
        rot[k]=site.xmat.reshape(3,3)
        if k+1==n: break
        # Inertial feed-forward + gravity/Coriolis compensation + PD.
        if nominal is not None:
            estimate.qpos[:]=q[k]
            estimate.qvel[:]=v[k]
            mj.mj_step1(controller,estimate)
        mj.mj_mulM(controller,estimate,inertial,aref[k])
        demand=(inertial+estimate.qfrc_bias-estimate.qfrc_passive
                +kp*(qref[k]-q[k])+kd*(vref[k]-v[k]))
        if np.any((demand<lo)|(demand>hi)): saturations+=1
        peak_ratio=max(peak_ratio,float(np.max(np.abs(demand/hi))))
        data.ctrl[:]=np.clip(demand,lo,hi)
        torque[k]=data.ctrl
        mj.mj_step2(model,data)
    if abs(data.time-plan.duration)>1e-6 or not np.isfinite(q).all():
        raise PlanningError('Dynamics did not reach the requested simulation time.')
    if np.any((q<model.jnt_range[:,0])|(q>model.jnt_range[:,1])):
        raise PlanningError('Simulated joint limit exceeded.')
    # Compare the measured site against the analytical recipe, independently
    # of the IK interpolant. Evaluate every sample, including free moves.
    sequence=[plan.recipe.at(x) for x in frame]
    motif=np.array([e['id'] for e,_,_ in sequence])
    phase=np.array([code for _,_,code in sequence])
    state=np.array([a for _,a,_ in sequence])
    target=plan.recipe.center+state[:,:3]*.001
    target_r=np.array([pose(a)[1] for a in state])
    e_mm=np.linalg.norm(xyz-target,axis=1)*1e3
    e_deg=np.degrees(Rotation.from_matrix(rot@target_r.transpose(0,2,1)).magnitude())
    # All folded metal vertices, including the cutback between teeth.
    vertices=die().reshape(-1,3)
    gap_mm=np.empty(n)
    for i in range(0,n,1024):
        sl=slice(i,i+1024)
        gap_mm[sl]=(np.min(rot[sl,2,:]@vertices.T,axis=1)+xyz[sl,2]-plan.recipe.center[2])*1000
    on=state[:,6]>1e-8
    actual_margin=np.degrees(np.minimum(q[:,:6]-model.jnt_range[:6,0],
                                       model.jnt_range[:6,1]-q[:,:6])).min()
    def stats(mask):
        return dict(peak_mm=float(e_mm[mask].max()), rms_mm=float(np.sqrt(np.mean(e_mm[mask]**2))),
                    peak_deg=float(e_deg[mask].max()), min_steel_mm=float(gap_mm[mask].min()))
    metrics=dict(steps=plan.steps,dt_s=float(model.opt.timestep),
                 peak_error_at_s=float(t[e_mm.argmax()]),closest_at_s=float(t[gap_mm.argmin()]),
                 all_samples=stats(slice(None)),when_squeezing=stats(on),
                 by_technique={e['name']:stats(on & np.isin(motif,[o['id'] for o in plan.recipe.items
                                  if o['row']==e['row']])) for e in plan.recipe.items if e['k']==1},
                 peak_joint_error_deg=float(np.degrees(abs(q[:,:6]-qref[:,:6])).max()),
                 peak_joint_speed_deg_s=np.degrees(np.max(np.abs(v[:,:6]),axis=0)).tolist(),
                 min_joint_margin_deg=float(actual_margin),
                 peak_torque_Nm=np.max(np.abs(torque[:,:6]),axis=0).tolist(),
                 peak_effort_fraction=peak_ratio,saturated_steps=saturations,station_contacts=0)
    if not np.isfinite(e_mm).all() or not np.isfinite(e_deg).all():
        raise PlanningError('Non-finite tracking error.')
    if gap_mm.min()<=0 or actual_margin<1. or saturations or e_mm.max()>1. or e_deg.max()>1.:
        raise PlanningError(f'Tracking outside simulation budget. {metrics}')
    return Trace(plan,t,frame,qref,q,v,torque,target,xyz,rot,e_mm,e_deg,gap_mm,state,motif,phase,metrics)
