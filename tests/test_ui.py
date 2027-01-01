import tempfile
import time
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import patch

import tandao_file_agent as agent
import ui_theme


class OrganizeUiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "workspace"
        (self.root / "nested").mkdir(parents=True)
        for name, content in [
            ("a.pdf", "a"), ("b.pdf", "b"), ("nested/c.png", "c"),
            ("copy1.txt", "same"), ("copy2.txt", "same"),
        ]:
            (self.root / name).write_text(content, encoding="utf-8")
        db = patch.object(agent, "DB_PATH", Path(self.tmp.name) / "history.sqlite3")
        db.start()
        self.addCleanup(db.stop)
        # An unexpected dialog would block the run for ever, so make it fail instead.
        for name in ("askyesno", "showerror", "showwarning", "showinfo"):
            dialog = patch.object(agent.messagebox, name, side_effect=AssertionError(f"Unexpected {name}"))
            dialog.start()
            self.addCleanup(dialog.stop)
        try:
            self.app = agent.App()
        except tk.TclError as exc:
            self.skipTest(f"No display: {exc}")
        self.addCleanup(self.app.on_close)

    def settle(self):
        deadline = time.monotonic() + 15
        while True:
            self.app.update()
            if not self.app._is_busy():
                return
            self.assertLess(time.monotonic(), deadline, "Timed out waiting for background work")
            time.sleep(0.01)

    def test_bundled_icons_load_and_the_app_survives_without_them(self):
        self.assertTrue(self.app.organize_button.cget("image"))
        self.assertIn("Images/disabled", self.app.ui_icons)
        with patch.object(ui_theme, "ASSETS", Path(self.tmp.name)):
            self.assertEqual(ui_theme.load_icons(self.app, round), {})
            self.assertEqual(set(ui_theme.category_icons(self.app, round, {})), set(agent.CATEGORIES))

    def test_every_category_has_a_colour(self):
        self.assertEqual(set(agent.CATEGORIES), set(self.app.icons))

    def test_organize_button_is_fully_visible_at_minimum_size(self):
        self.app.geometry("{}x{}".format(*self.app.minsize()))
        self.app.update()
        self.app.update()
        button = self.app.organize_button
        self.assertGreaterEqual(button.winfo_height(), button.winfo_reqheight())
        bottom = button.winfo_rooty() + button.winfo_height()
        self.assertLessEqual(bottom, self.app.winfo_rooty() + self.app.winfo_height())

    def test_scope_follows_selection_then_folder_and_excludes_name_clashes(self):
        (self.root / "Documents").mkdir()
        (self.root / "Documents" / "copy1.txt").write_text("other", encoding="utf-8")
        self.app.include_subfolders.set(True)
        self.app.open_folder(self.root)
        self.settle()
        label = lambda: self.app.organize_button.cget("text")
        self.assertEqual(label(), "Organize 4 files")
        self.app.rail._toggle(self.app.rail.categories.index("Images"))
        self.assertEqual(label(), "Organize 1 file into Images")
        self.app.rail._toggle(self.app.rail.categories.index("Images"))
        rows = {self.app.table.item(i, "text"): i for i in self.app.table.get_children()}
        self.app.table.selection_set((rows["a.pdf"], rows["copy1.txt"]))
        self.app.update()
        self.assertEqual(label(), "Organize 1 selected file")
        self.app.table.selection_set((rows["copy1.txt"],))
        self.app.update()
        self.assertEqual(str(self.app.organize_button.cget("state")), "disabled")

    def test_subfolders_are_left_alone_by_default(self):
        self.app.open_folder(self.root)
        self.settle()
        self.assertEqual(self.app.organize_button.cget("text"), "Organize 4 files")
        with patch.object(agent.messagebox, "askyesno", return_value=True):
            self.app.organize_button.invoke()
            self.settle()
        self.assertTrue((self.root / "nested" / "c.png").exists())
        self.assertTrue((self.root / "Documents" / "a.pdf").exists())

    def test_history_undoes_an_older_organize_without_a_chosen_folder(self):
        self.app.open_folder(self.root)
        self.settle()
        with patch.object(agent.messagebox, "askyesno", return_value=True):
            self.app.organize_button.invoke()
            self.settle()
            (self.root / "later.pdf").write_text("later", encoding="utf-8")
            self.app.do_scan()
            self.settle()
            self.app.organize_button.invoke()
            self.settle()
            self.assertEqual(len(self.app.history_entries), 2)
            self.app.root_dir = None
            self.app.history_tree.selection_set(self.app.history_entries[1].batch)
            self.app.update()
            self.app.history_undo_button.invoke()
            self.settle()
        self.assertTrue((self.root / "a.pdf").exists())
        self.assertTrue((self.root / "Documents" / "later.pdf").exists())
        self.assertEqual(self.app.stats_label.cget("text"), "Put back 4 files.")
        self.assertEqual(str(self.app.history_undo_button.cget("state")), "disabled")

    def test_remove_duplicates_then_put_them_back_from_history(self):
        self.app.open_folder(self.root)
        self.settle()
        button = self.app.duplicates_button
        self.assertEqual(button.cget("text"), "Remove 1 duplicate")
        rows = {self.app.table.item(i, "text"): i for i in self.app.table.get_children()}
        self.app.table.selection_set((rows["a.pdf"],))
        self.app.update()
        self.assertEqual(str(button.cget("state")), "disabled")
        self.app.table.selection_set(())
        self.app.update()
        with patch.object(agent.messagebox, "askyesno", return_value=True):
            button.invoke()
            self.settle()
            self.assertIn("Removed 1 duplicate.", self.app.stats_label.cget("text"))
            self.assertFalse(button.winfo_manager())
            self.assertEqual(len(list((self.root / agent.REMOVED_FOLDER).iterdir())), 1)
            status = self.app.history_tree.item(self.app.history_entries[0].batch, "values")[3]
            self.assertEqual(status, "Duplicates removed")
            self.app.history_undo_button.invoke()
            self.settle()
        self.assertTrue((self.root / "copy1.txt").exists())
        self.assertTrue((self.root / "copy2.txt").exists())

    def test_list_is_grouped_by_type(self):
        for name in ("z.mp3", "a.zip", "b.xyz", "0.mp3"):
            (self.root / name).write_text(name, encoding="utf-8")
        self.app.open_folder(self.root)
        self.settle()
        groups = [self.app.table.item(i, "values")[1] for i in self.app.table.get_children()]
        self.assertEqual(groups, ["Documents"] * 4 + ["Audio"] * 2 + ["Archives", "Other"])

    def test_organize_then_undo(self):
        self.app.include_subfolders.set(True)
        self.app.open_folder(self.root)
        self.settle()
        self.assertFalse(self.app.undo_available)
        with patch.object(agent.messagebox, "askyesno", return_value=False):
            self.app.organize_button.invoke()
        self.assertTrue((self.root / "a.pdf").exists())
        with patch.object(agent.messagebox, "askyesno", return_value=True):
            self.app.organize_button.invoke()
            self.settle()
            self.assertTrue((self.root / "Documents" / "a.pdf").exists())
            self.assertTrue((self.root / "Images" / "c.png").exists())
            self.assertTrue((self.root / "Documents" / "copy1.txt").exists())
            self.assertTrue((self.root / "Documents" / "copy2.txt").exists())
            self.assertIn("Organized 5 files.", self.app.stats_label.cget("text"))
            self.app.undo_button.invoke()
            self.settle()
        self.assertTrue((self.root / "a.pdf").exists())
        self.assertTrue((self.root / "nested" / "c.png").exists())


if __name__ == "__main__":
    unittest.main()
