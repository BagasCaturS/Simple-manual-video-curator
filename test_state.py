import json
import tempfile
import unittest
from pathlib import Path

import state


class StateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)

    def test_roundtrip(self):
        state.save(
            self.root,
            {
                "buckets": [{"id": "keep", "label": "Keep", "folder": "keep"}],
                "marks": {"sub/a.mp4": "keep"},
                "ignored": ["old"],
                "recursive": True,
            },
        )
        data = state.load(self.root)
        self.assertEqual(data["marks"], {"sub/a.mp4": "keep"})
        self.assertEqual(data["buckets"], [{"id": "keep", "label": "Keep", "folder": "keep"}])
        self.assertEqual(data["ignored"], ["old"])
        self.assertTrue(data["recursive"])

    def test_corrupt_file_uses_defaults(self):
        (self.root / state.SIDECAR).write_text("{not json", encoding="utf-8")
        data = state.load(self.root)
        self.assertEqual(data["buckets"], state.DEFAULT_BUCKETS)
        self.assertEqual(data["marks"], {})

    def test_mode_roundtrip_and_validation(self):
        base = {
            "buckets": state.DEFAULT_BUCKETS,
            "marks": {},
            "ignored": [],
            "recursive": False,
        }
        state.save(self.root, {**base, "mode": "both"})
        self.assertEqual(state.load(self.root)["mode"], "both")
        state.save(self.root, {**base, "mode": "nope"})
        self.assertIsNone(state.load(self.root)["mode"])
        state.save(self.root, base)
        self.assertIsNone(state.load(self.root)["mode"])

    def test_unknown_bucket_mark_dropped(self):
        state.save(
            self.root,
            {
                "buckets": state.DEFAULT_BUCKETS,
                "marks": {"a.mp4": "ghost"},
                "ignored": [],
                "recursive": False,
            },
        )
        self.assertEqual(state.load(self.root)["marks"], {})

    def test_malformed_field_types_use_safe_defaults(self):
        (self.root / state.SIDECAR).write_text(
            json.dumps(
                {
                    "version": 1,
                    "buckets": 5,
                    "marks": [],
                    "ignored": "old",
                    "recursive": False,
                }
            ),
            encoding="utf-8",
        )
        data = state.load(self.root)
        self.assertEqual(data["buckets"], state.DEFAULT_BUCKETS)
        self.assertEqual(data["marks"], {})
        self.assertEqual(data["ignored"], [])

    def test_note_roundtrip_clear_and_move(self):
        src = self.root / "clip.mp4"
        dst = self.root / "accepted" / "clip (1).mp4"
        dst.parent.mkdir()
        state.save_note(src, "line one\nline two")
        self.assertEqual(state.load_note(src), "line one\nline two")

        state.move_note(src, dst)
        self.assertFalse(state.note_path(src).exists())
        self.assertEqual(state.load_note(dst), "line one\nline two")

        state.save_note(dst, "   ")
        self.assertFalse(state.note_path(dst).exists())

    def test_bad_note_returns_empty(self):
        path = self.root / "clip.mp4"
        state.note_path(path).write_text("{bad", encoding="utf-8")
        self.assertEqual(state.load_note(path), "")

    def test_mark_paths_cannot_escape_folder(self):
        state.save(
            self.root,
            {
                "buckets": state.DEFAULT_BUCKETS,
                "marks": {
                    "sub/a.mp4": "accepted",
                    "../evil.mp4": "accepted",
                    "sub/../../evil.mp4": "accepted",
                    "/abs.mp4": "accepted",
                    "C:/abs.mp4": "accepted",
                    "sub\\a.mp4": "accepted",
                },
                "ignored": [],
                "recursive": False,
            },
        )
        self.assertEqual(state.load(self.root)["marks"], {"sub/a.mp4": "accepted"})


if __name__ == "__main__":
    unittest.main()
