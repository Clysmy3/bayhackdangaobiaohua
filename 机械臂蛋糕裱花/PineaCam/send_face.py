"""Send display states only. Uses Python's standard library on the PC."""
import argparse
import csv
import math
from pathlib import Path
import socket
import time

from cream_face.cues import PORT, PHASES, cue, packet

SAMPLE = Path(__file__).resolve().parents[1] / "标准版/实测前仿真/单枚贝壳轨迹.csv"


class Sender:
    """Call update from a monitoring task, outside the arm's control loop."""

    def __init__(self, ip):
        self.target = (socket.gethostbyname(ip), PORT)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setblocking(False)
        self.last = None
        self.sent_at = -math.inf
        self.seq = 0

    def update(self, phase, motif=""):
        mode = cue(phase, motif)
        now = time.monotonic()
        if mode != self.last or now - self.sent_at >= .15:
            self.seq += 1
            self.sock.sendto(packet(mode, self.seq), self.target)
            self.last, self.sent_at = mode, now

    def close(self):
        self.sock.close()


def load_trace(path):
    """Keep only changes of expression, plus the end time."""
    events = []
    last = None
    end = 0
    with open(path, newline="", encoding="utf-8-sig") as file:
        for row in csv.DictReader(file):
            t = float(row["time_s"])
            if not math.isfinite(t) or t < end:
                raise ValueError("轨迹时间应为非负且按顺序排列")
            end = t
            phase, motif = row["phase"], row["motif"]
            mode = cue(phase, motif)
            if mode != last:
                events.append((t, phase, motif))
                last = mode
    if not events:
        raise ValueError("轨迹为空")
    return events, end


def replay(sender, events, end, speed):
    start = time.monotonic()
    i = 0
    while True:
        elapsed = (time.monotonic() - start) * speed
        while i+1 < len(events) and elapsed >= events[i+1][0]:
            i += 1
        t, phase, motif = events[i]
        if elapsed >= t:
            sender.update(phase, motif)
        if elapsed >= end:
            break
        time.sleep(.02)
    # The sample has just one "完成" row. Keep the last cue visible.
    until = time.monotonic() + 3
    while time.monotonic() < until:
        sender.update(phase, motif)
        time.sleep(.05)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="仅发送表情，不控制机械臂")
    parser.add_argument("ip", help="松果 CAM 屏幕设备 IP")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--csv", type=Path, default=SAMPLE, help="轨迹 CSV，默认单枚贝壳")
    source.add_argument("--phase", choices=list(PHASES), help="单独试一个状态，持续 3 秒")
    parser.add_argument("--speed", type=float, choices=(.25, .5, 1, 2), default=1)
    args = parser.parse_args()
    trace = ([(0, args.phase, "")], 0) if args.phase else load_trace(args.csv)
    sender = Sender(args.ip)
    try:
        replay(sender, *trace, args.speed)
    finally:
        sender.close()
