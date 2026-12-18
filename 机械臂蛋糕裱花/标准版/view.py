"""Display an already integrated MuJoCo trace; never replace integration by animation."""
import time
import numpy as np
import mujoco as mj

from 手法 import stroke

# Teal dotted = planned. Raspberry = measured outlet while dispensing.
TARGET = np.array([.025,.47,.45,1.],dtype=np.float32)
MEASURED = np.array([.92,.14,.29,1.],dtype=np.float32)
ID = np.eye(3).reshape(-1)
ORIGIN = np.zeros(3)


def camera(trace, close=False):
    cam=mj.MjvCamera()
    mj.mjv_defaultCamera(cam)
    c=trace.plan.recipe.center
    if close:
        cam.lookat[:]=c+[.035 if trace.plan.recipe.task=='shell' else 0.,0.,.013]
        cam.distance=.135 if trace.plan.recipe.task=='shell' else .18
        cam.azimuth=165
        cam.elevation=-33
    else:
        cam.lookat[:]=[.26,.01,.195]
        cam.distance=.85
        cam.azimuth=119
        cam.elevation=-22
    return cam


def guide_paths(trace):
    # Path markers located at the outlet, never painted on the cake.
    recipe=trace.plan.recipe
    result=[]
    for e in recipe.items:
        points=51 if e['row']==2 else (8 if e['row']==0 else 14)
        planned=np.stack([stroke(e,float(u))[:3]*.001+recipe.center
                          for u in np.linspace(0,1,points)])
        on=np.where((trace.frame>=e['a'])&(trace.frame<=e['b']))[0]
        indices=np.unique(np.round(np.linspace(on[0],on[-1],points*2)).astype(int))
        result.append((planned,indices))
    return result


def draw_paths(scene,trace,i,paths):
    def marker(a,b=None):
        if scene.ngeom>=scene.maxgeom: return
        geom=scene.geoms[scene.ngeom]
        if b is None:
            mj.mjv_initGeom(geom,mj.mjtGeom.mjGEOM_SPHERE,
                            np.full(3,.00072),a,ID,TARGET)
        else:
            mj.mjv_initGeom(geom,mj.mjtGeom.mjGEOM_CAPSULE,ORIGIN,ORIGIN,ID,MEASURED)
            mj.mjv_connector(geom,mj.mjtGeom.mjGEOM_CAPSULE,.00084,a,b)
        geom.category=mj.mjtCatBit.mjCAT_DECOR
        scene.ngeom+=1
    for planned,indices in paths:
        for pt in planned: marker(pt)
        seen=indices[indices<=i]
        if len(seen):
            for a,b in zip(seen[:-1],seen[1:]): marker(trace.xyz[a],trace.xyz[b])
            if i<indices[-1] and i>seen[-1]: marker(trace.xyz[seen[-1]],trace.xyz[i])


def at(model,data,trace,index):
    # qpos playback is used only for inspection of the completed dynamic run.
    data.qpos[:]=trace.q[index]
    data.qvel[:]=trace.v[index]
    data.time=trace.t[index]
    mj.mj_forward(model,data)


def watch(model,trace,close=False):
    from mujoco.viewer import launch_passive
    data=mj.MjData(model)
    at(model,data,trace,0)
    paths=guide_paths(trace)
    cam=camera(trace,close)
    ui={'pause':False,'seek':0.,'start':False,'path':True,'close':close,'refocus':False}
    def key(code):
        if code==32: ui['pause']=not ui['pause']
        elif code==263: ui['seek']-=.1
        elif code==262: ui['seek']+=.1
        elif code==ord('R'): ui['start']=True
        elif code==ord('T'): ui['path']=not ui['path']
        elif code==ord('C'):
            ui['close']=not ui['close']
            ui['refocus']=True
    print('Viewer: SPACE pause, arrows ±0.1s, C camera, T paths, R replay, ESC exit.')
    with launch_passive(model,data,key_callback=key,show_left_ui=False,show_right_ui=False) as viewer:
        def focus():
            viewer.cam.lookat[:]=cam.lookat
            viewer.cam.azimuth=cam.azimuth
            viewer.cam.elevation=cam.elevation
            viewer.cam.distance=cam.distance
        with viewer.lock(): focus()
        clock=time.monotonic()
        elapsed=0.
        while viewer.is_running():
            now=time.monotonic()
            if not ui['pause']: elapsed+=now-clock
            clock=now
            elapsed=np.clip(elapsed+ui['seek'],0.,trace.t[-1])
            ui['seek']=0.
            if ui['start']:
                ui['start']=False
                ui['pause']=False
                elapsed=0.
            if elapsed>=trace.t[-1]: ui['pause']=True
            i=round(elapsed/model.opt.timestep)
            with viewer.lock():
                if ui['refocus']:
                    ui['refocus']=False
                    cam=camera(trace,ui['close'])
                    focus()
                at(model,data,trace,i)
                viewer.user_scn.ngeom=0
                if ui['path']: draw_paths(viewer.user_scn,trace,i,paths)
            viewer.sync()
            time.sleep(max(0.,1/50-(time.monotonic()-now)))
