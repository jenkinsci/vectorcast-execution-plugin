"""Tests active-environment filtering in the generated JUnit report path."""

from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest import mock


SCRIPT_DIR = Path(__file__).resolve().parents[2] / "main" / "resources" / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))

import generate_junit
import vcast_exec


class GenerateJUnitEnvironmentFilteringTests(unittest.TestCase):
    @staticmethod
    def environment(name, active):
        return SimpleNamespace(
            is_active=active,
            compiler=SimpleNamespace(name="GNU_C_49"),
            testsuite=SimpleNamespace(name="C_SUITE"),
            name=name,
            build_directory=name,
            level=SimpleNamespace(full_status={"local": {"case": object()},
                                               "imported": {}}))

    def test_disabled_environment_is_not_sent_to_junit_generation(self):
        active = self.environment("ENV_ENABLED", True)
        disabled = self.environment("ENV_DISABLED", False)
        generator = object.__new__(generate_junit.GenerateManageXml)
        generator.api = SimpleNamespace(
            project=SimpleNamespace(tree=SimpleNamespace(
                full_status={"testcase_results": {
                    "total_count": 0,
                    "success_count": 0}})),
            Environment=SimpleNamespace(all=lambda: [active, disabled]),
            close=lambda: None)
        generator.manageProjectName = "Project"
        generator.unit_report_name = "unused.xml"
        generator.encFmt = "utf-8"
        generator.cbtDict = None
        generator.use_archive_extract = False
        generator.verbose = False
        generator.no_full_reports = True
        generator.failed_count = 0
        generator.passed_count = 0
        generator.generate_local_results = mock.Mock()

        generator.generate_testresults()

        generator.generate_local_results.assert_called_once_with(active)

    def test_management_reports_are_created_only_for_active_environments(self):
        class FakeCoverApi:
            def __init__(self):
                self.report = mock.Mock()

        def report_environment(name, active):
            api = FakeCoverApi()
            env = SimpleNamespace(
                is_active=active,
                compiler=SimpleNamespace(name="GNU_C_49"),
                testsuite=SimpleNamespace(name="C_SUITE"),
                name=name,
                level=SimpleNamespace(name="GNU_C_49/C_SUITE"),
                api=api)
            return env, api

        enabled, enabled_api = report_environment("ENV_ENABLED", True)
        disabled, disabled_api = report_environment("ENV_DISABLED", False)
        environments = [enabled, disabled]

        class FakeProjectApi:
            Environment = SimpleNamespace(all=lambda: environments)

            def __init__(self, _project):
                pass

            def __enter__(self):
                return self

            def __exit__(self, _type, _value, _traceback):
                return False

        executor = object.__new__(vcast_exec.VectorCASTExecute)
        executor.FullMP = "Project.vcm"
        executor.needIndexHtml = False

        with mock.patch("vector.apps.DataAPI.vcproject_api.VCProjectApi", FakeProjectApi), \
                mock.patch("vector.apps.DataAPI.cover_api.CoverApi", FakeCoverApi):
            executor.reportCreate("MANAGEMENT_REPORT", "Management")

        enabled_api.report.assert_called_once()
        disabled_api.report.assert_not_called()
        self.assertTrue(executor.needIndexHtml)


if __name__ == "__main__":
    unittest.main()
