"""Plan a new task in MuJoCo, execute with torque control and save the trace.

Quick start: python simulate.py --task shell --count 1
No network access, ROS, CAN or hardware control.
"""
from pathlib import Path
import argparse
import csv
import json
import os
import sys

import numpy as np
import mujoco as mj
from 手法 import CENTER, PHASES, EVENTS
from plan import TASKS, Recipe, PlanningError, make_plan
from tracking import track
from workcell import ASSET, model_for_station, xml_for_station


def run(task='all', count=0, center=CENTER, speed=1., velocity=75., acceleration=420.,
        mass_g=160., assumed_g=None):
    center=np.asarray(center,dtype=float)
    if center.shape!=(3,) or not np.isfinite(center).all() or not .027<=center[2]<=.180:
        raise PlanningError('Provide the cake centre and top Z in metres.')
    if abs(center[0]-.28)>.45 or abs(center[1])>.49:
        raise PlanningError('Cake board outside the worktop.')
    pump_distance=np.linalg.norm(np.maximum(np.abs(center[:2]-[.207,.305])-[.069,.1125],0.))
    if pump_distance<=.10 or np.linalg.norm(center[:2])<=.22:
        raise PlanningError('Cake board overlaps the pump or robot base zone.')
    assumed_g=mass_g if assumed_g is None else assumed_g
    if not (10<=mass_g<=750 and 10<=assumed_g<=750):
        raise PlanningError('Simulated tool masses must be between 10 and 750 g.')
    recipe=Recipe(task,center,count)
    m=model_for_station(center,mass_g*.001)
    path=make_plan(m,recipe,speed,velocity,acceleration)
    nominal=None if mass_g==assumed_g else model_for_station(center,assumed_g*.001)
    trace=track(m,path,nominal)
    summary=dict(simulator='MuJoCo '+mj.__version__,task=task,motifs=len(recipe.items),
                 table_fixed=True,center_top_mm=(center*1000).tolist(),
                 assumed_tool_g=assumed_g,simulated_tool_g=mass_g,
                 plan=path.summary,tracking=trace.summary)
    return m,trace,summary


def save(folder,tr,summary):
    folder.mkdir(exist_ok=True,parents=True)
    try:
        meshdir=Path(os.path.relpath(ASSET/'meshes',folder)).as_posix()
    except ValueError:  # separate Windows drives
        meshdir=(ASSET/'meshes').resolve().as_posix()
    station=xml_for_station(tr.plan.recipe.center,summary['simulated_tool_g']*.001,meshdir,tr.q[0])
    (folder/'station.xml').write_text(station,encoding='utf8')
    (folder/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf8')
    np.savez_compressed(folder/'trace.npz',
        **{k:v for k,v in vars(tr).items() if isinstance(v,np.ndarray)})
    # Human-readable 100 Hz export plus the exact terminal instant, all
    # motion and squeeze on a single clock. The full 1 kHz series is in NPZ.
    cols=['time_s','source_frame','motif','index','phase','squeeze_0_1',
          'goal_x_mm','goal_y_mm','goal_z_mm','sim_x_mm','sim_y_mm','sim_z_mm',
          'xyz_err_mm','rot_err_deg','min_z_above_cake_mm','tilt_deg','twist_deg']
    for kind,unit in [('q_ref','rad'),('q_sim','rad'),('v_sim','rad_s'),('tau_sim','Nm')]:
        cols += [f'{kind}{j}_{unit}' for j in range(1,7)]
    with (folder/'trace.csv').open('w',newline='',encoding='utf-8-sig') as dst:
        out=csv.writer(dst,lineterminator='\n')
        out.writerow(cols)
        for k in np.r_[np.arange(0,len(tr.t)-1,10),len(tr.t)-1]:
            e=EVENTS[tr.motif[k]]
            vals=[tr.state[k,6],*tr.target[k]*1000,*tr.xyz[k]*1000,tr.e_mm[k],
                  tr.e_deg[k],tr.gap_mm[k],tr.state[k,3],tr.state[k,5],
                  *tr.qref[k,:6],*tr.q[k,:6],*tr.v[k,:6],*tr.torque[k,:6]]
            out.writerow([f'{tr.t[k]:.3f}',f'{tr.frame[k]:.4f}',e['name'],e['k'],
                          PHASES[tr.phase[k]],*(f'{v:.8f}' for v in vals)])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--task',choices=TASKS,default='all',help='All gestures or a single technique')
    p.add_argument('--count',type=int,default=0,help='First N motifs of this technique, 0 for all')
    p.add_argument('--center-mm',type=float,nargs=3,metavar=('X','Y','TOP_Z'),default=CENTER*1000)
    p.add_argument('--speed',type=float,default=1.,help='Requested playback factor, 0.1 through 2')
    p.add_argument('--vmax',type=float,default=75.,help='Joint velocity budget in deg/s')
    p.add_argument('--amax',type=float,default=420.,help='Joint acceleration budget in deg/s²')
    p.add_argument('--mass-g',type=float,default=160.,help='Virtual tool mass in g')
    p.add_argument('--assumed-g',type=float,help='Controller mass estimate in g, defaults to --mass-g')
    p.add_argument('--geometry',action='store_true',help='Sample original STLs and completed cream geometry via FCL')
    p.add_argument('--viewer',action='store_true',help='Inspect the integrated trace in a desktop window')
    p.add_argument('--close',action='store_true',help='Start the viewer on the nozzle')
    p.add_argument('--out',type=Path,help='Directory for station.xml, summary.json, trace.csv and trace.npz')
    args=p.parse_args()
    try:
        m,tr,summary=run(args.task,args.count,np.array(args.center_mm)*.001,args.speed,
                         args.vmax,args.amax,args.mass_g,args.assumed_g)
    except PlanningError as error:
        print('STOP | '+str(error),file=sys.stderr)
        return 2
    metrics=summary['tracking']
    stats=metrics['all_samples']
    print(f"MuJoCo | {args.task} x {summary['motifs']} | {summary['plan']['ik_targets']} IK poses | "
          f"{metrics['steps']} steps / {tr.t[-1]:.3f} s")
    print(f"Nozzle peak {stats['peak_mm']:.4f} mm / {stats['peak_deg']:.4f} deg | "
          f"steel clearance {stats['min_steel_mm']:.3f} mm | "
          f"joint margin {metrics['min_joint_margin_deg']:.3f} deg | "
          f"station contacts {metrics['station_contacts']}")
    if args.geometry:
        from 检查 import check_dynamic
        summary['geometry']=check_dynamic(tr)
    if args.out:
        save(args.out,tr,summary)
        print('Saved simulation data to',args.out.resolve())
    if args.viewer:
        from view import watch
        watch(m,tr,args.close)
    return 0


if __name__=='__main__': sys.exit(main())
