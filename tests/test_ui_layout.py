import tkinter as tk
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
                root.geometry("%dx%d"%root.minsize());root.update()
                for key in app.pages:
                    app.show_page(key);root.update()
                    self.assertEqual(app.active_page,key)
                    if root.winfo_viewable():
                        page=app.pages[key]
                        self.assertGreaterEqual(page.winfo_height(),page.winfo_reqheight())
                        self.assertGreaterEqual(page.winfo_width(),page.winfo_reqwidth())
                self.assertEqual(app.nav["settings"].cget("style"),"Selected.Nav.TButton")
                app.close()
                self.assertTrue(app.exiting)
            finally:
                if not app.exiting: app.destroy()
