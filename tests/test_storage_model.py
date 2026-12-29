"""Path identity and atomic catalog/feedback operations on the fresh schema."""

from pathlib import Path
from contextlib import closing
from datetime import datetime, timedelta, timezone
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import ntpath
import os
import sqlite3
import time
import unittest
from unittest.mock import patch

from pocket_media_manager.config import Settings
from pocket_media_manager.recommender import recent_boost
from pocket_media_manager.storage import (
    Conflict,
    Database,
    FeedbackRequired,
    file_changed_at,
    normalize_relative_path,
)


class StorageModelTests(unittest.TestCase):
    def setUp(self):
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.data = Path(self.enterContext(TemporaryDirectory()))
        self.database = Database(Settings(self.root, self.data))
        self.database.initialize()

    def add_file(self, name="Anime/日本語 #50% 'edit'.mp4"):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"media")
        return name

    def open_clip(self, name):
        return self.database.create_encounter(name, "/explore")

    def respond(self, name, response):
        encounter = self.open_clip(name)
        return self.database.submit_feedback(encounter["id"], response)

    def test_initialization_is_empty_and_requires_supported_fresh_schema(self):
        self.add_file()
        self.assertFalse(self.database.has_media())
        with self.database.connect() as conn:
            self.assertEqual(3, conn.execute("PRAGMA user_version").fetchone()[0])
            tables = {
                row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
            }
            self.assertEqual({"media", "encounters", "settings"}, tables)
        with self.database.connect(write=True) as conn:
            conn.execute("PRAGMA user_version=2")
        with self.assertRaisesRegex(ValueError, "fresh database"):
            self.database.initialize()
        with self.database.connect() as conn:
            self.assertEqual(2, conn.execute("PRAGMA user_version").fetchone()[0])

    def test_same_path_edits_preserve_preferences_encounters_and_current_work(self):
        name = self.add_file()
        self.assertEqual([name], self.database.refresh_library()["added"])
        encounter = self.open_clip(name)
        self.database.preference_for_encounter(encounter["id"], "favorite", True)
        self.database.submit_feedback(encounter["id"], "less_often")
        task_encounter = self.open_clip(name)
        self.database.submit_other(task_encounter["id"], "trim")
        original = self.database.media(name)
        (self.root / name).write_bytes(b"replacement with different size")
        self.assertEqual(self.root / name, self.database.verify_media(name))
        self.database.refresh_library()
        self.assertEqual(original, self.database.media(name))
        self.assertEqual("trim", self.database.encounter(task_encounter["id"])["feedback"])
        self.assertEqual([], self.database.candidates())
        self.assertEqual([], self.database.media_rows())
        self.database.resolve_tasks([name])
        self.assertEqual(1, len(self.database.candidates()))
        # A retry after resolution must not recreate completed maintenance work.
        self.database.submit_other(task_encounter["id"], "trim")
        self.assertIsNone(self.database.media(name)["other_feedback"])

    def test_refresh_reports_additions_and_deletes_everything_about_missing_files(self):
        names = [self.add_file(f"Anime/{number:02}.mp4") for number in range(12)]
        self.assertEqual(names, self.database.refresh_library()["added"])
        gone, kept = names[0], names[1]
        self.respond(kept, "less_often")
        encounter = self.open_clip(gone)
        self.database.submit_other(encounter["id"], "fix")
        (self.root / gone).rename(self.root / "moved.mp4")
        result = self.database.refresh_library()
        self.assertEqual(
            {"total": 12, "added": ["moved.mp4"], "removed": [gone], "saved": True}, result
        )
        self.assertEqual([], self.database.tasks())
        for lookup, value in (
            (self.database.media, gone),
            (self.database.encounter, encounter["id"]),
        ):
            with self.assertRaises(KeyError):
                lookup(value)
        self.assertEqual(1, self.database.media(kept)["less_often_count"])
        backup = next((self.data / "backups").glob("*.sqlite3"))
        with closing(sqlite3.connect(backup)) as conn:
            saved = conn.execute("SELECT feedback FROM encounters ORDER BY selected_at").fetchall()
        self.assertEqual([("less_often",), ("fix",)], saved)
        self.assertEqual([], self.database.refresh_library()["removed"])
        self.assertEqual(1, len(list((self.data / "backups").iterdir())))

    def test_refresh_changes_nothing_when_unreadable_or_many_files_are_missing(self):
        first, second = self.add_file("first.mp4"), self.add_file("second.mp4")
        self.database.refresh_library()
        self.respond(first, "less_often")
        (self.root / first).unlink()

        def partial_walk(*args, **kwargs):
            yield str(self.root), [], [second]
            kwargs["onerror"](PermissionError("Folder is unreadable"))

        with patch("pocket_media_manager.storage.os.walk", side_effect=partial_walk):
            with self.assertRaises(PermissionError):
                self.database.refresh_library(confirmed=True)
        self.add_file("new.mp4")
        result = self.database.refresh_library()
        self.assertEqual(([first], False), (result["removed"], result["saved"]))
        self.assertEqual(1, self.database.media(first)["less_often_count"])
        with self.assertRaises(KeyError):
            self.database.media("new.mp4")
        self.assertTrue(self.database.refresh_library(confirmed=True)["saved"])
        self.assertEqual(
            ["new.mp4", second], [row["relative_path"] for row in self.database.media_rows()]
        )

    def test_windows_case_changes_reuse_original_spelling_and_history(self):
        name = self.add_file("Anime/Épisode.MP4")
        self.database.refresh_library()
        encounter = self.respond(name, "less_often")
        (self.root / name).rename(self.root / "Anime/épisode.mp4")
        with patch(
            "pocket_media_manager.storage._path_key",
            side_effect=lambda value: ntpath.normcase(normalize_relative_path(value)),
        ):
            self.database.refresh_library()
        self.assertEqual([name], [row["relative_path"] for row in self.database.media_rows()])
        self.assertEqual(1, self.database.media(name)["less_often_count"])
        self.assertEqual(name, self.database.encounter(encounter["id"])["media_path"])

    def test_less_often_and_enjoyment_apply_once_and_restoration_clears_count(self):
        name = self.add_file()
        self.database.refresh_library()
        for expected in (1, 2):
            encounter = self.respond(name, "less_often")
            self.database.submit_feedback(encounter["id"], "less_often")
            self.assertEqual(expected, self.database.media(name)["less_often_count"])
        for expected in (1, 0, 0):
            encounter = self.respond(name, "enjoyed")
            self.database.submit_feedback(encounter["id"], "enjoyed")
            self.assertEqual(expected, self.database.media(name)["less_often_count"])
        self.respond(name, "less_often")
        encounter = self.open_clip(name)
        self.database.preference_for_encounter(encounter["id"], "less_often", False)
        self.assertEqual(0, self.database.media(name)["less_often_count"])
        self.assertIsNotNone(self.database.pending_encounter())
        self.database.submit_feedback(encounter["id"], "no_feedback")
        candidate = self.database.candidates()[0]
        self.assertEqual(3, candidate["enjoyed_count"])
        with self.assertRaises(Conflict):
            self.database.submit_feedback(encounter["id"], "enjoyed")

    def test_file_change_date_is_the_later_believable_date(self):
        now = time.time()
        day = 86400
        for created, modified, expected in (
            (now - day, now - 90 * day, now - day),  # copied in with an old modified date
            (now - 90 * day, now - day, now - day),  # edit saved over the original
            (now - day, now + 90 * day, now - day),  # wrong clock on one date
            (now + day, now + day, None),
        ):
            with self.subTest(created=created - now, modified=modified - now):
                info = SimpleNamespace(st_birthtime=created, st_ctime=created, st_mtime=modified)
                result = file_changed_at(info)
                if expected is None:
                    self.assertIsNone(result)
                else:
                    self.assertAlmostEqual(
                        datetime.fromisoformat(result).timestamp(), expected, places=3
                    )

    def test_openings_use_up_recent_priority_until_the_file_is_replaced(self):
        name = self.add_file()
        self.database.refresh_library()

        def has_priority():
            return recent_boost(self.database.candidates()[0], datetime.now(timezone.utc)) > 0

        def play(response, error=None):
            encounter = self.open_clip(name)
            with self.database.playback(encounter["id"]) as conn:
                self.database.mark_launch(conn, encounter["id"], error)
            self.database.submit_feedback(encounter["id"], response)

        self.assertTrue(has_priority())
        play("not_in_mood")
        self.assertTrue(has_priority())
        play("no_feedback", error="Player missing")
        self.assertTrue(has_priority())
        play("less_often")
        self.assertFalse(has_priority())
        # A later Not in the mood does not bring used priority back.
        play("not_in_mood")
        self.assertFalse(has_priority())

        time.sleep(0.05)
        self.add_file()
        self.assertTrue(has_priority())
        self.assertEqual(1, self.database.media(name)["less_often_count"])
        (self.root / name).unlink()
        self.assertIsNone(self.database.candidates()[0]["file_changed_at"])

    @unittest.skipUnless(os.name == "nt", "Windows keeps creation and modification independent")
    def test_file_copied_in_with_an_old_modified_date_counts_as_recent(self):
        name = self.add_file()
        old = time.time() - 400 * 86400
        os.utime(self.root / name, (old, old))
        self.database.refresh_library()
        changed = datetime.fromisoformat(self.database.candidates()[0]["file_changed_at"])
        self.assertLess(datetime.now(timezone.utc) - changed, timedelta(minutes=5))

    def test_pending_feedback_and_global_preferences_survive_database_reopening(self):
        name = self.add_file()
        self.database.refresh_library()
        self.assertEqual({"player": "vlc", "folders": []}, self.database.preferences())
        self.database.update_preferences(player="mpv", folders=["Anime"])
        encounter = self.open_clip(name)
        reopened = Database(self.database.settings)
        reopened.initialize()
        self.assertEqual(encounter["id"], reopened.pending_encounter()["id"])
        self.assertEqual({"player": "mpv", "folders": ["Anime"]}, reopened.preferences())
        with self.assertRaises(FeedbackRequired):
            reopened.create_encounter(name, "/")
        with self.assertRaises(FeedbackRequired):
            reopened.update_preferences(player="vlc")
        with self.database.connect(write=True) as conn:
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute(
                    "INSERT INTO encounters(id,media_path,selected_at,return_path) VALUES ('second',?,'now','/')",
                    (name,),
                )
        reopened.submit_feedback(encounter["id"], "no_feedback")
        self.assertIsNone(self.database.pending_encounter())

    def test_reset_clears_all_app_data_but_backups_and_media_survive(self):
        name = self.add_file()
        self.database.refresh_library()
        self.database.update_preferences(player="mpv", folders=["Anime"])
        self.respond(name, "less_often")
        self.database.reset_library()
        with self.database.connect() as conn:
            for table in ("media", "encounters", "settings"):
                self.assertEqual(0, conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
        backups = list((self.data / "backups").glob("*.sqlite3"))
        self.assertEqual(1, len(backups))
        with closing(sqlite3.connect(backups[0])) as conn:
            self.assertEqual(1, conn.execute("SELECT less_often_count FROM media").fetchone()[0])
            self.assertEqual(
                '"mpv"', conn.execute("SELECT value FROM settings WHERE key='player'").fetchone()[0]
            )
        self.assertTrue((self.root / name).is_file())
        self.assertEqual({"player": "vlc", "folders": []}, self.database.preferences())
        self.assertEqual([], self.database.media_rows())

    def test_paths_preserve_valid_windows_names_and_reject_outside_paths(self):
        self.assertEqual(
            "Anime/日本語 #50% 'edit'.mp4", normalize_relative_path("Anime\\日本語 #50% 'edit'.mp4")
        )
        for value in (
            "",
            ".",
            "..",
            "../outside.mp4",
            "Anime/../outside.mp4",
            "/absolute.mp4",
            r"C:\file.mp4",
            "C:file.mp4",
            r"\\server\share\file.mp4",
        ):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    normalize_relative_path(value)


if __name__ == "__main__":
    unittest.main()
