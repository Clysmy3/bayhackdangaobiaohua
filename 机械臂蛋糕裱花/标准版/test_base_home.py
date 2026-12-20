"""Offline only. Exercise the actual single-axis decision and packet checks."""
from unittest.mock import patch, Mock
import unittest
import math
import struct
import socket
import numpy as np
import 底座回正 as home
import arm_check as diag


class TestBase(unittest.TestCase):
    def test_reports(self):
        pkt = diag.FRAME.pack(0x980006fd, 8, bytes.fromhex('7fff7fcd7fff00f0'))
        self.assertEqual(diag.standby_report(pkt), (6,0.,24.))
        reply = diag.FRAME.pack(0x910006fd, 8, struct.pack("<H2xf", diag.POS, 0.))
        s = Mock()
        s.send.return_value = 16
        s.recv.side_effect = [pkt, pkt, reply]
        self.assertEqual(diag.read(s, 6, diag.POS), 0.)
        for c in (0x980106fd,0x988006fd,0x9800fd06,0x820006fd,0x980008fd,0x180006fd,0x8100fd06):
            self.assertIsNone(diag.standby_report(struct.pack('=I', c)+pkt[4:]))
        s.recv.side_effect = [pkt, socket.timeout()]
        with self.assertRaises(diag.CheckError):
            diag.read(s, 6, diag.POS)

    def test_refuse(self):
        for d in ([0,0,0,0,0,0], [47,0,0,0,0,28], [47,-.18,.26,-.05,-.9,np.nan]):
            with self.assertRaises(diag.CheckError):
                home.targets(np.array(d))

    def test_status(self):
        for c in (0x828001fd,0x828101fd,0x820001fd,0x828006fd,0x988001fd):
            p=diag.FRAME.pack(c,8,struct.pack('>4H',32767,32767,32767,250))
            if c==0x828001fd:
                self.assertEqual(home.decode_status(p,2), (0,25,0,0))
            else:
                with self.assertRaises(diag.CheckError):
                    home.decode_status(p,2)

    def test_one_axis(self):
        f=Mock()
        s=Mock()
        b=home.Base(f,s)
        f.return_value.add_robstride_motor.assert_called_once_with(1,253,'rs-06')
        echo = diag.FRAME.pack(0x817fff01,8,bytes(8))
        ack = diag.FRAME.pack(0x828001fd,8,struct.pack('>4H',32767,32767,32767,250))
        s.recv.side_effect=[ack,echo]
        self.assertEqual(b.command(1,0.),(0,25,0,0))
        b.motor.send_mit.assert_called_once_with(0.,0.,50.,3.,0.)
        b.close()

    def test_playback(self):
        for fault in ('ok','loss','drift','interrupt'):
            q0=home.FIXTURE
            path=home.targets(q0)
            self.assertEqual(path[-1],0)
            t=[0.]
            history=[]
            arm=Mock()
            def command(op,q=None):
                history.append(op)
                if op==1 and len(history)>120:
                    if fault=='loss': raise diag.CheckError('loss')
                    if fault=='interrupt': raise KeyboardInterrupt()
                return (q if op==1 else q0[0]),24,0,0
            arm.command.side_effect=command
            def position(sock,i,reg):
                self.assertTrue(2<=i<=6 and reg==diag.POS)
                return math.radians(q0[i-1] + (1. if fault=='drift' else 0.))
            with patch.object(home,'read',side_effect=position), \
                    patch.object(home.time,'sleep',side_effect=lambda v:t.__setitem__(0,t[0]+v)), \
                    patch.object(home.time,'monotonic',side_effect=lambda:t[0]), \
                    patch.object(socket,'socket',side_effect=AssertionError('no CAN allowed')),patch('builtins.print'):
                if fault=='ok':
                    home.execute(arm,q0,path)
                    self.assertEqual(history.count(1),len(path)+110)
                else:
                    with self.assertRaises(KeyboardInterrupt if fault=='interrupt' else diag.CheckError):
                        home.execute(arm,q0,path)
                    self.assertLess(len(history),130)
            self.assertEqual(history[:2],[4,3])
            self.assertEqual(history[-1],4)
