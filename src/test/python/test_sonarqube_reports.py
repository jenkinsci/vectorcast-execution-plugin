"""Tests the SonarQube report handoff and generated CppUnit XML summary."""

from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
from xml.etree import ElementTree as ET


SCRIPT_DIR = Path(__file__).resolve().parents[2] / "main" / "resources" / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))

import generate_sonarqube_testresults
import vcast_exec


class SonarQubeReportTests(unittest.TestCase):
    def test_supported_vectorcast_delegates_project_and_output_directory(self):
        executor = object.__new__(vcast_exec.VectorCASTExecute)
        executor.FullMP = "Project.vcm"
        executor.xml_data_dir = "xml_data"

        with mock.patch.object(vcast_exec, "checkVectorCASTVersion", return_value=True), \
                mock.patch.object(generate_sonarqube_testresults, "run") as generate:
            executor.runSonarQubeMetrics()

        generate.assert_called_once_with("Project.vcm", "xml_data")

    def test_unsupported_vectorcast_does_not_generate_report(self):
        executor = object.__new__(vcast_exec.VectorCASTExecute)
        executor.FullMP = "Project.vcm"
        executor.xml_data_dir = "xml_data"

        with mock.patch.object(vcast_exec, "checkVectorCASTVersion", return_value=False), \
                mock.patch.object(generate_sonarqube_testresults, "run") as generate:
            executor.runSonarQubeMetrics()

        generate.assert_not_called()

    def test_cppunit_summary_contains_pass_fail_and_count_totals(self):
        generator = object.__new__(generate_sonarqube_testresults.GenerateManageXml)
        generator.failDict = {
            "suite.failed": "<FailedTest id=\"2\"><Name>suite.failed</Name></FailedTest>"
        }
        generator.passDict = {
            "suite.passed": "<Test id=\"1\"><Name>suite.passed</Name></Test>"
        }
        generator.passed_count = 1
        generator.failed_count = 1
        generator.error_count = 0
        generator.unit_report_name = None
        generator.encFmt = "utf-8"

        with tempfile.TemporaryDirectory() as directory:
            generator.unit_report_name = str(Path(directory) / "sonarqube.xml")
            generator.write_cppunit_data()
            root = ET.parse(generator.unit_report_name).getroot()

        self.assertEqual("TestRun", root.tag)
        self.assertEqual("suite.passed", root.findtext("SuccessfulTests/Test/Name"))
        self.assertEqual("suite.failed", root.findtext("FailedTests/FailedTest/Name"))
        self.assertEqual("2", root.findtext("Statistics/Tests"))
        self.assertEqual("1", root.findtext("Statistics/FailuresTotal"))
        self.assertEqual("1", root.findtext("Statistics/Failures"))
        self.assertEqual("0", root.findtext("Statistics/Errors"))


if __name__ == "__main__":
    unittest.main()
