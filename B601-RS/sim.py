"""Standalone MuJoCo tracking demo. No network, hardware drivers or CAN access."""
import argparse
from pathlib import Path
import time
import mujoco
import numpy as np

MODEL = Path(__file__).resolve().parent / 'model' / '00_arm_rs_asm_v3.xml'

def main(show=False):
    model = mujoco.MjModel.from_xml_path(str(MODEL))
    data = mujoco.MjData(model)
    assert model.nq == model.nu == 8 and model.nmesh == 30
    mujoco.mj_resetDataKeyframe(model, data, 0)
    mujoco.mj_forward(model, data)
    q0=data.qpos.copy()
    start=data.site('tcp').xpos.copy()
    amplitude=np.array([.15,.08,.085,-.11,.16,.21,.006,.006])
    lo,hi=model.jnt_range.T
    viewer=None
    if show:
        from mujoco.viewer import launch_passive
        viewer=launch_passive(model,data)
    try:
        wall=time.monotonic()
        steps=round(4 / model.opt.timestep)
        worst=0.
        furthest=0.
        for step in range(steps):
            # A smooth out-and-back motion and a bias-compensated PD servo.
            theta=np.pi*2*step/steps
            goal=q0+amplitude*(1-np.cos(theta))*.5
            rate=amplitude*np.sin(theta)*np.pi/4
            data.ctrl[:]=data.qfrc_bias+np.array([75,90,80,30,24,18,140,140])*(goal-data.qpos)
            data.ctrl[:]+=np.array([8,9,6,1.7,1.2,.8,5,5])*(rate-data.qvel)
            mujoco.mj_step(model,data)
            if not np.all((data.qpos>=lo)&(data.qpos<=hi)):
                raise ValueError('Simulation outside joint limits')
            worst=max(worst,float(np.max(np.abs(data.qpos[:6]-goal[:6]))))
            furthest=max(furthest,float(np.linalg.norm(data.site('tcp').xpos-start)))
            if viewer and step%16==0:
                if not viewer.is_running():return
                viewer.sync()
                time.sleep(max(0.,wall+data.time-time.monotonic()))
        print(f'{steps} steps | {model.nmesh} meshes | max TCP travel {furthest*1e3:.1f} mm | peak arm error {np.degrees(worst):.3f} deg')
        if not (furthest>.03 and worst<.08 and abs(data.time-4)<1.e-6):
            raise RuntimeError('Simulation smoke test failed')
    finally:
        if viewer:viewer.close()

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--viewer',action='store_true',help='Open the MuJoCo viewer for the four-second simulation')
    main(p.parse_args().viewer)
