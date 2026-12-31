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
                original=set(root.tk.call("image","names"))
                assets=len(app.theme_assets.cache)
                for image in app._ui_images+list(app.theme_assets.cache.values()):
                    self.assertLessEqual(max(image.width(),image.height()),96)
                for key in tuple(app.pages)*4:
                    app.show_page(key);root.update_idletasks()
                    self.assertEqual(app.active_page,key)
                    self.assertEqual(len(app.theme_assets.cache),assets)
                    images=set(root.tk.call("image","names"))
                    if key=="theme":
                        self.assertIsNotNone(app.preview_image)
                        self.assertEqual(images,original | {str(app.preview_image)})
                    else:
                        self.assertIsNone(app.preview_image)
                        self.assertEqual(images,original)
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
                self.assertIsNone(app.poll_job)
            finally:
                if not app.exiting: app.destroy()
