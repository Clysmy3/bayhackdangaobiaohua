"""One-way display cues shared by the sender and the MaixPy app."""

PORT = 39517
TIMEOUT = 1.2
PHASES = {
    "接近": "look", "落嘴": "look", "起挤": "focus", "成形": "focus",
    "收压": "puff", "离开": "smile", "空移": "look", "退出": "smile",
    "完成": "done", "待机": "idle", "暂停": "pause", "异常": "fault",
    "喜欢": "love", "惊喜": "wow",
}
MODES = set(PHASES.values()) | {"swirl"}
DEMO = ((2, "idle"), (2, "look"), (2, "focus"), (1.5, "puff"),
        (1.5, "smile"), (3, "swirl"), (1, "puff"), (3, "done"))


def cue(phase, motif=""):
    if phase == "成形" and motif == "旋花":
        return "swirl"
    return PHASES[phase]


def demo_at(seconds):
    seconds %= sum(length for length, _ in DEMO)
    for length, mode in DEMO:
        if seconds < length:
            return mode
        seconds -= length


def packet(mode, seq):
    if mode not in MODES or seq < 0:
        raise ValueError("Invalid display cue")
    return f"CREAM1 {seq} {mode}".encode("ascii")


class Screen:
    def __init__(self):
        self.mode = "idle"
        self.demo = None
        self.sender = None
        self.seq = -1
        self.last = -float("inf")

    def receive(self, data, sender, now):
        try:
            tag, number, mode = data.decode("ascii").split()
        except (ValueError, UnicodeError):
            return
        if tag != "CREAM1" or not number.isdecimal() or mode not in MODES:
            return
        if now - self.last < TIMEOUT:
            if self.sender != sender or int(number) <= self.seq:
                return
        self.sender, self.seq, self.last = sender, int(number), now
        self.mode, self.demo = mode, None

    def tap(self, now):
        if now - self.last >= TIMEOUT:
            self.demo = now if self.demo is None else None
            self.mode = "idle"

    def current(self, now):
        if self.demo is not None:
            return demo_at(now - self.demo)
        if now - self.last >= TIMEOUT:
            if self.mode == "done":
                return "idle"
            if self.mode not in ("idle", "fault"):
                return "lost"
        return self.mode
