import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import fast
import runner


class FastSelectionTests(unittest.TestCase):
    def run_fast(self, changed, engines):
        with tempfile.TemporaryDirectory(dir=runner.ROOT / "evidence") as directory:
            run_id = "sel-" + Path(directory).name.lower().replace("_", "-")
            with mock.patch.object(fast.layers, "changed_files", return_value=changed), \
                    mock.patch.object(fast.layers, "impacted", return_value=(engines, {})), \
                    mock.patch.object(fast, "run_l1", return_value=[]) as l1, \
                    mock.patch.object(fast, "run_l2", return_value=[]), \
                    mock.patch.object(fast, "ROOT", Path(directory)):
                (Path(directory) / "evidence").mkdir()
                code = fast.main(["--layer", "L1", "--layer", "L2", "--engines", "postgres,mysql",
                                  "--base", "HEAD", "--run-id", run_id])
                report = json.loads((Path(directory) / "evidence" / run_id / "fast-report.json").read_text())
            return code, report, l1

    def test_change_that_touches_no_cell_is_not_impacted_and_passes(self):
        code, report, l1 = self.run_fast(["specs/x.md"], set())
        self.assertEqual((code, report["status"]), (0, "not_impacted"))
        l1.assert_not_called()

    def test_selected_engines_with_no_results_still_fail(self):
        code, report, _ = self.run_fast(["crates/oo-core/src/lib.rs"], {"postgres"})
        self.assertEqual((code, report["status"]), (1, "failed"))


if __name__ == "__main__":
    unittest.main()
