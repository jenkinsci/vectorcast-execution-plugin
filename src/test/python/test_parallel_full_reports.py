"""Tests report command selection for active unit and Cover environments."""

from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock


SCRIPT_DIR = Path(__file__).resolve().parents[2] / "main" / "resources" / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))

import parallel_full_reports


class ParallelFullReportsTests(unittest.TestCase):
    def run_report(self, *, cover_api, unit_api):
        with tempfile.TemporaryDirectory() as workspace:
            environment_directory = Path(workspace) / "build" / "ENV_SAMPLE"
            environment_directory.mkdir(parents=True)
            key = "GNU_C_49/C_SUITE/ENV_SAMPLE"
            params = (
                key, "ENV_SAMPLE", False, "", "build/ENV_SAMPLE", cover_api,
                unit_api, str(Path(workspace) / "Project.vcm"), workspace,
                str(Path(workspace) / "jenkins"), "C:/VectorCAST")
            process = mock.Mock()
            process.communicate.return_value = (b"report created", b"")
            process.returncode = 0

            with mock.patch.object(
                    parallel_full_reports.subprocess, "Popen", return_value=process) as popen:
                result = parallel_full_reports.generate_report(params)

        self.assertEqual((key, b"report created"), result)
        return popen.call_args

    def test_cover_environment_uses_aggregate_coverage_report(self):
        call = self.run_report(cover_api=True, unit_api=False)

        self.assertIn("COVER REPORT AGGREGATE", " ".join(call.args[0]))
        self.assertIn("management/GNU_C_49_C_SUITE_ENV_SAMPLE.html",
                      " ".join(call.args[0]))
        self.assertTrue(call.kwargs["cwd"].replace("\\", "/").endswith(
            "/build/ENV_SAMPLE"))

    def test_unit_environment_uses_custom_full_report(self):
        call = self.run_report(cover_api=False, unit_api=True)

        self.assertIn("REPORT CUSTOM FULL", " ".join(call.args[0]))
        self.assertIn("management/GNU_C_49_C_SUITE_ENV_SAMPLE.html",
                      " ".join(call.args[0]))

    def test_runner_maps_all_environments_through_a_bounded_pool(self):
        runner = object.__new__(parallel_full_reports.RunFullReportsParallel)
        runner.max_concurrent = 3
        runner.variables = [("one",), ("two",)]
        pool = mock.Mock()
        pool.map.return_value = [("one", "complete"), ("two", "complete")]

        with mock.patch("multiprocessing.Pool", return_value=pool), \
                mock.patch("multiprocessing.util._exit_function"):
            runner.run()

        pool.map.assert_called_once_with(parallel_full_reports.generate_report, runner.variables)
        pool.close.assert_called_once_with()
        pool.join.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
