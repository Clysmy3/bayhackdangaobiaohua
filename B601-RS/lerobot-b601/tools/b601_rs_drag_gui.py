#!/usr/bin/env python3
"""Nero-style desktop workbench for B601-RS gravity-compensated collection.

The visual layout follows the A3/Nero data-collection workbench: a warm light
background, compact configuration card, live status cards, joint table, camera
preview and an operator log. Drag enable and recording are independent: enabling
drag makes the motors available for hand guiding, while recording only controls
data capture. Stopping drag goes through ``safe_zero()`` and measured-zero
confirmation before the follower is allowed to disable torque.

Tk widgets are updated only from the main thread. Hardware I/O and recording
run in a worker, while the recorder owns its separate MIT feedback/control
thread. A failed return-to-zero keeps the live session and exposes a retry
button instead of allowing the operator to close the window at an uncertain
pose.
"""

from __future__ import annotations

import math
import queue
import signal
import sys
import threading
import time
import tkinter.font as tkfont
from datetime import datetime
from pathlib import Path
from tkinter import filedialog
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from record_b601_rs_drag import (  # noqa: E402
    ARM_JOINTS,
    B601RSDragSession,
    SessionOptions,
    ShutdownError,
    record,
)


class DragGUI:
    """A Nero-style operator workbench for one B601-RS recording episode."""

    POLL_MS = 100
    BG = "#f3efe7"
    CARD = "#fffdf9"
    INK = "#18344f"
    MUTED = "#6a7b8f"
    BORDER = "#d8d0c2"
    GREEN = "#2d8f68"
    RED = "#b54737"
    AMBER = "#b7791f"

    def __init__(self, root: tk.Tk) -> None:
        """Build the workbench and start main-thread event polling."""
        self.root = root
        self.root.title("B601-RS 单臂重力补偿采集工作台")
        self.root.configure(bg=self.BG)
        self.root.protocol("WM_DELETE_WINDOW", self.close)

        self.stop_event = threading.Event()
        self.worker: threading.Thread | None = None
        self.drag_worker: threading.Thread | None = None
        self.record_worker: threading.Thread | None = None
        self.record_stop_event = threading.Event()
        self.session: B601RSDragSession | None = None
        self.drag_enabled = False
        self.recording = False
        self.pending_session: B601RSDragSession | None = None
        self.events: queue.Queue[tuple[str, object]] = queue.Queue()
        self._terminal_exit_requested = False
        self._terminal_exit_failed = False
        self._terminal_exit_finished = False
        self._terminal_record_stop_requested = False
        self._terminal_drag_stop_requested = False
        self.preview_photo: tk.PhotoImage | None = None
        self.preview_mtime = 0

        self.can_var = tk.StringVar(value="can0")
        self.hz_var = tk.StringVar(value="20")
        self.duration_var = tk.StringVar(value="0")
        self.output_var = tk.StringVar(value=str(HERE.parent / "recordings"))
        self.task_var = tk.StringVar(value="手动拖动 B601-RS 完成示教任务")
        self.camera_var = tk.StringVar(value="")
        self.kd_var = tk.StringVar(value="0.2")
        self.status_var = tk.StringVar(value="未开始")
        self.file_var = tk.StringVar(value="—")
        self.count_var = tk.StringVar(value="0")
        self.elapsed_var = tk.StringVar(value="0.0 s")
        self.rate_var = tk.StringVar(value="—")
        self.segment_var = tk.StringVar(value="单臂拖动")
        self.can_quality_var = tk.StringVar(value="● 等待 CAN")
        self.feedback_quality_var = tk.StringVar(value="● 等待状态帧")
        self.mode_quality_var = tk.StringVar(value="● 尚未进入拖动")
        self.camera_quality_var = tk.StringVar(value="● 未启用相机")
        self.footer_var = tk.StringVar(
            value="先开启拖拽；空格：开始/停止录制    停止拖拽前先停止录制"
        )
        self.joint_vars = [tk.StringVar(value="—") for _ in ARM_JOINTS]
        self.joint_velocity_vars = [tk.StringVar(value="—") for _ in ARM_JOINTS]
        self.joint_torque_vars = [tk.StringVar(value="—") for _ in ARM_JOINTS]
        self.gripper_var = tk.StringVar(value="—")
        self.gripper_velocity_var = tk.StringVar(value="—")
        self.gripper_torque_var = tk.StringVar(value="—")

        screen_h = self.root.winfo_screenheight()
        screen_w = self.root.winfo_screenwidth()
        self.compact_ui = screen_h < 1100 or screen_w < 1400
        self.ui_pad = 12 if self.compact_ui else 20
        self.ui_gap = 8 if self.compact_ui else 14
        self.camera_min_h = 180 if self.compact_ui else 260
        self.title_font_size = 20 if self.compact_ui else 27

        self._build_style()
        self._build_ui()
        self._fit_window_to_screen()
        self.root.bind("<space>", self._on_space)
        self.root.bind("<Escape>", lambda _event: self.close())
        self.root.bind("<Configure>", self._on_root_configure, add="+")
        self.root.after(self.POLL_MS, self._poll)

    def _fit_window_to_screen(self) -> None:
        """Size the workbench for the current screen without 4K-only assumptions."""
        self.root.update_idletasks()
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        margin_x = 24 if self.compact_ui else 48
        margin_y = 48 if self.compact_ui else 72
        max_w = max(screen_w - margin_x, 900)
        max_h = max(screen_h - margin_y, 560)
        preferred_w = 1100 if self.compact_ui else 1200
        preferred_h = 700 if self.compact_ui else 800
        width = min(max(self.root.winfo_reqwidth() + 16, preferred_w), max_w)
        height = min(max(self.root.winfo_reqheight() + 16, preferred_h), max_h)
        x = max((screen_w - width) // 2, 0)
        y = max((screen_h - height) // 2, 0)
        self.root.geometry(f"{width}x{height}+{x}+{y}")
        self.root.minsize(min(900, width), min(560, height))

    def _on_root_configure(self, event: tk.Event) -> None:
        """Keep long file and footer text readable as the window is resized."""
        if event.widget is not self.root:
            return
        wrap = max(int(event.width * 0.28), 260)
        if hasattr(self, "file_label"):
            self.file_label.configure(wraplength=wrap)
        if hasattr(self, "footer_label"):
            self.footer_label.configure(wraplength=wrap)

    def _build_style(self) -> None:
        """Install the light card theme borrowed from the A3 workbench."""
        available = set(tkfont.families(self.root))
        self.display_font = next(
            (
                name
                for name in (
                    "Noto Sans CJK SC",
                    "WenQuanYi Zen Hei",
                    "Droid Sans Fallback",
                    "Noto Sans",
                    "DejaVu Sans",
                )
                if name in available
            ),
            "TkDefaultFont",
        )
        self.mono_font = next(
            (
                name
                for name in (
                    "Noto Sans Mono CJK SC",
                    "JetBrains Mono",
                    "Noto Sans Mono",
                    "DejaVu Sans Mono",
                )
                if name in available
            ),
            "TkFixedFont",
        )
        style = ttk.Style(self.root)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure(
            "B601.Horizontal.TProgressbar",
            troughcolor="#e4ddd1",
            background=self.GREEN,
            bordercolor="#e4ddd1",
            lightcolor=self.GREEN,
            darkcolor=self.GREEN,
            thickness=12 if self.compact_ui else 18,
        )
        style.configure(
            "B601.TEntry",
            fieldbackground="#f8f6f1",
            bordercolor=self.BORDER,
            padding=5 if self.compact_ui else 7,
            font=(self.display_font, 10),
        )

    def _build_ui(self) -> None:
        """Construct the header, configuration, live state, preview and log cards."""
        pad = self.ui_pad
        gap = self.ui_gap
        outer = tk.Frame(self.root, bg=self.BG, padx=pad, pady=pad)
        outer.pack(fill=tk.BOTH, expand=True)

        header = tk.Frame(outer, bg=self.BG)
        header.pack(fill=tk.X, pady=(0, gap))
        title_box = tk.Frame(header, bg=self.BG)
        title_box.pack(side=tk.LEFT, fill=tk.X, expand=True)
        tk.Label(
            title_box,
            text="B601-RS 单臂重力补偿采集工作台",
            bg=self.BG,
            fg=self.INK,
            font=(self.display_font, self.title_font_size, "bold"),
        ).pack(anchor=tk.W)
        tk.Label(
            title_box,
            text="单臂实测状态采集 · 全程保持电机使能 · 停止后回零确认再下使能",
            bg=self.BG,
            fg=self.MUTED,
            font=(self.display_font, 10 if self.compact_ui else 11),
        ).pack(anchor=tk.W, pady=(3, 0))
        self.state_label = tk.Label(
            header,
            textvariable=self.status_var,
            bg="#e9eef2",
            fg=self.INK,
            font=(self.display_font, 12 if self.compact_ui else 13, "bold"),
            padx=14 if self.compact_ui else 18,
            pady=6 if self.compact_ui else 9,
        )
        self.state_label.pack(side=tk.RIGHT)

        config = self._card(outer)
        config.pack(fill=tk.X, pady=(0, gap))
        inner = tk.Frame(config, bg=self.CARD, padx=12 if self.compact_ui else 16, pady=8 if self.compact_ui else 12)
        inner.pack(fill=tk.X)
        fields = [
            ("CAN 接口", self.can_var, 9, 0),
            ("采样频率 Hz", self.hz_var, 10, 1),
            ("时长（0=不限）", self.duration_var, 12, 2),
            ("摄像头编号（空=关闭）", self.camera_var, 16, 3),
            ("拖动阻尼 kd", self.kd_var, 10, 4),
        ]
        for label, variable, width, column in fields:
            box = tk.Frame(inner, bg=self.CARD)
            box.grid(row=0, column=column, sticky=tk.EW, padx=(0, 10))
            tk.Label(box, text=label, bg=self.CARD, fg=self.MUTED, font=(self.display_font, 9, "bold")).pack(anchor=tk.W, pady=(0, 4))
            ttk.Entry(box, textvariable=variable, width=width, style="B601.TEntry").pack(fill=tk.X)
            inner.columnconfigure(column, weight=1)
        task_box = tk.Frame(inner, bg=self.CARD)
        task_box.grid(row=1, column=0, columnspan=5, sticky=tk.EW, pady=(10, 0))
        tk.Label(
            task_box,
            text="任务指令（写入 metadata.task；单臂实测状态没有 leader/action_target）",
            bg=self.CARD,
            fg=self.MUTED,
            font=(self.display_font, 9, "bold"),
        ).pack(anchor=tk.W, pady=(0, 4))
        ttk.Entry(task_box, textvariable=self.task_var, style="B601.TEntry").pack(fill=tk.X)
        output_box = tk.Frame(inner, bg=self.CARD)
        output_box.grid(row=2, column=0, columnspan=5, sticky=tk.EW, pady=(10, 0))
        tk.Label(output_box, text="保存目录", bg=self.CARD, fg=self.MUTED, font=(self.display_font, 9, "bold")).pack(anchor=tk.W, pady=(0, 4))
        output_row = tk.Frame(output_box, bg=self.CARD)
        output_row.pack(fill=tk.X)
        ttk.Entry(output_row, textvariable=self.output_var, style="B601.TEntry").pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.choose_directory_button = tk.Button(
            output_row, text="选择目录", command=self._choose_dir, **self._button_style("secondary", compact=True)
        )
        self.choose_directory_button.pack(side=tk.LEFT, padx=(8, 0))

        content = tk.Frame(outer, bg=self.BG)
        content.pack(fill=tk.BOTH, expand=True)
        content.grid_columnconfigure(0, weight=3, uniform="main")
        content.grid_columnconfigure(1, weight=2, uniform="main")
        content.grid_rowconfigure(0, weight=1)
        left = tk.Frame(content, bg=self.BG)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, gap // 2))
        right = tk.Frame(content, bg=self.BG)
        right.grid(row=0, column=1, sticky="nsew", padx=(gap // 2, 0))

        status_card = self._card(left)
        status_card.pack(fill=tk.X, pady=(0, gap))
        status_inner = tk.Frame(status_card, bg=self.CARD, padx=14, pady=10)
        status_inner.pack(fill=tk.X)
        tk.Label(status_inner, text="当前采集状态", bg=self.CARD, fg=self.MUTED, font=(self.display_font, 10, "bold")).pack(anchor=tk.W)
        stats = tk.Frame(status_inner, bg=self.CARD)
        stats.pack(fill=tk.X, pady=(4, 8))
        self._stat(stats, 0, self.segment_var, "模式")
        self._stat(stats, 1, self.count_var, "已采集样本")
        self._stat(stats, 2, self.elapsed_var, "采集时长")
        self._stat(stats, 3, self.rate_var, "目标频率")
        self.progress = ttk.Progressbar(status_card, maximum=100, mode="determinate", style="B601.Horizontal.TProgressbar")
        self.progress.pack(fill=tk.X, padx=14, pady=(0, 12))

        joint_card = self._card(left)
        joint_card.pack(fill=tk.X, pady=(0, gap))
        self._card_title(joint_card, "关节实时值", "角度：度 · 速度：度/秒 · 力矩：N·m")
        grid = tk.Frame(joint_card, bg=self.CARD, padx=10, pady=5)
        grid.pack(fill=tk.X)
        tk.Label(grid, text="", bg=self.CARD).grid(row=0, column=0)
        names = [f"J{i}" for i in range(1, 7)] + ["夹爪"]
        for index, name in enumerate(names, start=1):
            tk.Label(grid, text=name, bg=self.CARD, fg=self.MUTED, font=(self.display_font, 9, "bold")).grid(row=0, column=index, sticky=tk.EW, padx=4, pady=(0, 4))
            grid.columnconfigure(index, weight=1)
        self._joint_row(grid, 1, "角度", [*self.joint_vars, self.gripper_var])
        self._joint_row(grid, 2, "速度", [*self.joint_velocity_vars, self.gripper_velocity_var])
        self._joint_row(grid, 3, "力矩", [*self.joint_torque_vars, self.gripper_torque_var])

        camera_card = self._card(left)
        camera_card.pack(fill=tk.BOTH, expand=True)
        self._card_title(camera_card, "RGB 相机预览", "启用摄像头编号后显示；视频与 JSONL 同名保存")
        holder = tk.Frame(camera_card, bg="#1f2933", height=self.camera_min_h)
        holder.pack(fill=tk.BOTH, expand=True, padx=12, pady=(0, 12))
        holder.pack_propagate(not self.compact_ui)
        self.preview = tk.Label(holder, text="开始采集后显示相机画面", bg="#1f2933", fg="#dbe5ec", font=(self.display_font, 11), bd=0)
        self.preview.pack(fill=tk.BOTH, expand=True)

        quality_card = self._card(right)
        quality_card.pack(fill=tk.X, pady=(0, gap))
        self._card_title(quality_card, "采集质量", "控制安全状态与反馈新鲜度")
        quality_inner = tk.Frame(quality_card, bg=self.CARD, padx=14, pady=7)
        quality_inner.pack(fill=tk.X)
        self.can_quality_label = self._quality_row(quality_inner, "CAN 总线", self.can_quality_var, 0)
        self.feedback_quality_label = self._quality_row(quality_inner, "7 路状态帧", self.feedback_quality_var, 1)
        self.mode_quality_label = self._quality_row(quality_inner, "拖动模式", self.mode_quality_var, 2)
        self.camera_quality_label = self._quality_row(quality_inner, "RGB 相机", self.camera_quality_var, 3)

        mode_card = self._card(right)
        mode_card.pack(fill=tk.X, pady=(0, gap))
        self._card_title(mode_card, "控制模式", "B601-RS / RobStride MIT")
        mode_text = (
            "拖拽开启后：7 个电机保持使能\n"
            "手臂：kp=0 + kd + URDF 重力前馈\n"
            "夹爪：kp=0 + 小 kd，记录自身状态\n\n"
            "停止拖拽：safe_zero() 回零 →\n"
            "确认新的零位反馈 → 才允许下使能。\n"
            "开始/停止录制不改变拖拽使能状态。"
        )
        tk.Label(mode_card, text=mode_text, bg=self.CARD, fg=self.INK, justify=tk.LEFT, anchor=tk.W, font=(self.display_font, 9 if self.compact_ui else 10)).pack(fill=tk.X, padx=14, pady=(0, 12))

        action_card = self._card(right)
        action_card.pack(fill=tk.X, pady=(0, gap))
        self._card_title(action_card, "拖拽与采集控制", "首次实机测试请保持机械臂有可靠支撑")
        actions = tk.Frame(action_card, bg=self.CARD, padx=14, pady=4)
        actions.pack(fill=tk.X)
        self.enable_drag_button = tk.Button(
            actions,
            text="▶  开启拖拽（使能）",
            command=self.enable_drag,
            **self._button_style("primary"),
        )
        self.enable_drag_button.pack(side=tk.LEFT, padx=(0, 8))
        self.disable_drag_button = tk.Button(
            actions,
            text="■  停止拖拽并回零",
            command=self._stop_drag,
            state="disabled",
            **self._button_style("danger"),
        )
        self.disable_drag_button.pack(side=tk.LEFT, padx=(0, 8))
        self.start_button = tk.Button(actions, text="●  开始录制", command=self.start, state="disabled", **self._button_style("secondary"))
        self.stop_button = tk.Button(actions, text="■  停止录制", command=self.stop, state="disabled", **self._button_style("danger"))
        self.file_label = tk.Label(action_card, textvariable=self.file_var, bg=self.CARD, fg=self.INK, font=(self.mono_font, 8), anchor=tk.W, justify=tk.LEFT, wraplength=420, padx=14)
        self.file_label.pack(fill=tk.X, pady=(8, 4))
        self.footer_label = tk.Label(action_card, textvariable=self.footer_var, bg=self.CARD, fg=self.MUTED, font=(self.display_font, 9), anchor=tk.W, justify=tk.LEFT, wraplength=420, padx=14)
        self.footer_label.pack(fill=tk.X, pady=(0, 12))

        log_card = self._card(right)
        log_card.pack(fill=tk.X)
        self._card_title(log_card, "运行信息", "硬件错误和退出保护会显示在这里")
        self.log_text = tk.Text(log_card, height=4 if self.compact_ui else 5, wrap=tk.WORD, state=tk.DISABLED, bg="#f7f8fa", fg="#41566c", relief=tk.FLAT, font=(self.mono_font, 8), padx=10, pady=6)
        self.log_text.pack(fill=tk.X, padx=12, pady=(0, 12))
        self.append_log("准备就绪。先开启拖拽使能；录制是独立操作。")

    def _card(self, parent: tk.Widget) -> tk.Frame:
        """Create a warm light card with a subtle border."""
        return tk.Frame(parent, bg=self.CARD, highlightbackground=self.BORDER, highlightthickness=1)

    def _card_title(self, parent: tk.Widget, title: str, subtitle: str) -> None:
        """Add the compact title row used by the A3 workbench cards."""
        row = tk.Frame(parent, bg=self.CARD, padx=14, pady=8 if self.compact_ui else 10)
        row.pack(fill=tk.X)
        tk.Label(row, text=title, bg=self.CARD, fg=self.INK, font=(self.display_font, 11 if self.compact_ui else 13, "bold")).pack(side=tk.LEFT)
        if not self.compact_ui:
            tk.Label(row, text=subtitle, bg=self.CARD, fg=self.MUTED, font=(self.display_font, 9)).pack(side=tk.RIGHT)

    def _button_style(self, kind: str, compact: bool = False) -> dict[str, Any]:
        """Return A3-style flat button colors for primary/secondary/danger actions."""
        palette = {
            "primary": (self.GREEN, "#ffffff", "#24795a"),
            "secondary": ("#eef4f8", self.INK, "#dce9f0"),
            "danger": ("#fff0ea", "#8a2f21", "#f7dfd4"),
        }
        bg, fg, active = palette[kind]
        return {
            "bg": bg,
            "fg": fg,
            "activebackground": active,
            "activeforeground": fg,
            "disabledforeground": "#9aa6b2",
            "relief": tk.FLAT,
            "borderwidth": 0,
            "padx": 10 if compact else 14,
            "pady": 6 if compact else 9,
            "font": (self.display_font, 9 if compact else 11, "bold"),
            "cursor": "hand2",
        }

    def _stat(self, parent: tk.Widget, column: int, value: tk.StringVar, label: str) -> None:
        """Create a large value and small caption in the status card."""
        box = tk.Frame(parent, bg=self.CARD)
        box.grid(row=0, column=column, sticky=tk.EW, padx=(0, 12))
        parent.columnconfigure(column, weight=1)
        tk.Label(box, textvariable=value, bg=self.CARD, fg=self.INK, font=(self.display_font, 13 if self.compact_ui else 15, "bold"), anchor=tk.W).pack(fill=tk.X)
        tk.Label(box, text=label, bg=self.CARD, fg=self.MUTED, font=(self.display_font, 8), anchor=tk.W).pack(fill=tk.X)

    def _joint_row(self, parent: tk.Widget, row: int, name: str, variables: list[tk.StringVar], *, error: bool = False) -> None:
        """Create one aligned row of measured joint values."""
        color = self.RED if error else self.INK
        tk.Label(parent, text=name, bg=self.CARD, fg=self.MUTED, font=(self.display_font, 9, "bold")).grid(row=row, column=0, sticky=tk.W, padx=4, pady=3)
        for index, variable in enumerate(variables, start=1):
            tk.Label(parent, textvariable=variable, bg=self.CARD, fg=color, font=(self.mono_font, 8 if self.compact_ui else 9), anchor=tk.E).grid(row=row, column=index, sticky=tk.EW, padx=4, pady=3)

    def _quality_row(self, parent: tk.Widget, name: str, variable: tk.StringVar, row: int) -> tk.Label:
        """Create a status row and return its value label for future color updates."""
        tk.Label(parent, text=name, bg=self.CARD, fg=self.MUTED, font=(self.display_font, 9, "bold")).grid(row=row, column=0, sticky=tk.W, pady=3)
        label = tk.Label(parent, textvariable=variable, bg=self.CARD, fg=self.MUTED, font=(self.display_font, 9, "bold"), anchor=tk.E)
        label.grid(row=row, column=1, sticky=tk.EW, pady=3)
        parent.columnconfigure(1, weight=1)
        return label

    def append_log(self, text: str) -> None:
        """Append a timestamped operator message while bounding log size."""
        if not hasattr(self, "log_text"):
            return
        stamp = datetime.now().strftime("%H:%M:%S")
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.insert(tk.END, f"[{stamp}] {text.rstrip()}\n")
        line_count = int(self.log_text.index("end-1c").split(".")[0])
        if line_count > 300:
            self.log_text.delete("1.0", "50.0")
        self.log_text.see(tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def _set_status(self, text: str, tone: str = "idle") -> None:
        """Update the status pill without making tests depend on Tk widgets."""
        self.status_var.set(text)
        label = getattr(self, "state_label", None)
        if label is not None:
            colors = {
                "idle": ("#e9eef2", self.INK),
                "active": ("#e3f3eb", self.GREEN),
                "warning": ("#fff3d9", self.AMBER),
                "error": ("#fbe5df", self.RED),
            }
            bg, fg = colors.get(tone, colors["idle"])
            label.configure(bg=bg, fg=fg)

    def _set_optional_var(self, name: str, value: str) -> None:
        """Set a newer status field when present in headless compatibility fixtures."""
        variable = getattr(self, name, None)
        if variable is not None:
            variable.set(value)

    def _on_space(self, _event: tk.Event) -> str:
        """Toggle recording only while the drag controller is enabled."""
        if not self.drag_enabled:
            return "break"
        if self.recording:
            self.stop()
        else:
            self.start()
        return "break"

    def _choose_dir(self) -> None:
        """Choose the output directory for JSONL, video and preview files."""
        chosen = filedialog.askdirectory(title="选择录制保存目录", initialdir=self.output_var.get())
        if chosen:
            self.output_var.set(chosen)

    def _options(self) -> SessionOptions:
        """Read the current GUI fields into a session/recording configuration."""
        output_dir = Path(self.output_var.get()).expanduser()
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        camera_index = self.camera_var.get().strip()
        output = output_dir / f"b601_rs_{stamp}.jsonl"
        preview = output_dir / f"b601_rs_{stamp}.preview.png" if camera_index else None
        return SessionOptions(
            can=self.can_var.get().strip() or "can0",
            hz=float(self.hz_var.get()),
            duration=float(self.duration_var.get()),
            output=output,
            task=self.task_var.get(),
            kd=float(self.kd_var.get()),
            camera_index=None if not camera_index else int(camera_index),
            camera_preview_path=preview,
        )

    def enable_drag(self) -> None:
        """Enable gravity-compensated drag; stopping uses a separate button."""
        if self.drag_enabled or self.pending_session is not None:
            return
        if self.drag_worker is not None and self.drag_worker.is_alive():
            return
        try:
            options = self._options()
            session = B601RSDragSession(options)
        except (ValueError, RuntimeError) as exc:
            messagebox.showerror("参数或连接错误", str(exc))
            return
        self.session = session
        self.enable_drag_button.configure(state="disabled", text="正在使能…")
        self.disable_drag_button.configure(state="disabled", text="■  停止拖拽并回零")
        self._set_status("正在连接并使能拖拽…", "warning")
        self.can_quality_var.set("● 正在连接")
        self.feedback_quality_var.set("● 等待 7 路状态帧")
        self.mode_quality_var.set("● 切换 MIT 拖拽模式")
        self.append_log("正在使能 7 个电机并启动重力补偿拖拽。")

        def enable_worker() -> None:
            try:
                session.connect()
                self.events.put(("drag_enabled", session))
            except BaseException as exc:
                self.events.put(("drag_enable_error", exc))

        self.drag_worker = threading.Thread(target=enable_worker, name="b601-rs-drag-enable", daemon=True)
        self.drag_worker.start()

    def _stop_drag(self) -> None:
        """Return to measured zero and disable before clearing the live session."""
        session = self.session or self.pending_session
        if session is None or (self.drag_worker is not None and self.drag_worker.is_alive()):
            return
        if self.recording or (self.record_worker is not None and self.record_worker.is_alive()):
            messagebox.showwarning("仍在录制", "请先停止录制，再停止拖拽。")
            return
        self.enable_drag_button.configure(state="disabled", text="▶  开启拖拽（使能）")
        self.disable_drag_button.configure(state="disabled", text="正在回零并下使能…")
        self.start_button.configure(state="disabled")
        self.stop_button.configure(state="disabled")
        self._set_status("正在回零确认并下使能…", "warning")
        self.append_log("拖拽停止：等待 safe_zero() 和新的零位反馈确认。")

        def disable_worker() -> None:
            try:
                session.close()
                self.events.put(("drag_disabled", session))
            except BaseException as exc:
                self.events.put(("drag_disable_error", exc))

        self.drag_worker = threading.Thread(target=disable_worker, name="b601-rs-drag-disable", daemon=True)
        self.drag_worker.start()

    def start(self) -> None:
        """Start JSONL/video recording without changing motor enable state."""
        if self.pending_session is not None:
            messagebox.showwarning("回零尚未确认", "请先重试回零并下使能，不能开始录制。")
            return
        if not self.drag_enabled or self.session is None:
            messagebox.showwarning("尚未开启拖拽", "请先点击“开启拖拽”并确认 7 路反馈正常。")
            return
        if self.record_worker is not None and self.record_worker.is_alive():
            return
        try:
            options = self._options()
        except ValueError as exc:
            messagebox.showerror("参数错误", str(exc))
            return
        self.record_stop_event.clear()
        self.count_var.set("0")
        self.elapsed_var.set("0.0 s")
        self.rate_var.set(f"{options.hz:g} Hz")
        self.file_var.set(str(options.output))
        self.camera_quality_var.set("● 未启用相机" if options.camera_index is None else "● 正在打开相机")
        self.start_button.configure(state="disabled")
        self.stop_button.configure(state="normal", text="■  停止并保存")
        self.recording = True
        self.append_log("开始录制；拖拽控制保持独立运行。")

        def worker() -> None:
            """Run hardware I/O off the Tk event loop and report events."""
            try:
                def on_sample(sample: dict[str, object]) -> None:
                    self.events.put(("sample", sample))

                output = record(options, stop_event=self.record_stop_event, on_sample=on_sample, session=self.session)
                self.events.put(("record_done", output))
            except Exception as exc:
                self.events.put(("record_error", exc))

        self.record_worker = threading.Thread(target=worker, name="b601-rs-gui-recorder", daemon=True)
        self.record_worker.start()
        self.worker = self.record_worker

    def stop(self) -> None:
        """Stop writing the episode while leaving drag enable active."""
        if self.record_worker is not None and self.record_worker.is_alive():
            self._set_status("正在停止录制并保存…", "warning")
            self.record_stop_event.set()
            self.stop_button.configure(state="disabled")
            self.append_log("已请求停止录制；拖拽仍保持使能。")

    def _poll(self) -> None:
        """Apply worker events to widgets and refresh the camera preview."""
        try:
            while True:
                kind, payload = self.events.get_nowait()
                if kind == "sample":
                    sample = payload
                    assert isinstance(sample, dict)
                    state = sample.get("training", {}).get("state", {})
                    positions = state.get("arm_joint_position_rad", [])
                    follower = sample.get("follower", {})
                    velocities = follower.get("velocity_rad_s", [])
                    torques = follower.get("effort_nm", [])
                    if isinstance(positions, list):
                        for var, value in zip(self.joint_vars, positions):
                            var.set(f"{float(value) * 180.0 / math.pi:+.2f}")
                    if isinstance(velocities, list):
                        for var, value in zip(self.joint_velocity_vars, velocities):
                            var.set(f"{float(value) * 180.0 / math.pi:+.2f}")
                    if isinstance(torques, list):
                        for var, value in zip(self.joint_torque_vars, torques):
                            var.set(f"{float(value):+.2f}")
                    gripper = sample.get("gripper", {})
                    self.gripper_var.set(f"{float(gripper.get('state_angle_deg', 0.0)):+.2f}")
                    self.gripper_velocity_var.set(f"{float(gripper.get('state_velocity_deg_s', 0.0)):+.2f}")
                    self.gripper_torque_var.set(f"{float(gripper.get('state_torque_nm', 0.0)):+.2f}")
                    self.count_var.set(str(int(self.count_var.get() or "0") + 1))
                    elapsed = float(sample.get("elapsed_s", 0.0))
                    self.elapsed_var.set(f"{elapsed:.1f} s")
                    self._set_status("正在录制拖动数据", "active")
                    self.can_quality_var.set("● 正常")
                    self.feedback_quality_var.set("● 7 路新鲜反馈")
                    self.mode_quality_var.set("● MIT 拖动中")
                    if sample.get("camera_rgb") is not None:
                        self.camera_quality_var.set("● RGB 记录中")
                elif kind == "drag_enabled":
                    self.drag_enabled = True
                    self.pending_session = None
                    self.enable_drag_button.configure(state="disabled", text="已开启拖拽（使能）")
                    self.disable_drag_button.configure(state="normal", text="■  停止拖拽并回零")
                    self.start_button.pack(side=tk.LEFT, padx=(0, 8))
                    self.stop_button.pack(side=tk.LEFT)
                    self.start_button.configure(state="normal")
                    self.stop_button.configure(state="disabled")
                    self._set_status("拖拽已使能，可手动拖动", "active")
                    self.can_quality_var.set("● 正常")
                    self.feedback_quality_var.set("● 7 路新鲜反馈")
                    self.mode_quality_var.set("● MIT 拖动中")
                    self.append_log("拖拽已开启；现在可以手动拖动，录制可单独开始/停止。")
                elif kind == "drag_disabled":
                    self.drag_enabled = False
                    self.session = None
                    self.pending_session = None
                    self.enable_drag_button.configure(state="normal", text="▶  开启拖拽（使能）")
                    self.disable_drag_button.configure(state="disabled", text="■  停止拖拽并回零")
                    self.start_button.pack_forget()
                    self.stop_button.pack_forget()
                    self.start_button.configure(state="disabled")
                    self.stop_button.configure(state="disabled", text="■  停止录制")
                    self._set_status("已回零并下使能", "idle")
                    self.mode_quality_var.set("● 已回零并下使能")
                    self.feedback_quality_var.set("● 退出前反馈已确认")
                    self.append_log("回零确认完成，电机已下使能。")
                    if self._terminal_exit_requested:
                        print("回零确认完成，电机已下使能。", flush=True)
                elif kind == "record_done":
                    self.recording = False
                    self.file_var.set(str(payload))
                    self.start_button.configure(state="normal" if self.drag_enabled else "disabled")
                    self.stop_button.configure(state="disabled", text="■  停止录制")
                    self._set_status("录制已保存，拖拽仍保持使能", "active")
                    self.append_log(f"录制保存完成：{payload}（拖拽仍保持使能）")
                    if self._terminal_exit_requested:
                        print(f"录制已停止并保存：{payload}", flush=True)
                elif kind in {"drag_enable_error", "drag_disable_error"}:
                    is_shutdown_error = isinstance(payload, ShutdownError)
                    if is_shutdown_error:
                        self.pending_session = payload.session
                        self.session = payload.session
                        self.drag_enabled = True
                    if kind == "drag_enable_error" and not is_shutdown_error:
                        self.session = None
                        self.drag_enabled = False
                        self.enable_drag_button.configure(state="normal", text="▶  开启拖拽（使能）")
                        self.disable_drag_button.configure(state="disabled", text="■  停止拖拽并回零")
                    else:
                        self.enable_drag_button.configure(state="disabled", text="已开启拖拽（使能）")
                        self.disable_drag_button.configure(state="normal", text="重试回零并下使能")
                    self.start_button.configure(state="disabled")
                    self.stop_button.configure(state="disabled")
                    if kind == "drag_enable_error" and not is_shutdown_error:
                        status_text = "拖拽使能失败"
                        mode_text = "● 未进入拖拽模式"
                        dialog_title = "拖拽使能失败"
                    else:
                        status_text = "停止拖拽时回零确认失败"
                        mode_text = "● 保持使能状态，等待重试回零"
                        dialog_title = "停止拖拽失败"
                    self._set_status(status_text, "error")
                    self.mode_quality_var.set(mode_text)
                    self.append_log(str(payload))
                    if kind == "drag_disable_error" and self._terminal_exit_requested:
                        self._terminal_exit_requested = False
                        self._terminal_exit_failed = True
                        self._terminal_drag_stop_requested = False
                        print(
                            "安全退出未完成：回零未确认，机械臂状态仍被保留。"
                            "请支撑机械臂，在 GUI 中重试回零并下使能。",
                            flush=True,
                        )
                    messagebox.showerror(dialog_title, str(payload))
                elif kind == "record_error":
                    self.recording = False
                    self.start_button.configure(state="normal" if self.drag_enabled else "disabled")
                    self.stop_button.configure(state="disabled", text="■  停止录制")
                    self._set_status("录制失败；拖拽状态保持", "error")
                    self.append_log(f"录制失败：{payload}")
                    if self._terminal_exit_requested:
                        print(f"录制停止时发生错误：{payload}", flush=True)
                    messagebox.showerror("录制失败", str(payload))
        except queue.Empty:
            pass
        self._advance_terminal_exit()
        if self._terminal_exit_finished:
            return
        self._update_preview()
        self.root.after(self.POLL_MS, self._poll)

    def handle_terminal_sigint(self, _signum: int | None = None, _frame: object = None) -> None:
        """Request an orderly shutdown; Tk and motor calls stay in the main loop."""
        if self._terminal_exit_finished or self._terminal_exit_requested:
            return
        self._terminal_exit_requested = True
        self._terminal_exit_failed = False
        self._terminal_record_stop_requested = False
        self._terminal_drag_stop_requested = False
        print("退出：收到 Ctrl+C，正在安全停止。", flush=True)

    def _advance_terminal_exit(self) -> None:
        """Stop recording, home and disable, then close only after confirmation."""
        if not self._terminal_exit_requested or self._terminal_exit_finished:
            return

        record_worker = self.record_worker
        if self.recording or (record_worker is not None and record_worker.is_alive()):
            if not self._terminal_record_stop_requested:
                self._terminal_record_stop_requested = True
                self.record_stop_event.set()
                self._set_status("正在停止录制并安全退出…", "warning")
                self.append_log("收到终端退出请求，先停止并保存录制。")
                print("正在停止录制并保存……", flush=True)
            return

        drag_worker = self.drag_worker
        if drag_worker is not None and drag_worker.is_alive():
            return

        session = self.session or self.pending_session
        if session is not None:
            if not self._terminal_drag_stop_requested:
                self._terminal_drag_stop_requested = True
                print("正在回零、确认零位并下使能……", flush=True)
                self._stop_drag()
            return

        self._terminal_exit_finished = True
        print("退出完成。", flush=True)
        self.root.destroy()

    def _update_preview(self) -> None:
        """Refresh the preview image written by the recorder camera worker."""
        record_worker = getattr(self, "record_worker", None)
        if record_worker is None or not record_worker.is_alive():
            return
        path_text = self.output_var.get().strip()
        if not path_text:
            return
        candidates = sorted(Path(path_text).glob("*.preview.png"), key=lambda path: path.stat().st_mtime_ns, reverse=True)
        if not candidates:
            return
        path = candidates[0]
        try:
            mtime = path.stat().st_mtime_ns
            if mtime != self.preview_mtime:
                self.preview_photo = tk.PhotoImage(file=str(path))
                self.preview.configure(image=self.preview_photo, text="")
                self.preview_mtime = mtime
        except (OSError, tk.TclError):
            pass

    def _set_idle(self) -> None:
        """Restore recording controls according to drag enable state."""
        self.start_button.configure(state="normal" if self.drag_enabled else "disabled")
        self.stop_button.configure(state="disabled", text="■  停止录制")

    def close(self) -> None:
        """Refuse window close while controlling or retaining an uncertain session."""
        if getattr(self, "session", None) is not None or self.pending_session is not None or any(
            worker is not None and worker.is_alive()
            for worker in (getattr(self, "drag_worker", None), getattr(self, "record_worker", None))
        ):
            messagebox.showwarning("仍在控制机械臂", "请先停止录制，再停止拖拽并等待回零确认后关闭窗口。")
            return
        self.root.destroy()


def main() -> int:
    """Launch the B601-RS data-collection workbench."""
    root = tk.Tk()
    app = DragGUI(root)
    signal.signal(signal.SIGINT, app.handle_terminal_sigint)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
