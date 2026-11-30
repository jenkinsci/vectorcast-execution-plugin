"""Tests environment setup performed by the packaged vcast_exec script."""

import os
from pathlib import Path
import sys
import tempfile
import unittest


SCRIPT_DIR = Path(__file__).resolve().parents[2] / "main" / "resources" / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))

import vcast_exec


class VcastExecEnvironmentTests(unittest.TestCase):
    def test_manage_project_directory_is_absolute_path_without_vcm_extension(self):
        previous = os.environ.get("VCAST_MANAGE_PROJECT_DIRECTORY")
        try:
            with tempfile.TemporaryDirectory(prefix="project.v2-") as directory:
                project = Path(directory) / "ManageProject.vcm"
                expected = str(project.with_suffix(""))

                result = vcast_exec.set_manage_project_directory(str(project))

                self.assertEqual(expected, result)
                self.assertEqual(expected, os.environ["VCAST_MANAGE_PROJECT_DIRECTORY"])
        finally:
            if previous is None:
                os.environ.pop("VCAST_MANAGE_PROJECT_DIRECTORY", None)
            else:
                os.environ["VCAST_MANAGE_PROJECT_DIRECTORY"] = previous
