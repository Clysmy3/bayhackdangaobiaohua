"""Headless GUI state tests for failed and retried motor shutdown."""

import queue
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

TOOLS = Path(__file__).parents[1] / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import b601_rs_drag_gui as gui_module
import record_b601_rs_drag as recorder


class FakeVar:
    """Small Tk variable substitute for exercising GUI state transitions."""

    def __init__(self, value=""):
        """Store one value with the same get/set surface used by the GUI."""
        self.value = value

    def get(self):
        """Return the current fake Tk variable value."""
        return self.value

    def set(self, value):
        """Update the fake Tk variable value."""
        self.value = value


class FakeButton:
    """Capture ttk button state changes without creating a display."""

    def __init__(self):
        """Start with no configured state."""
        self.options = {}

    def configure(self, **kwargs):
        """Record widget options supplied by the GUI controller."""
        self.options.update(kwargs)

    def pack(self, **kwargs):
        """Stand in for showing a button in its fixed action-row slot."""
        self.options["packed"] = kwargs

    def pack_forget(self):
        """Stand in for hiding a Tk button from the action row."""
        self.options["hidden"] = True


def make_gui():
    """Build the nonvisual subset of DragGUI used by the state tests."""
    gui = object.__new__(gui_module.DragGUI)
    gui.root = Mock()
    gui.root.after = Mock()
    gui.events = queue.Queue()
    gui._terminal_exit_requested = False
    gui._terminal_exit_failed = False
    gui._terminal_exit_finished = False
    gui._terminal_record_stop_requested = False
    gui._terminal_drag_stop_requested = False
    gui.worker = None
    gui.drag_worker = None
    gui.record_worker = None
    gui.session = None
    gui.drag_enabled = False
    gui.recording = False
    gui.record_stop_event = gui_module.threading.Event()
    gui.pending_session = None
    gui.status_var = FakeVar()
    gui.mode_quality_var = FakeVar()
    gui.feedback_quality_var = FakeVar()
    gui.can_quality_var = FakeVar()
    gui.file_var = FakeVar("episode.jsonl")
    gui.output_var = FakeVar("")
    gui.count_var = FakeVar("0")
    gui.enable_drag_button = FakeButton()
    gui.disable_drag_button = FakeButton()
    gui.start_button = FakeButton()
    gui.stop_button = FakeButton()
    gui.preview = Mock()
    gui.preview_photo = None
    gui.preview_mtime = 0
    gui.joint_vars = []
    gui.gripper_var = FakeVar()
    return gui


