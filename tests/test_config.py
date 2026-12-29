from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pocket_media_manager.config import REPOSITORY, load_settings


class ConfigurationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.env = self.root / "settings.env"
        self.env.write_text(
            f'POCKET_MEDIA_MANAGER_MEDIA_ROOT="{self.root}"\nPOCKET_MEDIA_MANAGER_PORT=8787\n',
            encoding="utf-8",
        )

    def test_real_environment_overrides_file_without_mutating_environment(self):
        settings = load_settings(self.env, environ={"POCKET_MEDIA_MANAGER_PORT": "8899"})
        self.assertEqual(settings.port, 8899)
        self.assertEqual(settings.public_base_url, "http://127.0.0.1:8899")
        self.assertEqual(settings.media_root, self.root.resolve())
        self.assertEqual(settings.database_file, REPOSITORY / "data" / "pocket-media.sqlite3")
        with self.assertRaises(AttributeError):
            settings.port = 1
        self.assertIsInstance(settings.supported_extensions, frozenset)

    def test_literal_windows_paths_are_not_unescaped(self):
        self.env.write_text(
            self.env.read_text() + 'POCKET_MEDIA_MANAGER_MPV_PATH="C:\\new\\tools\\mpv.exe"\n'
        )
        settings = load_settings(self.env, environ={})
        self.assertEqual(settings.mpv_path, r"C:\new\tools\mpv.exe")

    def test_invalid_values_are_rejected(self):
        for name, value in (
            ("PORT", "65536"),
            ("PORT", "no"),
            ("PUBLIC_BASE_URL", "http://example/path"),
            ("PUBLIC_BASE_URL", "http://example:99999"),
            ("STREAM_FOLDER", ".."),
            ("SUPPORTED_EXTENSIONS", ".mp4,../"),
            ("HOST", ""),
            ("MEDIA_ROOT", "relative/path"),
        ):
            with self.subTest(name=name, value=value), self.assertRaises(ValueError):
                load_settings(self.env, environ={"POCKET_MEDIA_MANAGER_" + name: value})

    def stream_folders(self, value):
        environ = {"POCKET_MEDIA_MANAGER_STREAM_FOLDER": value}
        return load_settings(self.env, environ=environ).stream_folders

    def test_stream_folders_are_relative_to_the_media_root_or_absolute(self):
        root = self.root.resolve()
        outside = root.parent / "not-connected" / "Shows"
        self.assertEqual(load_settings(self.env, environ={}).stream_folders, (root / "_stream",))
        self.assertEqual(self.stream_folders("_stream"), (root / "_stream",))
        self.assertEqual(
            self.stream_folders(rf"_stream | nested\Films | {outside} |"),
            (root / "_stream", root / "nested" / "Films", outside),
        )
        self.assertEqual(self.stream_folders(str(outside)), (outside,))

    def test_ambiguous_or_unsafe_stream_folders_are_rejected(self):
        root = self.root.resolve()
        for value, message in (
            ("|", "at least one"),
            ("../Shows", "full path"),
            (".", "contain the media directory"),
            (str(root.parent), "contain the media directory"),
            (root.anchor, "whole drive"),
            (str(REPOSITORY / "data"), "repository"),
            ("_stream|_stream", "overlap"),
            ("_stream|_stream/Shows", "overlap"),
            (f"Shows|{root.parent / 'other' / 'shows'}", "different"),
        ):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, message):
                self.stream_folders(value)

    def test_missing_media_root_is_actionable(self):
        with self.assertRaisesRegex(ValueError, "POCKET_MEDIA_MANAGER_MEDIA_ROOT"):
            load_settings(self.root / "missing.env", environ={})


if __name__ == "__main__":
    unittest.main()
