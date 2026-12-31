import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import patch
from app import App

class LayoutTest(unittest.TestCase):
    def test_all_pages_and_close_protocol(self):
        try: root=tk.Tk()
        except tk.TclError as e: self.skipTest(str(e))
        with patch("app.WindowsTray"):
            app=App(root)
            try:
                root.geometry("%dx%d"%root.minsize());root.update_idletasks()
                for key in app.pages:
                    app.show_page(key);root.update_idletasks()
                    if app.glass and root.winfo_viewable() and app.pages[key].winfo_ismapped():
                        if app.glass.job is not None:
                            root.after_cancel(app.glass.job);app.glass.job=None
                        app.glass.render()
                    self.assertEqual(app.active_page,key)
                    if app.glass and app.glass.scene_key is not None:
                        self.assertTrue(any(name=="Card.TFrame" for name,_ in app.glass.scene_key[2]))
                        self.assertLessEqual(len(app.glass.cache),4)
                    if root.winfo_viewable() and app.pages[key].winfo_ismapped():
                        page=app.pages[key]
                        self.assertGreaterEqual(page.winfo_height(),page.winfo_reqheight())
                        self.assertGreaterEqual(page.winfo_width(),page.winfo_reqwidth())
                app.show_page("theme");root.update_idletasks()
                def descendants(parent):
                    for child in parent.winfo_children():
                        yield child
                        yield from descendants(child)
                slider=next(w for w in descendants(app.pages["theme"]) if isinstance(w,ttk.Scale))
                slider.set(25);self.assertEqual(app.volume.get(),25)
                slider.set(65);self.assertEqual(app.volume.get(),65)
                app.show_page("settings");root.update_idletasks()
                self.assertTrue(str(app.nav["settings"].cget("style")).endswith("Selected.Nav.TButton"))
                app.close()
                self.assertTrue(app.exiting)
                if app.glass:
                    self.assertTrue(app.glass.closed)
                    self.assertIsNone(app.glass.job)
            finally:
                if not app.exiting: app.destroy()