class DragGuiStateTests(unittest.TestCase):
    """Keep an unverified motor session visible and retryable."""

    def test_enable_and_disable_use_separate_buttons(self):
        """Enabling never changes the command or slot of the enable button."""
        gui = make_gui()
        gui.events.put(("drag_enabled", Mock()))

        gui._poll()

        self.assertEqual(gui.enable_drag_button.options["state"], "disabled")
        self.assertEqual(gui.enable_drag_button.options["text"], "已开启拖拽（使能）")
        self.assertEqual(gui.disable_drag_button.options["state"], "normal")
        self.assertEqual(gui.disable_drag_button.options["text"], "■  停止拖拽并回零")

    def test_shutdown_error_keeps_session_and_blocks_start(self):
        """A failed return-to-zero cannot restore an apparently idle GUI."""
        gui = make_gui()
        session = Mock()
        error = recorder.ShutdownError(session, RuntimeError("zero not confirmed"))
        gui.events.put(("drag_disable_error", error))

        with patch.object(gui_module.messagebox, "showerror"):
            gui._poll()

        self.assertIs(gui.pending_session, session)
        self.assertEqual(gui.status_var.get(), "停止拖拽时回零确认失败")
        self.assertEqual(gui.start_button.options["state"], "disabled")
        self.assertEqual(gui.disable_drag_button.options["text"], "重试回零并下使能")

        with patch.object(gui_module.messagebox, "showwarning") as warning, patch.object(gui, "_options") as options:
            gui.start()
        warning.assert_called_once()
        options.assert_not_called()

    def test_retry_reuses_session_and_clears_pending_state(self):
        """An explicit retry closes the same session before returning idle."""
        gui = make_gui()
        session = Mock()
        gui.pending_session = session
        gui.session = session
        gui.drag_enabled = True
        gui._stop_drag()
        self.assertIsNotNone(gui.drag_worker)
        gui.drag_worker.join(timeout=1.0)
        self.assertFalse(gui.drag_worker.is_alive())

        gui._poll()

        session.close.assert_called_once_with()
        self.assertIsNone(gui.pending_session)
        self.assertEqual(gui.status_var.get(), "已回零并下使能")
        self.assertEqual(gui.start_button.options["state"], "disabled")
        self.assertEqual(gui.enable_drag_button.options["text"], "▶  开启拖拽（使能）")

    def test_close_refuses_pending_session(self):
        """The window cannot disappear while the hardware session is retained."""
        gui = make_gui()
        gui.pending_session = Mock()

        with patch.object(gui_module.messagebox, "showwarning") as warning:
            gui.close()

        warning.assert_called_once()
        gui.root.destroy.assert_not_called()

    def test_ctrl_c_without_active_session_exits(self):
        """Ctrl+C prints completion and closes an idle GUI."""
        gui = make_gui()

        with patch("builtins.print") as output:
            gui.handle_terminal_sigint()
            gui._advance_terminal_exit()

        self.assertTrue(gui._terminal_exit_finished)
        gui.root.destroy.assert_called_once_with()
        self.assertIn("退出完成。", output.call_args.args[0])

    def test_ctrl_c_stops_recording_before_drag_shutdown(self):
        """Ctrl+C first signals the recorder and waits for it to finish."""
        gui = make_gui()
        gui.recording = True
        gui.record_worker = Mock()
        gui.record_worker.is_alive.return_value = True

        with patch("builtins.print"):
            gui.handle_terminal_sigint()
            gui._advance_terminal_exit()

        self.assertTrue(gui.record_stop_event.is_set())
        self.assertFalse(gui._terminal_drag_stop_requested)
        gui.root.destroy.assert_not_called()

    def test_ctrl_c_starts_safe_drag_shutdown(self):
        """An enabled drag session is routed through the existing safe stop."""
        gui = make_gui()
        gui.session = Mock()

        with patch("builtins.print"), patch.object(gui, "_stop_drag") as stop_drag:
            gui.handle_terminal_sigint()
            gui._advance_terminal_exit()

        stop_drag.assert_called_once_with()
        self.assertTrue(gui._terminal_drag_stop_requested)
        gui.root.destroy.assert_not_called()

    def test_ctrl_c_keeps_window_open_when_zero_confirmation_fails(self):
        """A failed safe-zero never destroys the GUI or drops its session."""
        gui = make_gui()
        session = Mock()
        gui.session = session
        gui._terminal_exit_requested = True
        error = recorder.ShutdownError(session, RuntimeError("zero not confirmed"))
        gui.events.put(("drag_disable_error", error))

        with patch.object(gui_module.messagebox, "showerror"), patch("builtins.print"):
            gui._poll()

        self.assertFalse(gui._terminal_exit_requested)
        self.assertTrue(gui._terminal_exit_failed)
        self.assertIs(gui.pending_session, session)
        gui.root.destroy.assert_not_called()

    def test_ctrl_c_finishes_only_after_drag_disabled_event(self):
        """The terminal reports completion only after confirmed motor shutdown."""
        gui = make_gui()
        session = Mock()
        gui.session = session
        gui._terminal_exit_requested = True
        gui.events.put(("drag_disabled", session))

        with patch("builtins.print") as output:
            gui._poll()

        self.assertTrue(gui._terminal_exit_finished)
        gui.root.destroy.assert_called_once_with()
        printed = "\n".join(str(call.args[0]) for call in output.call_args_list)
        self.assertIn("回零确认完成，电机已下使能。", printed)
        self.assertIn("退出完成。", printed)


if __name__ == "__main__":
    unittest.main()
