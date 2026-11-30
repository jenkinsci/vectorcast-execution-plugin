"""Standalone tests for report archive extraction (no VectorCAST runtime needed)."""

import os
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest


SCRIPT_DIR = Path(__file__).resolve().parents[2] / "main" / "resources" / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))

import archive_extract_reports


class ArchiveExtractReportsTests(unittest.TestCase):
    def setUp(self):
        self.previous_directory = Path.cwd()
        self.temporary_directory = tempfile.TemporaryDirectory()
        os.chdir(self.temporary_directory.name)

    def tearDown(self):
        os.chdir(self.previous_directory)
        self.temporary_directory.cleanup()

    def test_extract_restores_archived_management_report(self):
        report = Path("management/Project_metrics_report.html")
        report.parent.mkdir()
        report.write_text("archived report", encoding="utf-8")
        archive_extract_reports.archive()
        report.unlink()

        archive_extract_reports.extract()

        self.assertEqual("archived report", report.read_text(encoding="utf-8"))

    def test_extract_skips_legacy_coverage_and_preserves_current_cobertura(self):
        old_report = Path("xml_data/coverage_results_Project.xml")
        cobertura_report = Path(
            "xml_data/cobertura/coverage_results_Project.xml")
        cobertura_report.parent.mkdir(parents=True)
        old_report.parent.mkdir(exist_ok=True)
        old_report.write_text("legacy VCC report", encoding="utf-8")
        cobertura_report.write_text("archived Cobertura", encoding="utf-8")
        with tarfile.open(archive_extract_reports.archive_name, "w") as archive:
            archive.add(old_report, arcname=old_report.as_posix())
            archive.add(cobertura_report, arcname=cobertura_report.as_posix())

        old_report.unlink()
        cobertura_report.write_text("current Cobertura", encoding="utf-8")

        archive_extract_reports.extract()

        self.assertFalse(old_report.exists())
        self.assertEqual("current Cobertura",
                         cobertura_report.read_text(encoding="utf-8"))

    def test_report_files_includes_cobertura_xml_and_dtd(self):
        management_report = Path("management/Project_metrics_report.html")
        management_report.parent.mkdir()
        management_report.touch()
        cobertura = Path("xml_data/cobertura")
        cobertura.mkdir(parents=True)
        for name in ("coverage_results_Project.xml",
                     "coverage-extended-04.dtd"):
            (cobertura / name).touch()

        reports = {name.replace("\\", "/")
                   for name in archive_extract_reports.report_files()}

        self.assertIn("xml_data/cobertura/coverage_results_Project.xml", reports)
        self.assertIn("xml_data/cobertura/coverage-extended-04.dtd", reports)
        self.assertIn("management/Project_metrics_report.html", reports)


if __name__ == "__main__":
    unittest.main()
