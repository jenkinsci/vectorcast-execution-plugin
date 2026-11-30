"""Tests for the VectorCAST Jenkins job-discovery script."""

import os
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest import mock


SCRIPT_DIR = Path(__file__).resolve().parents[2] / "main" / "resources" / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))

# getjobs.py builds the fallback Manage executable path at import time. These
# tests exercise its DataAPI-facing formatting and need no installed product.
os.environ.setdefault("VECTORCAST_DIR", "/unused/vectorcast")
import getjobs


class GetJobsTests(unittest.TestCase):
    def setUp(self):
        self.cover_type = object()
        self.environment_type_patch = mock.patch.object(
            getjobs,
            "EnvironmentType",
            SimpleNamespace(COVER=self.cover_type),
            create=True)
        self.environment_type_patch.start()
        self.addCleanup(self.environment_type_patch.stop)

    @staticmethod
    def environment(name, active=True, env_type=None, system_tests=False):
        return SimpleNamespace(
            is_active=active,
            system_tests=system_tests,
            definition=SimpleNamespace(env_type=env_type),
            compiler=SimpleNamespace(name="GNU_C_49"),
            testsuite=SimpleNamespace(name="C_SUITE"),
            name=name)

    @staticmethod
    def api(environments):
        return SimpleNamespace(
            Environment=SimpleNamespace(all=lambda: environments),
            vcm_file="Project.vcm")

    def test_cover_environment_is_reported_as_system_test(self):
        env = self.environment("ENV_COVER", env_type=self.cover_type)

        output = getjobs.printEnvInfoDataAPI(
            self.api([env]), printData=False, printEnvType=True)

        self.assertEqual("ST: GNU_C_49 C_SUITE ENV_COVER\n", output)

    def test_unit_environment_is_reported_as_unit_test(self):
        env = self.environment("ENV_UNIT", env_type="UNIT")

        output = getjobs.printEnvInfoDataAPI(
            self.api([env]), printData=False, printEnvType=True)

        self.assertEqual("UT: GNU_C_49 C_SUITE ENV_UNIT\n", output)

    def test_disabled_environment_is_omitted(self):
        enabled = self.environment("ENV_ENABLED", env_type="UNIT")
        disabled = self.environment("ENV_DISABLED", active=False, env_type="UNIT")

        output = getjobs.printEnvInfoDataAPI(
            self.api([enabled, disabled]), printData=False, printEnvType=True)

        self.assertIn("ENV_ENABLED", output)
        self.assertNotIn("ENV_DISABLED", output)

    def test_system_test_flag_marks_environment_as_system_test(self):
        env = self.environment("ENV_SYSTEM", env_type="UNIT", system_tests=True)

        output = getjobs.printEnvInfoDataAPI(
            self.api([env]), printData=False, printEnvType=True)

        self.assertTrue(output.startswith("ST: "))


if __name__ == "__main__":
    unittest.main()
