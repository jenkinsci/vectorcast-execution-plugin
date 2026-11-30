"""Tests the GitLab CI index-report handoff used by generated jobs."""

from pathlib import Path
import os
import sys
import unittest
from unittest import mock


SCRIPT_DIR = Path(__file__).resolve().parents[2] / "main" / "resources" / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))

import create_index_html
import vcast_exec


class GitLabIndexReportTests(unittest.TestCase):
    def test_detects_gitlab_ci_from_environment(self):
        executor = object.__new__(vcast_exec.VectorCASTExecute)
        executor.gitlab = False

        with mock.patch.dict(os.environ, {"GITLAB_CI": "true"}, clear=True):
            executor.detect_ci_tool()

        self.assertEqual(vcast_exec.CITool.GITLAB, executor.ciTool)

    def test_jenkins_detection_takes_precedence_over_gitlab_environment(self):
        executor = object.__new__(vcast_exec.VectorCASTExecute)
        executor.gitlab = False

        with mock.patch.dict(os.environ, {
                "GITLAB_CI": "true",
                "JENKINS_URL": "https://jenkins.example/",
        }, clear=True):
            executor.detect_ci_tool()

        self.assertEqual(vcast_exec.CITool.JENKINS, executor.ciTool)

    def test_index_generation_passes_gitlab_mode_and_manage_project(self):
        executor = object.__new__(vcast_exec.VectorCASTExecute)
        executor.FullMP = "Project.vcm"
        executor.ciTool = vcast_exec.CITool.GITLAB
        executor.xml_data_dir = "xml_data"
        executor.html_base_dir = "html_reports"

        with mock.patch.object(vcast_exec, "checkVectorCASTVersion", return_value=True), \
             mock.patch.object(create_index_html, "create_index_html") as create_index:
            executor.generateIndexHtml()

        create_index.assert_called_once_with("Project.vcm", True)

    def test_unsupported_version_skips_index_generation(self):
        executor = object.__new__(vcast_exec.VectorCASTExecute)
        executor.FullMP = "Project.vcm"
        executor.ciTool = vcast_exec.CITool.GITLAB
        executor.xml_data_dir = "xml_data"
        executor.html_base_dir = "html_reports"

        with mock.patch.object(vcast_exec, "checkVectorCASTVersion", return_value=False), \
             mock.patch.object(create_index_html, "create_index_html") as create_index:
            executor.generateIndexHtml()

        create_index.assert_not_called()


if __name__ == "__main__":
    unittest.main()
