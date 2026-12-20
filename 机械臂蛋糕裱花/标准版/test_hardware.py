"""CAN traffic and safety checks run only against test doubles. No physical commands."""
import contextlib
import io
import math
import signal
import socket
import struct
import sys
import unittest
from dataclasses import replace
from unittest.mock import Mock, patch

import numpy as np

import arm_check as diag
import dry_run as live
from shell_path import PlanningError, build, check_fold, home_reference, retreat, HZ, BRAKE_TICKS
from 油纸六轴 import StatusFrame

OBSERVED = [47.493, -.188, .266, -.053, -.914, 28.015]
FIXTURE = [11., .3, .27, -.06, -1.12, 35.54]   # synthetic in-range fold only
D17 = [.183, -.188, .266, -.057, -.896, -.004]  # operator's 6/6 readout


def packet(motor=6, reg=diag.POS, val=.49, code=0):
    return diag.FRAME.pack(0x910000FD | (code << 16) | (motor << 8), 8, struct.pack("<H2xf", reg, val))


class Diagnostics(unittest.TestCase):
    def test_read_only(self):
        for i in range(1, 8):
            for reg in diag.FORMATS:
                aid, n, data = diag.FRAME.unpack(diag.read_request(i, reg))
                self.assertEqual((aid, n, data), (0x9100FD00+i, 8, struct.pack("<H6x", reg)))
        for i, reg in [(0, diag.POS), (8, diag.POS), (6, 0x7029), (6, 0x7016)]:
            with self.assertRaises(ValueError):
                diag.read_request(i, reg)

    def test_strict_reply(self):
        self.assertAlmostEqual(diag.value_from_reply(packet(), 6, diag.POS), .49, places=6)
        for p in [packet(7), packet(reg=diag.IQ), packet(code=1), packet(val=math.nan),
                  packet()[:-1], diag.read_request(6, diag.POS)]:
            with self.assertRaises(diag.CheckError):
                diag.value_from_reply(p, 6, diag.POS)
        sock = Mock()
        sock.recv.side_effect = socket.timeout()
        sock.send.return_value = 16
        with self.assertRaisesRegex(diag.CheckError, "超时"):
            diag.read(sock, 6, diag.POS)

    def test_busy_bus_no_queries(self):
        with patch.object(diag, "interface"), patch.object(diag.socket, "socket") as ctor:
            sock = ctor.return_value.__enter__.return_value
            sock.recv.return_value = packet()
            with self.assertRaisesRegex(diag.CheckError, "已有流量"):
                diag.survey()
            sock.send.assert_not_called()

    def test_j6_is_calculation_only(self):
        deg = list(OBSERVED)
        with patch.object(socket, "socket", side_effect=AssertionError("CAN access")):
            (raw, candidate), issues = diag.compare_tips(deg, 28.015)
        self.assertEqual(deg, OBSERVED)
        self.assertAlmostEqual(raw[1][2], 112.6, delta=.15)
        self.assertAlmostEqual(candidate[1][2], 98.2, delta=.15)
        self.assertAlmostEqual(candidate[2], 96.2, delta=.15)
        self.assertAlmostEqual(np.linalg.norm(raw[1][:2]-candidate[1][:2]), 57.7, delta=.2)
        self.assertTrue(issues[0].startswith("J2 "))
        with self.assertRaises(ValueError):
            diag.compare_tips(deg, math.nan)

    def test_reject_pose_before_any_write(self):
        for pose in [OBSERVED, [11., -.188, *OBSERVED[2:]], FIXTURE+[0.], [np.nan]*6]:
            with self.assertRaises(PlanningError):
                check_fold(pose)
        rows = [diag.Result(i, a, .01, 0, .01, 48, 49, 0) for i, a in enumerate(OBSERVED, 1)]
        with patch.object(live, "survey", return_value=rows), patch.object(live, "driver") as backend, \
                patch.object(sys, "argv", ["dry_run.py"]), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(live.main(), 2)
            backend.assert_not_called()

    def test_start_reports_each_axis_and_cause(self):
        rows = [diag.Result(i, q, .01, 0, 0., 48., 49., 0.) for i,q in enumerate(D17, 1)]
        rows[0] = replace(rows[0], peak_iq=.2)
        rows[2] = replace(rows[2], peak_iq=5.954)
        rows[3] = replace(rows[3], mode=1)
        rows[4] = replace(rows[4], low=43.)
        with self.assertRaises(PlanningError) as error:
            live.start_angles(rows)
        for reason in ("J1 |Iq|峰值 0.2000", "J3 |Iq|峰值 5.9540", "J4 控制模式", "J5 母线"):
            self.assertIn(reason, str(error.exception))

    def test_no_m7_no_global_disable(self):
        with patch.object(socket, "socket", side_effect=AssertionError("CAN access")):
            factory, listener = Mock(), Mock()
            d = live.Drives(factory, listener)
            self.assertEqual([c.args[0] for c in factory.return_value.add_robstride_motor.call_args_list],
                             [1, 2, 3, 4, 5, 6])
            d.close()
            factory.return_value.shutdown.assert_not_called()
            factory.return_value.disable_all.assert_not_called()
            factory.return_value.enable_all.assert_not_called()
            factory.return_value.add_robstride_motor.return_value.disable.assert_not_called()

    def test_stale_status_rejected(self):
        d = live.Drives(Mock(), Mock())
        d.after = 100_000_000
        old = StatusFrame(0., 0., 0., 25., 0, 2, 0, d.after-1)
        d.watch.first_fault = None
        d.watch.reply_snapshot.return_value = dict.fromkeys(live.JOINTS, old)
        with patch.object(live.time, "monotonic_ns", return_value=d.after+1_000_000):
            with self.assertRaisesRegex(RuntimeError, "feedback unavailable"):
                d.feedback()
        d.close()

    def test_per_axis_timestamp_and_report_is_not_an_ack(self):
        d = live.Drives(Mock(), Mock())
        self.addCleanup(d.close)
        d.after = 100_000_000
        d.issued = [d.after+100*i for i in range(6)]
        frame = StatusFrame(0., 0., 0., 25., 0, 2, 0, d.after+450)
        d.watch.first_fault = None
        replies = dict.fromkeys(live.JOINTS, frame)
        d.watch.reply_snapshot.return_value = replies
        newer = replace(frame, received_monotonic_ns=d.after+1500)
        d.watch.snapshot.return_value = dict.fromkeys(live.JOINTS, newer)
        with patch.object(live.time, "monotonic_ns", return_value=d.after+1_000_000):
            with self.assertRaisesRegex(PlanningError, "joint6"):
                d.feedback()
            replies["joint6"] = newer
            self.assertEqual(len(d.feedback()), 6)
            d.watch.first_fault = ("joint2", replace(frame, fault_bits=1))
            with self.assertRaisesRegex(RuntimeError, "joint2"):
                d.feedback()

    def test_no_negative_j2_command_even_under_fault(self):
        d = live.Drives(Mock(), Mock())
        self.addCleanup(d.close)
        d.energized = True
        with self.assertRaises(PlanningError):
            d.setpoint(np.radians(D17), np.zeros(6))
        d.motors[0].send_mit.assert_not_called()

    def test_rest_identity_and_no_rezero(self):
        raw = np.array(D17)
        self.assertEqual(home_reference(raw)[1], 0.)
        self.assertEqual(raw[1], D17[1])
        for yaw in (-.5, .176, 2., 3.669, 4.):
            pose = [yaw, *D17[1:]]
            self.assertAlmostEqual(math.degrees(home_reference(pose)[0]), yaw)
        for i, wrong in enumerate([15.1, -.28, -.02, 3.1, -3.1, 45.1]):
            altered = raw.copy()
            altered[i] = wrong
            with self.subTest(i=i), self.assertRaises(PlanningError):
                home_reference(altered)
        rows = [diag.Result(i, a, .01, 0, .01, 48, 49, 0, position_speed_peak=.005) for i, a in enumerate(D17, 1)]
        with contextlib.redirect_stdout(io.StringIO()):
            np.testing.assert_array_equal(live.inspect_start(rows), D17)
        with patch.object(live, "show_pose", return_value=["J2 低于模型", "模型存在接触"]), \
                contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(PlanningError, "接触"):
            live.inspect_start(rows)


