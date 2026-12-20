import signal
import socket
import unittest
from unittest.mock import patch, Mock
import numpy as np
import gravity_lock_6 as g
from shell_path import PlanningError

POSE = [-7.129,.164,.266,.690,-2.232,-11.353]


class LockTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.study = g.build_hold(POSE, 120.)

    def setUp(self):
        self.offline = patch.object(socket, 'socket', side_effect=AssertionError("no CAN"))
        self.offline.start()
        self.addCleanup(self.offline.stop)
        self.q = self.study.rest.copy()
        original = signal.getsignal(signal.SIGINT)
        self.algo = g.Computation(self.q)
        self.assertIs(original, signal.getsignal(signal.SIGINT))

    def test_actual_vendor_callback(self):
        states = []
        with patch.object(g.time, "perf_counter", side_effect=[0.]+[i*.01 for i in range(121)]):
            for i in range(121):
                q = self.q.copy()
                q[0] += min(max(i-55, 0),10)*.002
                phase, (pos,tau,kp,kd) = self.algo.step(q)
                states.append(phase)
                self.assertEqual(pos.shape, (6,))
                if phase == "FOLLOW":
                    np.testing.assert_allclose(pos,q)
                if not i:
                    np.testing.assert_allclose(kp,g.KP)
                    np.testing.assert_allclose(tau[1:4],[1.52075,6.62135,1.99483],atol=.001)
        self.assertEqual(states[0],"STARTUP")
        self.assertIn("FOLLOW",states)
        self.assertEqual(states[-1],"LOCKED")
        np.testing.assert_allclose(kp, 8.)
        np.testing.assert_allclose(kd, 1.)

    def test_limit(self):
        self.q[1] += np.radians(2.)
        _, command = self.algo.step(self.q)
        self.assertTrue(self.algo.limited[3])
        self.assertEqual(command[1][3],2.)

    def test_cycle(self):
        self.cycle(False)

    def test_startup_abort(self):
        self.cycle(True)

    def cycle(self, drift):
        stop = g.live.StopRequest()
        now = [1_000_000_000]
        commands = []
        switches = []
        def sleep(dt):
            now[0] += round(dt*1e9)
        class Fake:
            def switch(self, q, enable):
                switches.append(enable)
            def send_control(self, *cmd):
                commands.append(cmd)
                if len(commands) == 200:
                    stop.request()
            def feedback(self):
                pos,tau,_,_ = commands[-1]
                if drift:
                    pos = pos.copy()
                    pos[2] += np.radians(.43*tau[2]/6.62)
                return [g.live.StatusFrame(x,0.,t,25.,0,2,0,now[0]) for x,t in zip(pos,tau)]
        loop = g.Loop(self.study, Fake(), self.algo)
        def gate(word,msg,hold):
            self.assertEqual(word,'REST')
            self.assertEqual(switches,[True])
            hold()
            return True
        with patch.object(g.time,'monotonic_ns',side_effect=lambda:now[0]), \
             patch.object(g.time,'perf_counter',side_effect=lambda:now[0]/1e9), \
             patch.object(g.time,'sleep',side_effect=sleep):
            loop.run(stop,gate)
        self.assertEqual(switches,[True,False])
        if drift:
            self.assertLess(max(cmd[1][2] for cmd in commands),3.)
            self.assertIsNone(self.algo.ctrl._transition_started_at)
        else:
            self.assertIsNotNone(self.algo.ctrl._transition_started_at)
        np.testing.assert_allclose(commands[-1][1],0.)
        self.assertTrue(all(len(a)==6 for cmd in commands for a in cmd))

    def test_standard_zero(self):
        self.study = g.build_hold(np.zeros(6),120.)
        self.algo = g.Computation(self.study.rest)
        self.assertLess(self.algo.gravity(self.study.rest)[3],2.)
        self.cycle(False)

    def test_zero_feedback(self):
        from shell_path import home_reference
        q = np.array([0.,0.,-.0024,-.018,.009,-.002])
        self.assertEqual(home_reference(q)[2],0.)
        self.assertEqual(q[2],-.0024)
        s = g.build_hold(q,120.)
        w = g.live.Watchdog(s)
        frames = [g.live.StatusFrame(x,0.,0.,25.,0,2,0,1) for x in s.rest]
        from dataclasses import replace
        for i in (1,2):
            frames[i] = replace(frames[i], pos=((32766 / 32767) - 1) * (4*np.pi))
        w.inspect(s.angles[0],s.tips[0],frames,supported=True)
        frames[2] = replace(frames[2], pos=np.radians(-.03))
        with self.assertRaisesRegex(PlanningError,"限位"):
            w.inspect(s.angles[0],s.tips[0],frames,supported=True)

    def test_no_unchecked_write(self):
        drive = g.live.Drives.__new__(g.live.Drives)
        drive.energized = True
        drive.motors = [Mock() for _ in range(6)]
        drive.robot = Mock()
        with self.assertRaises(PlanningError):
            drive.send_control(self.q, np.zeros(6), g.KP*2, g.KD)
        drive.robot.arm.send_mit.assert_not_called()
