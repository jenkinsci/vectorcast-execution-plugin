"""Tests PC-lint Plus findings serialized for GitLab Code Quality."""

from pathlib import Path
import json
import sys
import unittest


SCRIPT_DIR = Path(__file__).resolve().parents[2] / "main" / "resources" / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))

import generate_pclp_reports


class GitLabCodeQualityReportTests(unittest.TestCase):
    def test_error_finding_has_gitlab_fields_and_normalized_check_name(self):
        message = generate_pclp_reports.Message(
            "src/unit.c", "12", "error", "E-123", "Bad 'token' [extra details]")

        result = json.loads(generate_pclp_reports.emit_gitlab([message]))[0]

        # Quoted text is omitted from the stable check name by the serializer.
        self.assertEqual("E-123-Bad", result["check_name"])
        self.assertEqual("E-123: Bad 'token' [extra details]", result["description"])
        self.assertEqual("critical", result["severity"])
        self.assertEqual({"path": "src/unit.c", "lines": {"begin": 12}}, result["location"])
        self.assertEqual(32, len(result["fingerprint"]))

    def test_warning_and_note_severity_mapping(self):
        warning = generate_pclp_reports.Message("a.c", "1", "warning", "W1", "warning text")
        note = generate_pclp_reports.Message("a.c", "2", "note", "N1", "note text")

        findings = json.loads(generate_pclp_reports.emit_gitlab([warning, note]))

        self.assertEqual(["minor", "info"], [finding["severity"] for finding in findings])


if __name__ == "__main__":
    unittest.main()
