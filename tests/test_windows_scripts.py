"""The double-click restart wrapper; lifecycle scripts are checked by hand on Windows."""

from pathlib import Path
import unittest

REPOSITORY = Path(__file__).resolve().parents[1]


class RestartWrapperTests(unittest.TestCase):
    def test_double_click_wrapper_uses_own_directory_and_holds_failures_open(self):
        wrapper = (REPOSITORY / "restart-server.cmd").read_text()
        self.assertIn("%~dp0scripts\\restart-server.ps1", wrapper)
        self.assertIn("-Pause", wrapper)
        self.assertIn("exit /b", wrapper.lower())


if __name__ == "__main__":
    unittest.main()