class SupportChecks(unittest.TestCase):
    def test_switch_uses_speed_and_position_on_standby_and_enable(self):
        # Known J3 standby report -0.0855 rad/s at +0.264 degrees.
        q = np.radians(D17)
        cases = ((0, -.2104, .017, True), (1, .084, 0., True),
                 (2, -.0855, -.002, True), (2, -.0855, .08, False),
                 (2, -.25, 0., False), (3, -.0841, .013, True),
                 (5, -.106, .022, True), (3, .0841, .08, False), (3, .15, 0., False))
        for enable in (False, True):
            for i, vel, shift, ok in cases:
                with self.subTest(axis=i+1, vel=vel, shift=shift, enable=enable):
                    d = live.Drives(Mock(), Mock())
                    d.watch.first_fault = None
                    frames = [StatusFrame(x, 0., 0., 25., 0, 2 if enable else 0, 0, 101) for x in q]
                    frames[i] = replace(frames[i], pos=q[i]+math.radians(shift), vel=vel)
                    d.watch.reply_snapshot.return_value = dict(zip(live.JOINTS, frames))
                    with patch.object(live.time, "monotonic_ns", side_effect=[100, 110]*6):
                        if ok:
                            self.assertEqual(d.switch(q, enable), [25.]*6)
                        else:
                            with self.assertRaisesRegex(PlanningError, f"J{i+1} .*rad/s"):
                                d.switch(q, enable)
                    if not enable:
                        d.motors[0].enable.assert_not_called()
                    d.close()

    @staticmethod
    def fresh(k):
        return [StatusFrame(x, 0., 0., 25., 0, 2, 0, (k+1)*live.PERIOD_NS)
                for x in np.radians(D17)]

    def test_each_axis_needs_full_window_rejects_drift_and_sustained_motion(self):
        for i in range(6):
            for kind in ("single", "drift", "moving", "reversing"):
                with self.subTest(axis=i+1, kind=kind):
                    w = live.SupportStillness()
                    for k in range(live.STILL_TICKS):
                        frames = self.fresh(k)
                        speed = {"single": -.0855 if k == 2 else .01, "drift": .005,
                                 "moving": .061, "reversing": (-1)**k*.061}[kind]
                        offset = {"single": (k%2)*.022, "drift": k*.004,
                                  "moving": k*.005, "reversing": (-1)**k*.033}[kind]
                        frames[i] = replace(frames[i], pos=math.radians(D17[i]+offset), vel=speed)
                        if k == live.STILL_TICKS-1 and kind != "single":
                            with self.assertRaisesRegex(PlanningError, f"J{i+1} .*位置极差"):
                                w.add(frames)
                            with self.assertRaisesRegex(PlanningError, "未通过检查"):
                                w.require_full()
                        else:
                            w.add(frames)
                        if k == 5:
                            with self.assertRaisesRegex(PlanningError, "反馈不足"):
                                w.require_full()
                    if kind == "single":
                        w.require_full()

    def test_each_timestamp_must_advance(self):
        for i in range(6):
            w = live.SupportStillness()
            old = self.fresh(0)
            w.add(old)
            frames = self.fresh(1)
            frames[i] = old[i]
            with self.subTest(axis=i+1), self.assertRaisesRegex(PlanningError, f"J{i+1} .*时间未更新"):
                w.add(frames)

    def test_j2_transition_never_qualifies_as_still(self):
        n = live.STILL_TICKS
        w = live.SupportStillness()
        for k in range(n):
            frames = self.fresh(k)
            frames[1] = replace(frames[1], pos=math.radians(-.188*k/(n-1)))
            w.add(frames, transferring_j2=True)
        with self.assertRaisesRegex(PlanningError, "反馈不足"):
            w.require_full()
        for k in range(n, 2*n-1):
            w.add(self.fresh(k))
        with self.assertRaisesRegex(PlanningError, "反馈不足"):
            w.require_full()
        w.add(self.fresh(2*n-1))
        w.require_full()

    def test_j2_transfer_still_rejects_velocity_and_other_axis_drift(self):
        for i in (1, 2):
            w = live.SupportStillness()
            with self.subTest(axis=i+1), self.assertRaisesRegex(PlanningError, f"J{i+1} .*禁止继续"):
                for k in range(live.STILL_TICKS):
                    frames = self.fresh(k)
                    frames[i] = replace(frames[i], pos=frames[i].pos+math.radians((.03 if i == 1 else .004)*k),
                                        vel=0.)
                    w.add(frames, transferring_j2=True)

    def test_stationary_register_noise_uses_timed_positions_instead(self):
        # Raw J6 mechVel at the screenshot medians. Position span 0.011 degrees.
        speeds = [-.0376]*4 + [-.0528]*4 + [.07]
        k = [-1]
        def read(sock, motor, reg, reports):
            if motor == 1 and reg == diag.POS:
                k[0] += 1
            pos = D17[motor-1]
            if motor == 6:
                pos += (k[0]%2)*.011 if not drift else k[0]*.005
            return {diag.POS: math.radians(pos), diag.MODE: 0,
                    diag.SPEED: speeds[k[0]%9] if motor == 6 else 0.,
                    diag.BUS: 48., diag.IQ: 0.}[reg]
        with patch.object(diag, "interface"), patch.object(diag, "counters"), \
                patch.object(diag.socket, "socket"), patch.object(diag, "receive", return_value=None), \
                patch.object(diag, "read", side_effect=read), patch.object(diag.time, "sleep"), \
                patch.object(diag.time, "monotonic_ns", side_effect=lambda: (k[0]+1)*40_000_000):
            drift = False
            live.reread(np.array(D17), brief=True)
            drift = True
            k[0] = -1
            with self.assertRaisesRegex(PlanningError, "J6 .*位置极差"):
                live.reread(np.array(D17), brief=True)

    def test_pre_switch_reread_rejects_missing_measurements_and_motion(self):
        good = [diag.Result(i, a, .013, 0, .01, 48, 49, 0, .0841, .0528, .004)
                for i, a in enumerate(D17, 1)]
        with patch.object(live, "survey", return_value=good) as read:
            live.reread(np.array(D17), brief=True)
            read.assert_called_once_with(diag.ARM, rounds=25, verbose=False)
        for change in (dict(position_speed_peak=None), dict(position_speed_peak=.06),
                       dict(position_speed_peak=math.nan), dict(span=.061), dict(peak_iq=.2),
                       dict(mode=1), dict(low=34.)):
            rows = good.copy()
            rows[3] = replace(rows[3], **change)
            with patch.object(live, "survey", return_value=rows), self.assertRaisesRegex(PlanningError, "J4"):
                live.reread(np.array(D17))

    def test_reject_filter_clock_gaps_and_position_jump(self):
        for delta in (0., -.01, .101):
            with self.assertRaises(ValueError):
                live.estimate_velocity(0., 0., 0., delta)
        w = live.SupportStillness()
        w.add(self.fresh(0))
        frames = self.fresh(1)
        frames[2] = replace(frames[2], pos=frames[2].pos+.003)
        with self.assertRaisesRegex(PlanningError, "J3 .*位置差分速度"):
            w.add(frames)

    def test_type24_does_not_substitute_for_enable_ack(self):
        d = live.Drives(Mock(), Mock())
        self.addCleanup(d.close)
        d.watch.first_fault = None
        d.watch.reply_snapshot.return_value = {}
        d.watch.snapshot.return_value = dict(zip(live.JOINTS, self.fresh(1)))
        with patch.object(live.time, "monotonic_ns", side_effect=[1, 41_000_001]), \
                self.assertRaisesRegex(PlanningError, "J1 .*类型 2"):
            d.switch(np.radians(D17), True)
        self.assertEqual((d.enable_attempts,d.enabled_acks,d.mit_cycles), (1,0,0))
        d.motors[0].enable.assert_called_once()
        d.motors[0].send_mit.assert_not_called()


