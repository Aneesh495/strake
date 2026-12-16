"""The release verifier must use only the current command's output."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import unittest
from unittest.mock import patch

import verify_outputs


class PipelineVerifierTest(unittest.TestCase):
    def test_repository_does_not_track_python_bytecode(self):
        root = Path(__file__).resolve().parents[1]
        if not (root / ".git").exists():
            self.skipTest("source archive has no Git index")
        tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=root, text=True)
        artifacts = [path for path in tracked.split("\0")
                     if "__pycache__" in Path(path).parts or path.endswith(".pyc")]
        self.assertEqual(artifacts, [], "generated Python bytecode belongs outside Git")
        subprocess.run(["git", "check-ignore", "scripts/__pycache__/probe.pyc"],
                       cwd=root, check=True, capture_output=True)

    def test_previous_output_cannot_make_a_noop_pipeline_pass(self):
        with TemporaryDirectory() as directory:
            stale = Path(directory, "cardiac_test.pgm")
            stale.write_bytes(b"previous output" * 100)
            with patch.object(verify_outputs, "BASE_DIR", directory), \
                 patch.object(verify_outputs.subprocess, "run", return_value=type("Result", (), {"returncode": 0})()):
                with self.assertRaises(SystemExit):
                    verify_outputs.run_pipeline_test()
            self.assertTrue(stale.exists(), "unrelated previous result must be left alone")


    def test_rejects_plausibly_large_file_that_is_not_a_16_bit_raster(self):
        def run_with_output(data):
            def fake_pipeline(command, **kwargs):
                Path(command[-1]).write_bytes(data)
                return type("Result", (), {"returncode": 0})()
            with patch.object(verify_outputs.subprocess, "run", side_effect=fake_pipeline):
                verify_outputs.run_pipeline_test()

        head = b"P5\n# synthetic example\n96 96\n65535\n"
        pixels = b"\x0a\x20" * (96 * 96)
        run_with_output(head + pixels)
        for bad in (b"x" * 1200, head + pixels[:-2], head + pixels + b"\x00",
                    head.replace(b"65535", b"255") + pixels,
                    head.replace(b"96 96", b"192 48") + pixels):
            with self.subTest(prefix=bad[:40]):
                with self.assertRaises(SystemExit):
                    run_with_output(bad)


if __name__ == "__main__":
    unittest.main()
