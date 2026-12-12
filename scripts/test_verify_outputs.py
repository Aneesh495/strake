"""The release verifier must use only the current command's output."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import verify_outputs


class PipelineVerifierTest(unittest.TestCase):
    def test_previous_output_cannot_make_a_noop_pipeline_pass(self):
        with TemporaryDirectory() as directory:
            stale = Path(directory, "cardiac_test.pgm")
            stale.write_bytes(b"previous output" * 100)
            with patch.object(verify_outputs, "BASE_DIR", directory), \
                 patch.object(verify_outputs.subprocess, "run", return_value=type("Result", (), {"returncode": 0})()):
                with self.assertRaises(SystemExit):
                    verify_outputs.run_pipeline_test()
            self.assertTrue(stale.exists(), "unrelated previous result must be left alone")


if __name__ == "__main__":
    unittest.main()
