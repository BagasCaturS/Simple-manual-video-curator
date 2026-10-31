import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QMimeData, QPointF, Qt, QUrl
from PySide6.QtGui import QDropEvent, QImage, QShortcut
from PySide6.QtWidgets import QApplication, QMessageBox

import main
import state

app = QApplication.instance() or QApplication([])


class UITest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.w = main.VidCurator()
        self.w.folder = self.root
        self.w.files = [self.touch("a.mp4"), self.touch("b.mp4")]
        self.w.marks = {}
        self.w.index = 0
        self.w.mode = "videos"
        patch.object(self.w, "load").start()
        patch.object(self.w, "_confirm_finish", return_value=True).start()
        patch.object(QMessageBox, "information").start()
        patch.object(QMessageBox, "critical").start()
        self.addCleanup(patch.stopall)
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(self.w.close)

    def touch(self, name):
        path = self.root / name
        path.write_bytes(b"x")
        return path

    def image(self, name):
        path = self.root / name
        QImage(8, 6, QImage.Format_RGB32).save(str(path))
        return path

    def test_shortcuts_do_not_auto_repeat(self):
        shortcuts = self.w.findChildren(QShortcut)
        self.assertTrue(shortcuts)
        for shortcut in shortcuts:
            self.assertFalse(shortcut.autoRepeat(), shortcut.key().toString())

    def test_human_size(self):
        self.assertEqual(main.human_size(0), "0 B")
        self.assertEqual(main.human_size(1536), "1.5 KB")

    def test_undo_restores_previous_mark(self):
        self.w.mark(0)
        self.assertEqual(self.w.marks[self.w.files[0]], "accepted")
        self.assertEqual(self.w.index, 1)
        self.w.undo()
        self.assertNotIn(self.w.files[0], self.w.marks)
        self.assertEqual(self.w.index, 0)

    def test_open_folder_resumes_at_first_unmarked(self):
        state.save(
            self.root,
            {
                "buckets": state.DEFAULT_BUCKETS,
                "marks": {"a.mp4": "accepted"},
                "ignored": [],
                "recursive": False,
            },
        )
        with patch.object(main.QFileDialog, "getExistingDirectory", return_value=str(self.root)):
            self.w.open_folder()
        self.assertEqual(self.w.index, 1)
        self.assertEqual(self.w.marks[self.root / "a.mp4"], "accepted")

    def test_parse_buckets_keeps_ids_and_rejects_duplicate_folders(self):
        buckets, folders = self.w._parse_buckets([("accepted", "Keep", "keep")])
        self.assertEqual(buckets, [{"id": "accepted", "label": "Keep", "folder": "keep"}])
        self.assertEqual(folders, {"keep"})
        with self.assertRaises(ValueError):
            self.w._parse_buckets([(None, "A", "x"), (None, "B", "x")])

    def test_finish_moves_marked_files(self):
        self.w.marks = {self.w.files[0]: "accepted", self.w.files[1]: "declined"}
        self.w.finish()
        self.assertTrue((self.root / "accepted" / "a.mp4").exists())
        self.assertTrue((self.root / "declined" / "b.mp4").exists())
        self.assertEqual(self.w.files, [])

    def test_finish_moves_to_three_buckets(self):
        third = self.touch("c.mp4")
        self.w.files.append(third)
        self.w.buckets = [
            {"id": "accepted", "label": "Keep", "folder": "keep"},
            {"id": "maybe", "label": "Maybe", "folder": "maybe"},
            {"id": "declined", "label": "Drop", "folder": "drop"},
        ]
        self.w.marks = {self.w.files[0]: "accepted", third: "maybe"}
        self.w.finish()
        self.assertTrue((self.root / "keep" / "a.mp4").exists())
        self.assertTrue((self.root / "maybe" / "c.mp4").exists())

    def test_finish_retries_locked_file(self):
        path = self.w.files[0]
        self.w.marks = {path: "accepted"}
        original = self.w._move_jobs
        calls = []

        def flaky(jobs):
            calls.append(jobs)
            if len(calls) == 1:
                return [], [(p, d, "locked") for p, d in jobs]
            return original(jobs)

        with patch("main.wait"), patch.object(self.w, "_move_jobs", side_effect=flaky):
            self.w.finish()
        self.assertEqual(len(calls), 2)
        self.assertTrue((self.root / "accepted" / "a.mp4").exists())

    def test_failed_move_keeps_mark(self):
        path = self.w.files[0]
        self.w.marks = {path: "accepted"}
        with patch("main.wait"), patch.object(
            self.w, "_move_jobs", return_value=([], [(path, "accepted", "locked")])
        ):
            self.w.finish()
        self.assertEqual(self.w.marks, {path: "accepted"})
        self.assertTrue(path.exists())

    def test_open_mixed_prompts_once_and_remembers(self):
        photo = self.image("p.png")
        with patch.object(self.w, "_prompt_mode", return_value="photos") as prompt:
            self.w.open_path(self.root)
        prompt.assert_called_once_with(2, 1)
        self.assertEqual(self.w.mode, "photos")
        self.assertEqual(self.w.files, [photo])
        self.assertEqual(state.load(self.root)["mode"], "photos")

        with patch.object(self.w, "_prompt_mode") as prompt:
            self.w.open_path(self.root)
        prompt.assert_not_called()
        self.assertEqual(self.w.mode, "photos")

    def test_photo_load_shows_photo_and_details(self):
        photo = self.image("p.png")
        self.w.mode = "photos"
        self.w.files = [photo]
        self.w.index = 0
        self.w._apply_mode()
        main.VidCurator.load(self.w)
        self.assertEqual(self.w.stage.currentWidget(), self.w.photo)
        self.assertEqual(self.w._photo_size.width(), 8)
        self.assertIn("8x6", self.w.details_label.text())
        self.assertFalse(self.w.play_btn.isEnabled())
        self.assertTrue(self.w.prev_btn.isEnabled())

    def test_both_mode_disables_controls_for_photo(self):
        photo = self.image("p.png")
        self.w.mode = "both"
        self.w.files = [photo, self.w.files[0]]
        self.w.index = 0
        main.VidCurator.load(self.w)
        self.assertFalse(self.w.play_btn.isEnabled())
        self.assertFalse(self.w.volume.isEnabled())
        self.w.index = 1
        with patch.object(self.w.player, "setSource"):
            main.VidCurator.load(self.w, autoplay=False)
        self.assertTrue(self.w.play_btn.isEnabled())
        self.assertTrue(self.w.volume.isEnabled())

    def test_finish_moves_photos(self):
        photo = self.image("p.png")
        self.w.mode = "photos"
        self.w.files = [photo]
        self.w.marks = {photo: "accepted"}
        self.w.finish()
        self.assertTrue((self.root / "accepted" / "p.png").exists())

    def test_finish_keeps_marks_from_other_mode(self):
        video = self.w.files[0]
        photo = self.image("p.png")
        self.w._videos = list(self.w.files)
        self.w._photos = [photo]
        self.w.mode = "photos"
        self.w.files = [photo]
        self.w.marks = {video: "accepted", photo: "accepted"}
        self.w.finish()
        self.assertTrue((self.root / "accepted" / "p.png").exists())
        self.assertTrue(video.exists())
        self.assertEqual(self.w.marks[video], "accepted")
        self.assertEqual(state.load(self.root)["marks"], {"a.mp4": "accepted"})

    def test_counts_escape_bucket_labels(self):
        self.w.buckets = [{"id": "x", "label": "<b>Pwn</b>", "folder": "x"}]
        self.w._update_counts()
        self.assertIn("&lt;b&gt;Pwn&lt;/b&gt;", self.w.counts.text())
        self.assertNotIn("<b>Pwn</b>", self.w.counts.text())
        self.assertEqual(self.w.counts.textFormat(), Qt.RichText)
        self.assertEqual(self.w.decision_note.textFormat(), Qt.PlainText)

    def test_mode_switch_to_both(self):
        photo = self.image("p.png")
        self.w._videos = list(self.w.files)
        self.w._photos = [photo]
        self.w.mode_combo.blockSignals(True)
        self.w.mode_combo.setCurrentIndex(2)
        self.w.mode_combo.blockSignals(False)
        self.w._change_mode(2)
        self.assertEqual(self.w.mode, "both")
        self.assertEqual(self.w.files, sorted(self.w._videos + [photo]))
        self.assertEqual(state.load(self.root)["mode"], "both")

    def test_unreadable_photo_shows_error(self):
        bad = self.touch("bad.jpg")
        self.w.mode = "photos"
        self.w.files = [bad]
        self.w.index = 0
        main.VidCurator.load(self.w)
        self.assertIn("Cannot open", self.w.photo.text())
        self.assertIsNone(self.w._photo_size)

    def test_unreadable_raw_shows_error(self):
        bad = self.touch("bad.dng")
        self.w.mode = "photos"
        self.w.files = [bad]
        self.w.index = 0
        main.VidCurator.load(self.w)
        self.assertIn("Cannot open", self.w.photo.text())
        self.assertIsNone(self.w._photo_size)

    def test_open_mixed_counts_raw_as_photo(self):
        raw = self.touch("p.dng")
        with patch.object(self.w, "_prompt_mode", return_value="photos") as prompt:
            self.w.open_path(self.root)
        prompt.assert_called_once_with(2, 1)
        self.assertEqual(self.w.files, [raw])

    def test_drop_folder_opens_it(self):
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(self.root))])
        event = QDropEvent(
            QPointF(0, 0), Qt.CopyAction, mime, Qt.LeftButton, Qt.NoModifier
        )
        with patch.object(self.w, "open_path") as open_path:
            self.w.dropEvent(event)
        open_path.assert_called_once_with(self.root)


if __name__ == "__main__":
    unittest.main()
