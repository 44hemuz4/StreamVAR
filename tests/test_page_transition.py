import unittest
from unittest.mock import patch
from tools.page_transition import PageTransition


class Root:
    def __init__(self):
        self.callbacks = {}
        self.counter = 0
        self.visible = True
    def winfo_viewable(self):
        return self.visible
    def after(self, delay, callback):
        self.counter += 1
        self.callbacks[self.counter] = callback
        return self.counter
    def after_cancel(self, job):
        self.callbacks.pop(job, None)
    def step(self):
        _, callback = self.callbacks.popitem()
        callback()


class Page:
    def __init__(self):
        self.y = None
    def place(self, **kw):
        self.y = kw["y"]
    def place_configure(self, **kw):
        self.y = kw["y"]
    def tkraise(self):
        pass


class TransitionTests(unittest.TestCase):
    @patch("tools.page_transition.motion_enabled", return_value=True)
    def test_rapid_navigation_and_idle(self, _):
        root=Root();transition=PageTransition(root)
        a,b=Page(),Page()
        transition.show(a)
        self.assertGreater(a.y,0)
        self.assertEqual(len(root.callbacks),1)
        transition.show(b)
        self.assertEqual(a.y,0)
        self.assertEqual(len(root.callbacks),1)
        transition.started-=1
        root.step()
        self.assertEqual(b.y,0)
        self.assertEqual(root.callbacks,{})
        self.assertIsNone(transition.page)
        transition.finish()

    @patch("tools.page_transition.motion_enabled", return_value=False)
    def test_reduced_motion_is_immediate(self, _):
        root=Root();transition=PageTransition(root)
        a=Page();transition.show(a)
        self.assertEqual(a.y,0)
        self.assertEqual(root.callbacks,{})
