"""Regression tests for the shared recipes and MuJoCo torque-driven study."""
import csv
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
import mujoco as mj

from 成形 import Icing, die
from 手法 import CENTER, COUNT, EVENTS, FPS, gesture, stroke
from plan import PlanningError, Recipe, make_plan
from simulate import run, save
from workcell import model_for_station


def peaks(radius):
    return int(((radius>np.roll(radius,1)) & (radius>np.roll(radius,-1))).sum())


class Recipes(unittest.TestCase):
    def test_same_star_die(self):
        profile=np.linalg.norm(die()[0,:,:2],axis=-1)
        self.assertEqual(peaks(profile),6)
        self.assertAlmostEqual(profile.max()*2000,12.5,places=2)
        self.assertEqual([e['row'] for e in EVENTS],[0]*5+[1]*5+[2])
        for e in EVENTS[:5]:
            a=Icing(e)
            self.assertLess(np.ptp(a.pts[:,:2],axis=0).max(),1e-8)
            cross=a.settled[len(a.settled)//3,:,:2]
            self.assertEqual(peaks(np.linalg.norm(cross-cross.mean(0),axis=-1)),6)

    def test_release_and_reposition(self):
        for i in range(COUNT):
            _,state,_=gesture(i)
            self.assertTrue(0<=state[6]<=1)
            self.assertEqual(bool(state[6]>0),any(e['a']<i<e['b'] for e in EVENTS))
        for e in EVENTS:
            a=Icing(e)
            self.assertIsNone(a.geometry(e['a']))
            self.assertEqual(a.geometry(e['b']).shape,a.geometry(e['b']+10).shape)
            self.assertLess(np.max(np.linalg.norm(a.settled[:,:,:2],axis=-1)),.070)

    def test_shell_fan_and_tail(self):
        for e in EVENTS[5:10]:
            s=np.stack([stroke(e,t) for t in np.linspace(0,1,101)])
            self.assertGreater(s[40,2],s[0,2]+7.)
            self.assertLess(s[-1,2],s[0,2])
            self.assertGreater(np.ptp(s[:,3]),8.9)
            self.assertLess(np.linalg.norm(s[35,:2]-s[0,:2]),4.)
            self.assertGreater(np.linalg.norm(s[-1,:2]-s[35,:2]),20.)
            self.assertTrue(np.all(np.diff(s[35:,6])<=0))
            a=Icing(e)
            width=np.ptp(np.linalg.norm(a.settled[:,:,:2],axis=-1),axis=1)
            self.assertGreater(width[int(.32*len(width))],4*width[int(.88*len(width))])

    def test_swirl_twist_is_not_orbit(self):
        s=np.stack([stroke(EVENTS[-1],t) for t in np.linspace(0,1,601)])
        r=np.linalg.norm(s[:,:2],axis=1)
        theta=np.degrees(np.unwrap(np.arctan2(s[:,1],s[:,0])))
        self.assertTrue(np.all(np.diff(r)<0))
        self.assertTrue(np.all(np.diff(s[:,2])>0))
        self.assertAlmostEqual(theta[-1]-theta[0],752.)
        self.assertAlmostEqual(s[-1,5]-s[0,5],48.)


class Simulation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model,cls.tr,cls.report=run()

    def test_whole_cake(self):
        tr=self.tr
        self.assertEqual(self.report['motifs'],11)
        self.assertEqual(tr.plan.summary['ik_targets'],3106)
        self.assertEqual(tr.plan.steps,43125)
        self.assertTrue(np.isfinite(tr.q).all())
        self.assertGreater(tr.gap_mm.min(),2.)
        self.assertLess(tr.e_mm.max(),.05)
        self.assertLess(tr.e_deg.max(),.01)
        self.assertGreater(tr.summary['min_joint_margin_deg'],5.)
        self.assertEqual(tr.summary['station_contacts'],0)
        self.assertEqual(tr.summary['saturated_steps'],0)
        # Never allow a kinematic replay to masquerade as the dynamic test.
        self.assertGreater(np.max(abs(tr.q-tr.qref)),1e-6)
        self.assertGreater(np.max(abs(tr.torque[:,1])),5.)
        self.assertTrue(np.allclose(tr.q[0],tr.qref[0]))
        self.assertAlmostEqual(tr.t[-1],(COUNT-1)/FPS)

    def test_approach_retract_and_exports(self):
        with tempfile.TemporaryDirectory() as tmp:
            for task,count in [('star',2),('shell',1),('swirl',1)]:
                m,tr,report=run(task,count)
                self.assertGreater(tr.state[0,2],40.)
                self.assertGreater(tr.state[-1,2],40.)
                self.assertEqual(tr.state[0,6]+tr.state[-1,6],0.)
                self.assertEqual(report['motifs'],count)
                self.assertEqual(len(set(tr.motif)),count)
            folder=Path(tmp)/'数据'
            save(folder,tr,report)
            model=mj.MjModel.from_xml_path(str(folder/'station.xml'))
            self.assertEqual(model.nkey,1)
            data=mj.MjData(model)
            mj.mj_resetDataKeyframe(model,data,0)
            mj.mj_forward(model,data)
            np.testing.assert_allclose(data.site('nozzle').xpos,tr.xyz[0],atol=1e-9)
            self.assertEqual(data.ncon,0)
            with np.load(folder/'trace.npz') as raw:
                np.testing.assert_allclose(raw['q'],tr.q)
                np.testing.assert_allclose(raw['target'],tr.target)
            self.assertEqual(json.loads((folder/'summary.json').read_text(encoding='utf8')),report)
            with open(folder/'trace.csv',encoding='utf-8-sig',newline='') as f:
                rows=list(csv.reader(f))
            self.assertTrue(all(len(r)==len(rows[0]) for r in rows))
            self.assertEqual(float(rows[-1][0]),tr.t[-1])

    def test_limits_retime_and_replan(self):
        recipe=Recipe('shell',CENTER,1)
        regular=make_plan(self.model,recipe)
        slow=make_plan(self.model,recipe,speed=2.,max_velocity=28.,max_acceleration=145.)
        self.assertGreater(slow.duration,regular.duration)
        np.testing.assert_allclose(regular.q,slow.q,atol=1e-10)
        self.assertLessEqual(max(slow.summary['max_velocity_deg_s']),28.)
        self.assertLessEqual(max(slow.summary['max_acceleration_deg_s2']),145.)
        center=CENTER+np.array([.003,.005,.001])
        _,tr,_=run('shell',1,center)
        self.assertGreater(np.max(abs(tr.plan.q-regular.q)),1e-3)
        self.assertLess(tr.e_mm.max(),.05)

    def test_mass_bias_and_failure_cases(self):
        _,tr,_=run('shell',1,mass_g=180,assumed_g=160)
        self.assertGreater(tr.e_mm.max(),.5)
        self.assertLess(tr.e_mm.max(),.8)
        for args in [dict(task='shell',count=1,mass_g=200,assumed_g=160),
                     dict(task='shell',count=6),dict(task='all',count=1),
                     dict(center=np.array([1.2,0.,.077])),dict(center=np.array([.648,0.,.077])),
                     dict(center=np.array([.207,.305,.077])),dict(speed=0)]:
            with self.assertRaises(PlanningError): run(**args)


if __name__=='__main__': unittest.main()
