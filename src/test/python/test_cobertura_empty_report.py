"""Tests that Cobertura output is omitted when there is no coverage data."""

import os
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
from xml.etree import ElementTree as ET


SCRIPT_DIR = Path(__file__).resolve().parents[2] / "main" / "resources" / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))

import cobertura


class CoberturaEmptyReportTests(unittest.TestCase):
    def setUp(self):
        self.previous_directory = Path.cwd()
        self.temporary_directory = tempfile.TemporaryDirectory()
        os.chdir(self.temporary_directory.name)

    def tearDown(self):
        os.chdir(self.previous_directory)
        self.temporary_directory.cleanup()

    def test_no_coverage_data_removes_stale_xml_instead_of_writing_empty_report(self):
        report = Path("xml_data/cobertura/coverage_results_Project.xml")
        report.parent.mkdir(parents=True)
        report.write_text("stale coverage", encoding="utf-8")

        with mock.patch.object(cobertura, "runCoverageResultsMP", return_value=(
                0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
                -1.0, -1.0, -1.0, -1.0, -1.0, -1.0, 0)):
            cobertura.generateCoverageResults("Project.vcm")

        self.assertFalse(report.exists())

    def test_extended_report_contains_function_call_and_mcdc_metrics(self):
        vectorcast_dir = Path(self.temporary_directory.name) / "VectorCAST"
        (vectorcast_dir / "DATA").mkdir(parents=True)
        (vectorcast_dir / "DATA" / "tool_version.txt").write_text(
            "26.0", encoding="utf-8")
        observed = {}

        def write_fixture_metrics(packages, project, **options):
            cobertura.etree.SubElement(packages, "package", name="fixture")
            observed.update(options)
            return (10, 5, 8, 4, 3, 1, 2, 1, 2, 1, 4, 2,
                    1 / 3, 0.5, 0.5, 0.5, 0.5, 0.5, 10)

        with mock.patch.dict(os.environ, {"VECTORCAST_DIR": str(vectorcast_dir)}), \
                mock.patch.object(cobertura, "runCoverageResultsMP",
                                  side_effect=write_fixture_metrics):
            cobertura.generateCoverageResults("Project.vcm", extended=True)

        report = Path("xml_data/cobertura/coverage_results_Project.xml")
        root = ET.parse(str(report)).getroot()
        self.assertTrue(observed["extended"])
        self.assertEqual("26.0", root.get("version").replace("VectorCAST ", ""))
        self.assertEqual("0.5", root.get("function-coverage-rate"))
        self.assertEqual("0.5", root.get("functioncall-coverage-rate"))
        self.assertEqual("0.5", root.get("mcdcpair-coverage-rate"))

    def test_standard_report_omits_extended_metric_attributes(self):
        vectorcast_dir = Path(self.temporary_directory.name) / "VectorCAST"
        (vectorcast_dir / "DATA").mkdir(parents=True)
        (vectorcast_dir / "DATA" / "tool_version.txt").write_text(
            "26.0", encoding="utf-8")

        def write_fixture_metrics(packages, project, **_options):
            cobertura.etree.SubElement(packages, "package", name="fixture")
            return (10, 5, 8, 4, 3, 1, 2, 1, 2, 1, 4, 2,
                    1 / 3, 0.5, 0.5, 0.5, 0.5, 0.5, 10)

        with mock.patch.dict(os.environ, {"VECTORCAST_DIR": str(vectorcast_dir)}), \
                mock.patch.object(cobertura, "runCoverageResultsMP",
                                  side_effect=write_fixture_metrics):
            cobertura.generateCoverageResults("Project.vcm", extended=False)

        root = ET.parse("xml_data/cobertura/coverage_results_Project.xml").getroot()
        self.assertIsNone(root.get("function-coverage-rate"))
        self.assertIsNone(root.get("functioncall-coverage-rate"))
        self.assertIsNone(root.get("mcdcpair-coverage-rate"))

    def test_missing_selected_metric_warns_and_reports_available_coverage(self):
        vectorcast_dir = Path(self.temporary_directory.name) / "VectorCAST"
        (vectorcast_dir / "DATA").mkdir(parents=True)
        (vectorcast_dir / "DATA" / "tool_version.txt").write_text(
            "26.0", encoding="utf-8")

        def write_branch_only_metrics(packages, project, **_options):
            cobertura.etree.SubElement(packages, "package", name="fixture")
            return (0, 0, 6, 6, 8, 8, 4, 4, 0, 0, 0, 0,
                    1.0, -1.0, 1.0, 1.0, -1.0, -1.0, 6)

        output = StringIO()
        with mock.patch.dict(os.environ, {"VECTORCAST_DIR": str(vectorcast_dir)}), \
                mock.patch.object(cobertura, "runCoverageResultsMP",
                                  side_effect=write_branch_only_metrics), \
                redirect_stdout(output):
            cobertura.generateCoverageResults(
                "Project.vcm", extended=True, covToDisplay="statement")

        self.assertIn(
            "[WARNING] No statement coverage in project; available metrics: "
            "branch coverage, function coverage. Reporting branch coverage instead.",
            output.getvalue(),
        )
        self.assertIn("coverage: 100.00% of branches", output.getvalue())
        root = ET.parse("xml_data/cobertura/coverage_results_Project.xml").getroot()
        self.assertEqual("1.0", root.get("branch-rate"))
        self.assertEqual("1.0", root.get("line-rate"))
        self.assertIsNone(root.get("statement-rate"))


if __name__ == "__main__":
    unittest.main()