class FakeArm:
    def __init__(self, fail=None, callback=None):
        self.fail = fail
        self.switches = []
        self.count = 0
        self.qs = []
        self.taus = []
        self.callback = callback

    def switch(self, q, enable):
        self.switches.append(enable)
        return [25.]*6

    def setpoint(self, q, tau, *, j2_gain=1.):
        self.q = q
        self.count += 1
        self.qs.append(q)
        self.taus.append(tau)
        if self.callback:
            self.callback(self)

    def feedback(self):
        frames = [StatusFrame(x, 0., t, 25., 0, 2, 0, self.count*live.PERIOD_NS) for x, t in zip(self.q, self.taus[-1])]
        if self.count == 210:
            if self.fail == "missing":
                return frames[:-1]
            if self.fail == "stop":
                raise KeyboardInterrupt()
            if self.fail:
                frames[0] = replace(frames[0], **self.fail)
        return frames


class Playback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(socket, "socket", side_effect=AssertionError("CAN access")):
            cls.study = build(FIXTURE, 100.)

    def play(self, drive, *, stop=None, gate=None):
        now = [500_000_000]

        def advance(seconds):
            now[0] += round(seconds*1e9)

        with patch.object(live.time, "monotonic_ns", side_effect=lambda: now[0]), \
                patch.object(live.time, "sleep", side_effect=advance), \
                patch.object(socket, "socket", side_effect=AssertionError("CAN access")), \
                contextlib.redirect_stdout(io.StringIO()):
            live.execute(drive, self.study, gate=gate or (lambda *args: True), stop=stop)

    def test_supported_drift_stops_ramp_before_shell(self):
        initial = self.study.gravity[0,1]
        class Lift(FakeArm):
            def feedback(self):
                f = super().feedback()
                offset = math.radians(.43 * self.taus[-1][1]/initial)
                f[1] = replace(f[1], pos=f[1].pos+offset)
                return f
        d = Lift()
        with contextlib.redirect_stderr(io.StringIO()) as log:
            self.play(d)
        self.assertIn("[RAMP]", log.getvalue())
        self.assertEqual(d.switches, [True, False])
        self.assertTrue(np.all(np.array(d.qs) == self.study.angles[0]))
        self.assertLess(max(t[1]/initial for t in d.taus), .5)
        np.testing.assert_array_equal(d.taus[-1], np.zeros(6))

    def test_abrupt_j2_shift_still_trips(self):
        class Jump(FakeArm):
            def feedback(self):
                f = super().feedback()
                if self.count == 102:
                    f[1] = replace(f[1], pos=f[1].pos+math.radians(.371))
                return f
        d = Jump()
        with contextlib.redirect_stderr(io.StringIO()) as log, self.assertRaisesRegex(PlanningError, "J2 跟踪偏差"):
            self.play(d)
        self.assertIn("[RAMP]", log.getvalue())
        self.assertEqual(d.switches, [True])

    def test_complete_model(self):
        self.assertGreater(self.study.clearance, 62.)
        self.assertEqual(self.study.samples, 2*len(self.study.angles))
        self.assertEqual(self.study.angles.shape[1], 6)
        np.testing.assert_allclose(self.study.angles[0], self.study.angles[-1], atol=1e-10)
        d = FakeArm()
        self.play(d)
        self.assertEqual(d.switches, [True, False])
        self.assertGreaterEqual(len(d.qs), len(self.study.angles))

    def test_reversal_splices_and_dwell_boundaries(self):
        s = self.study
        a, b, last = s.cuts
        self.assertLessEqual(s.brake_accel, 25.)
        for k in [0, 1, a//2, a-1, a, a+1, a+HZ, a+HZ+1, (a+b)//2,
                  b-HZ-1, b-HZ, b-1, b, b+1, last-1, last]:
            indices = list(retreat(k, s.cuts))
            with self.subTest(k=k):
                if k >= b-HZ:
                    self.assertEqual(indices, list(range(k+1, last+1)))
                elif a <= k <= a+HZ:
                    self.assertEqual(indices, list(range(a-1, -1, -1)))
                elif k:
                    self.assertEqual(max(indices), k+BRAKE_TICKS/2)
                    self.assertEqual(indices[-1], 0)
                q = np.vstack([s.angles[max(k-2, 0):k+1],
                               *[s.sample(i)[0] for i in indices], s.angles[0], s.angles[0]])
                v = np.degrees(np.diff(q, axis=0))*HZ
                self.assertLessEqual(abs(v).max(), 12.00001)
                self.assertLessEqual(abs(np.diff(v, axis=0)).max()*HZ, 25.)

    def test_ctrl_c_during_motion_and_repeated_during_return(self):
        s = self.study
        a, b, last = s.cuts
        offset = HZ+1+HZ//4
        for k in [a//2, (a+b)//2, (b+last)//2]:
            stop = live.StopRequest()
            gates = []

            def interrupt(d):
                if d.count in (offset+k, offset+k+20):
                    signal.raise_signal(signal.SIGINT)

            def gate(word, msg, hold):
                gates.append(word)
                if word == "REST":
                    self.assertEqual(d.switches, [True])
                    np.testing.assert_allclose(d.qs[-1], s.angles[0])
                    stop.request()
                    hold()
                return True

            d = FakeArm(callback=interrupt)
            original = signal.getsignal(signal.SIGINT)
            with self.subTest(k=k), live.controlled_signals(stop):
                self.play(d, stop=stop, gate=gate)
            self.assertIs(original, signal.getsignal(signal.SIGINT))
            self.assertTrue(stop.requested)
            expected = [s.sample(i)[0] for i in retreat(k, s.cuts)]
            np.testing.assert_allclose(d.qs[offset+k:offset+k+len(expected)], expected)
            self.assertEqual(gates, ["GO", "REST"])
            self.assertEqual(d.switches, [True, False])
            np.testing.assert_allclose(d.taus[-1], np.zeros(6))

    def test_cancel_before_enable_in_ramp_and_go_timeout(self):
        stop = live.StopRequest()
        stop.request()
        d = FakeArm()
        self.play(d, stop=stop)
        self.assertFalse(d.switches)
        for phase in ("ramp", "go", "timeout"):
            stop = live.StopRequest()
            gates = []

            def gate(word, msg, hold):
                gates.append(word)
                if word == "GO" and phase == "go":
                    stop.request()
                hold()
                return word == "REST" or phase != "timeout"

            d = FakeArm(callback=lambda d: stop.request() if phase == "ramp" and d.count == 4 else None)
            self.play(d, stop=stop, gate=gate)
            self.assertEqual(gates, ["REST"] if phase == "ramp" else ["GO", "REST"])
            self.assertTrue(np.all(np.array(d.qs) == self.study.angles[0]))
            self.assertEqual(d.switches, [True, False])

    def test_abort_is_not_disable_authorization(self):
        stop = live.StopRequest()
        d = FakeArm(fail="missing", callback=lambda d: stop.request() if d.count == 180 else None)
        with self.assertRaises(PlanningError):
            self.play(d, stop=stop)
        self.assertEqual((d.count, d.switches), (210, [True]))
        d = FakeArm()
        with self.assertRaisesRegex(PlanningError, "支撑确认"):
            self.play(d, gate=lambda *args: False)
        self.assertEqual(d.switches, [True])

    def test_support_measurements_required_during_unload(self):
        s = self.study
        watch = live.Watchdog(s)
        frames = [StatusFrame(x, 0., 0., 25., 0, 2, 0, 0) for x in s.angles[0]]
        for change in [dict(vel=.25), dict(pos=frames[1].pos+math.radians(.17))]:
            statuses = frames.copy()
            statuses[1] = replace(frames[1], **change)
            with self.assertRaisesRegex(PlanningError, "禁止"):
                watch.inspect(s.angles[0], s.tips[0], statuses, supported=True, settled=True, unloaded=True)

    def test_j2_continuous_motion_blocks_unload(self):
        s = self.study
        watch = live.Watchdog(s)
        with self.assertRaisesRegex(PlanningError, "J2 .*位置极差"):
            for k in range(live.STILL_TICKS):
                frames = [StatusFrame(x, 0., 0., 25., 0, 2, 0, (k+1)*live.PERIOD_NS) for x in s.rest]
                frames[1] = replace(frames[1], vel=0., pos=s.rest[1]+math.radians(.004*k))
                watch.inspect(s.angles[0], s.tips[0], frames, supported=True, settled=True, unloaded=True)

    def test_support_noise_and_true_movement_during_release(self):
        # Test the actual release path. The final quarter-second must stay
        # on the rest even when the preceding hold window was good.
        class NoisyArm(FakeArm):
            def feedback(self):
                frames = super().feedback()
                if self.count % 8 == 0:
                    frames[2] = replace(frames[2], pos=frames[2].pos-math.radians(.002), vel=-.0855)
                speed = -.0841 if self.count % 7 == 0 else .014
                shift = math.radians(.011 if self.count % 2 else 0.)
                if drift and self.count >= last-9:
                    shift += math.radians(.08)
                frames[3] = replace(frames[3], pos=frames[3].pos+shift, vel=speed)
                return frames

        drift = False
        good = NoisyArm()
        self.play(good)
        self.assertEqual(good.switches, [True, False])
        last = good.count
        drift = True
        bad = NoisyArm()
        with self.assertRaisesRegex(PlanningError, "J4 .*位置"):
            self.play(bad)
        self.assertEqual(bad.switches, [True])

    def test_no_advance_on_fault(self):
        for f in ("missing", "stop", dict(temperature_c=62), dict(fault_bits=1), dict(torq=22.),
                  dict(vel=1.), dict(mode_state=0), dict(pos=1.), dict(pos=np.nan)):
            d = FakeArm(f)
            with self.subTest(f=f), self.assertRaises(KeyboardInterrupt if f == "stop" else PlanningError):
                self.play(d)
            self.assertEqual(d.count, 210)
            self.assertEqual(d.switches, [True])


class DrySession(unittest.TestCase):
    """Exercise actual prompts and release checks with no transport present."""

    def test_choose_only_explicit_modes(self):
        with patch.object(live, "check_terminal"), patch.object(live, "driver") as backend, \
                patch.object(live, "survey") as reads, contextlib.redirect_stdout(io.StringIO()):
            for answer in ("", "11", "-1", "GO", "DRY", "1 0"):
                with patch("builtins.input", return_value=answer), self.assertRaises(PlanningError):
                    live.session()
            backend.assert_not_called()
            reads.assert_not_called()

    def test_automatic_requires_supported_fold(self):
        with patch.object(live, "build") as plan, self.assertRaisesRegex(PlanningError, "起姿"):
            live.prepare(np.array(OBSERVED), True)
        plan.assert_not_called()

    def test_supported_home_interrupt_and_post_release(self):
        self.run_mode(["0", "DRY", "324 -5 98", "STANDBY", "ARM"], interrupt=True)

    def test_j2_must_stay_between_the_reference_and_support_during_transfer(self):
        s = self.dry_study
        for angle in (-.249, .08):
            frames = SupportChecks.fresh(1)
            frames[1] = replace(frames[1], pos=math.radians(angle))
            with self.subTest(degrees=angle), self.assertRaisesRegex(PlanningError, "J2 卸力过渡位置"):
                live.Watchdog(s).inspect(s.angles[0], s.tips[0], frames,
                                         supported=True, settled=True, transferring=True)

    def test_only_one_input_automatic_complete(self):
        self.run_mode(["1"], interrupt=False)

    def test_only_one_input_automatic_interrupt(self):
        self.run_mode(["1"], interrupt=True)

    def test_guided_accepts_empty_mass_and_xyz_at_d17_home(self):
        self.run_mode(["0", "", "", "STANDBY", "ARM"], interrupt=True)

    @classmethod
    def setUpClass(cls):
        with patch.object(socket, "socket", side_effect=AssertionError("CAN access")):
            cls.dry_study = build(D17, 120.)

    def test_hold_never_starts_trajectory(self):
        self.run_mode(["1"], interrupt=False, only=True)

    def run_mode(self, answers, *, interrupt, only=False):
        quick = answers[0] == "1"
        rows = [diag.Result(i, a, .01, 0, .01, 48, 49, 0, position_speed_peak=.005) for i, a in enumerate(D17, 1)]
        now = [500_000_000]
        calls = []
        gains = []

        self_study = self.dry_study

        class Offline(live.Preview):
            energized = False

            def switch(self, q, enable):
                self.energized = enable
                calls.append("enable" if enable else "standby")
                return [25.]*6

            def setpoint(self, q, tau, *, j2_gain=1.):
                if not self.energized or q[1] < 0:
                    raise AssertionError("invalid motor target")
                if only:
                    np.testing.assert_array_equal(q, self_study.angles[0])
                gains.append(j2_gain)
                if interrupt and len(gains) in (350, 370):
                    signal.raise_signal(signal.SIGINT)
                super().setpoint(q, tau, j2_gain=j2_gain)

            def close(self):
                calls.append("close")

        def gate(word, message, hold):
            calls.append(word)
            hold()
            return True

        def survey(ids, **kwargs):
            self.assertEqual(ids, diag.ARM)
            calls.append("read")
            return rows

        def advance(seconds):
            now[0] += round(seconds*1e9)

        original = live.execute

        def playback(d, s, stop, *, automatic, hold_only):
            self.assertEqual(hold_only, only)
            self.assertEqual(automatic, quick)
            self.assertEqual(s.mass, 120.)
            self.assertEqual(s.samples, 2*len(s.angles)-1+13)
            self.assertLess(s.rest[1], 0)
            self.assertTrue(np.all(s.angles[:, 1] >= 0.))
            self.assertAlmostEqual(s.rest_tip[2], 98.2, delta=.15)
            watch = live.Watchdog(s)
            frames = [StatusFrame(x, 0., 0., 25., 0, 2, 0, 0) for x in s.rest]
            watch.inspect(s.angles[0], s.tips[0], frames, supported=True)
            frames[1] = replace(frames[1], pos=math.radians(-.27))
            with self.assertRaisesRegex(PlanningError, "限位"):
                watch.inspect(s.angles[0], s.tips[0], frames)
            with patch.object(live.time, "monotonic_ns", side_effect=lambda: now[0]), \
                    patch.object(live.time, "sleep", side_effect=advance):
                return original(d, s, gate=gate, stop=stop, automatic=automatic, hold_only=hold_only)

        with patch.object(socket, "socket", side_effect=AssertionError("CAN access")), \
                patch.object(live, "check_terminal"), patch.object(live, "driver"), \
                patch.object(live, "survey", side_effect=survey), \
                patch.object(live, "Drives", side_effect=lambda _: Offline()), \
                patch.object(live, "execute", side_effect=playback), \
                patch.object(live, "build", return_value=self.dry_study) as plan, \
                patch("builtins.input", side_effect=answers) as prompt, \
                contextlib.redirect_stdout(io.StringIO()):
            live.session(hold_only=only)
        self.assertEqual(prompt.call_count, len(answers))
        if only:
            plan.assert_not_called()
        else:
            plan.assert_called_once()
            np.testing.assert_array_equal(plan.call_args.args[0], D17)
            self.assertEqual(plan.call_args.args[1], 120.)
        self.assertEqual(calls, ["read", "read", "standby", "close", "read", "enable",
                                 *([] if quick else ["GO", "REST"]), "standby", "close", "read"])
        self.assertEqual(len(gains) < len(self.dry_study.angles), interrupt or only)
        self.assertEqual((gains[0], max(gains), gains[-1]), (0., 1., 0.))
        self.assertLess(max(abs(np.diff(gains))), .016)


if __name__ == "__main__":
    unittest.main()
