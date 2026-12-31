"""One short native page translation; no textures or background animation."""
import ctypes
import os
import time

DURATION_MS = 140
FRAME_MS = 16
OFFSET_PX = 9


def motion_enabled():
    if os.name == "nt":
        try:
            enabled = ctypes.c_int()
            if ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(enabled), 0):
                return bool(enabled.value)
        except (OSError, AttributeError):
            pass
    return True


class PageTransition:
    def __init__(self, root):
        self.root = root
        self.page = None
        self.job = None
        self.started = 0.0

    def finish(self):
        if self.job is not None:
            self.root.after_cancel(self.job)
            self.job = None
        if self.page is not None:
            self.page.place_configure(y=0)
            self.page = None

    def show(self, page, animate=True):
        self.finish()
        animate = animate and bool(self.root.winfo_viewable()) and motion_enabled()
        page.place(x=0, y=OFFSET_PX if animate else 0, relwidth=1, relheight=1)
        page.tkraise()
        if animate:
            self.page = page
            self.started = time.monotonic()
            self.job = self.root.after(FRAME_MS, self._step)

    def _step(self):
        self.job = None
        if self.page is None:
            return
        t = min(1.0, (time.monotonic() - self.started) * 1000 / DURATION_MS)
        if t >= 1 or not self.root.winfo_viewable():
            self.finish()
            return
        # Cubic ease-out; when the GUI is busy, skip obsolete frames, never
        # queue them. Geometry is unchanged apart from y position.
        self.page.place_configure(y=round(OFFSET_PX * (1-t)**3))
        self.job = self.root.after(FRAME_MS, self._step)
