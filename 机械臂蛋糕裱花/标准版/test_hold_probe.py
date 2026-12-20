import unittest
from unittest.mock import Mock, patch
import numpy as np
import dry_run as live
import hold_probe as probes
from shell_path import PlanningError, build_hold
from test_hardware import FakeArm

POSE = [-7.129,.173,.305,.694,-2.237,-11.925]


class ProbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.study = build_hold(POSE, 120.)

    def test_comparison(self):
        with patch('socket.socket', side_effect=AssertionError("CAN access")):
            old = probes.select_hold(self.study, 'sdk')
            np.testing.assert_allclose(old.gravity[0,1:4], [1.52186,6.62023,1.99668],atol=.001)
            np.testing.assert_array_equal(old.angles, self.study.angles)
            with patch.object(probes,'sdk_gravity',return_value=np.ones(6)*100), self.assertRaises(PlanningError):
                probes.select_hold(self.study, 'sdk')

    def test_hold_modes(self):
        for mode in ('zero','sdk'):
            study=probes.select_hold(self.study,mode)
            d=FakeArm()
            clock=[1000000000]
            def advance(t):
                clock[0]+=round(t*1e9)
            with patch.object(live.time,'monotonic_ns',side_effect=lambda: clock[0]), \
                    patch.object(live.time,'sleep',side_effect=advance):
                self.assertIs(live.execute(d, study, hold_only=True, automatic=True), True)
            self.assertEqual(d.switches,[True,False])
            self.assertTrue(np.all(np.array(d.qs)==study.angles[0]))
            np.testing.assert_allclose(np.max(np.abs(d.taus),axis=0),abs(study.gravity[0]))
            np.testing.assert_array_equal(d.taus[-1],np.zeros(6))

    def test_enable_only(self):
        for iq in (0.,3.):
            d=Mock()
            d.motors=[Mock() for _ in range(6)]
            for motor,pos in zip(d.motors,self.study.rest):
                motor.robstride_get_param_f32_host_id.side_effect=lambda r,h,t,p=pos: p if r==probes.POS else iq
            if iq:
                with self.assertRaisesRegex(PlanningError,'纯使能'):
                    probes.enable_only(d,self.study.rest,live.StopRequest())
            else:
                self.assertTrue(probes.enable_only(d,self.study.rest,live.StopRequest()))
            self.assertEqual([c.args[1] for c in d.switch.call_args_list],[True,False])
            d.setpoint.assert_not_called()
            for motor in d.motors:
                motor.send_mit.assert_not_called()

    def test_read_error_disables(self):
        d=Mock()
        d.motors=[Mock() for _ in range(6)]
        d.motors[0].robstride_get_param_f32_host_id.side_effect=TimeoutError
        with self.assertRaises(TimeoutError):
            probes.enable_only(d,self.study.rest,live.StopRequest())
        self.assertEqual([c.args[1] for c in d.switch.call_args_list],[True,False])
