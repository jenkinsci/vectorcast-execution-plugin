"""Opt-in integration checks for DataAPI-backed Cobertura and index reports.

Set VECTORCAST_TEST_MANAGE_PROJECT to a built Manage project with active
coverage data, then run this module with VectorCAST's vpython interpreter.
The test writes its report into a temporary directory and does not modify the
Manage project.
"""

import importlib.util
import os
from pathlib import Path
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET


SCRIPT_DIR = Path(__file__).resolve().parents[3] / "main" / "resources" / "scripts"
PROJECT_PATH = os.environ.get("VECTORCAST_TEST_MANAGE_PROJECT")
BRANCH_ONLY_PROJECT_PATH = os.environ.get("VECTORCAST_TEST_BRANCH_ONLY_PROJECT")
MCDC_PROJECT_PATH = os.environ.get("VECTORCAST_TEST_MCDC_PROJECT")
MIXED_COVERAGE_PROJECT_PATH = os.environ.get("VECTORCAST_TEST_MIXED_COVERAGE_PROJECT")


def parse_covered_total(value):
    match = re.search(r"\(\s*(\d+)\s*/\s*(\d+)\s*\)", value)
    if not match:
        raise AssertionError("Expected a covered/total count in {!r}".format(value))
    return tuple(map(int, match.groups()))


def generate_coverage_report(project, create_index=False):
    sys.path.insert(0, str(SCRIPT_DIR))
    spec = importlib.util.spec_from_file_location(
        "generate_results_for_dataapi_test", SCRIPT_DIR / "generate-results.py")
    generate_results = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(generate_results)

    previous_directory = Path.cwd()
    previous_project_directory = os.environ.get("VCAST_MANAGE_PROJECT_DIRECTORY")
    with tempfile.TemporaryDirectory(prefix="vcast-dataapi-cobertura-") as directory:
        try:
            os.chdir(directory)
            os.environ["VCAST_MANAGE_PROJECT_DIRECTORY"] = str(project.with_suffix(""))
            generate_results.cobertura.generateCoverageResults(
                str(project), xml_data_dir="xml_data", extended=True)

            report = Path("xml_data/cobertura") / (
                "coverage_results_" + project.stem + ".xml")
            if not report.is_file():
                raise AssertionError("DataAPI did not produce the Cobertura report")
            root = ET.parse(report).getroot()

            index_report = None
            if create_index:
                import create_index_html
                create_index_html.create_index_html(str(project), output_dir=directory)
                index = Path(directory) / "index.html"
                index_report = (index.is_file(), index.stat().st_size if index.is_file() else 0)

            return root, index_report
        finally:
            os.chdir(previous_directory)
            if previous_project_directory is None:
                os.environ.pop("VCAST_MANAGE_PROJECT_DIRECTORY", None)
            else:
                os.environ["VCAST_MANAGE_PROJECT_DIRECTORY"] = previous_project_directory


@unittest.skipUnless(
    PROJECT_PATH,
    "Set VECTORCAST_TEST_MANAGE_PROJECT to run the DataAPI integration check",
)
class DataApiCoberturaIntegrationTests(unittest.TestCase):
    def test_manage_project_generates_extended_cobertura_from_dataapi(self):
        project = Path(PROJECT_PATH).resolve()
        self.assertTrue(project.is_file(), "The configured Manage project must exist")
        root, index = generate_coverage_report(project, create_index=True)
        self.assertEqual("coverage", root.tag)
        packages = root.findall("./packages/package")
        self.assertTrue(packages, "The configured project must contain coverage data")
        self.assertIn("version", root.attrib)
        self.assertTrue(root.attrib["version"].startswith("VectorCAST "))

        # The four tests cover both outcomes of each function's condition, so
        # all 8 statements, 8 branches, 4 functions, and 12 reportable lines
        # are covered. Cobertura exposes statement totals as a rate, while
        # line, branch, and function totals can be counted from XML elements.
        self.assertAlmostEqual(8 / 8, float(root.attrib["statement-rate"]))
        self.assertAlmostEqual(8 / 8, float(root.attrib["branch-rate"]))
        self.assertAlmostEqual(12 / 12, float(root.attrib["line-rate"]))
        self.assertAlmostEqual(4 / 4,
                               float(root.attrib["function-coverage-rate"]))

        lines = root.findall("./packages/package/classes/class/lines/line")
        self.assertEqual((12, 12),
                         (sum(int(line.attrib["hits"]) > 0 for line in lines),
                          len(lines)))

        branch_totals = [
            parse_covered_total(line.attrib["condition-coverage"])
            for line in lines if "condition-coverage" in line.attrib
        ]
        self.assertEqual((8, 8),
                         (sum(covered for covered, _ in branch_totals),
                          sum(total for _, total in branch_totals)))

        functions = root.findall("./packages/package/classes/class/methods/method")
        function_counts = [
            parse_covered_total(function.attrib["function-coverage"])
            for function in functions if "function-coverage" in function.attrib
        ]
        self.assertEqual((4, 4),
                         (sum(covered for covered, _ in function_counts),
                          sum(total for _, total in function_counts)))
        self.assertIsNotNone(index, "DataAPI ReportBuilder should create the report index")
        self.assertTrue(index[0])
        self.assertGreater(index[1], 0)


@unittest.skipUnless(
    BRANCH_ONLY_PROJECT_PATH,
    "Set VECTORCAST_TEST_BRANCH_ONLY_PROJECT to run the branch-only check",
)
class BranchOnlyCoberturaIntegrationTests(unittest.TestCase):
    def test_branch_only_does_not_emit_statement_coverage_or_inflate_branches(self):
        project = Path(BRANCH_ONLY_PROJECT_PATH).resolve()
        self.assertTrue(project.is_file(), "The branch-only Manage project must exist")

        root, _ = generate_coverage_report(project)
        self.assertEqual("coverage", root.tag)
        self.assertNotIn("statement-rate", root.attrib)
        self.assertAlmostEqual(1.0, float(root.attrib["branch-rate"]))
        self.assertAlmostEqual(1.0, float(root.attrib["line-rate"]))
        self.assertAlmostEqual(1.0, float(root.attrib["function-coverage-rate"]))

        lines = root.findall("./packages/package/classes/class/lines/line")
        self.assertEqual(6, len(lines))
        branch_totals = [
            parse_covered_total(line.attrib["condition-coverage"])
            for line in lines if "condition-coverage" in line.attrib
        ]
        self.assertEqual((8, 8),
                         (sum(covered for covered, _ in branch_totals),
                          sum(total for _, total in branch_totals)))


@unittest.skipUnless(
    MCDC_PROJECT_PATH,
    "Set VECTORCAST_TEST_MCDC_PROJECT to run the MC/DC check",
)
class McdcCoberturaIntegrationTests(unittest.TestCase):
    def test_mcdc_pairs_are_reported_separately_from_branches(self):
        project = Path(MCDC_PROJECT_PATH).resolve()
        self.assertTrue(project.is_file(), "The MC/DC Manage project must exist")

        root, _ = generate_coverage_report(project)
        self.assertEqual("coverage", root.tag)
        self.assertAlmostEqual(1.0, float(root.attrib["statement-rate"]))
        self.assertAlmostEqual(1.0, float(root.attrib["branch-rate"]))
        self.assertAlmostEqual(1.0, float(root.attrib["mcdcpair-coverage-rate"]))
        self.assertAlmostEqual(1.0, float(root.attrib["function-coverage-rate"]))

        packages = root.findall("./packages/package")
        self.assertEqual(1, len(packages))
        self.assertEqual((2, 2),
                         parse_covered_total(packages[0].attrib["mcdcpair-coverage"]))

        lines = root.findall("./packages/package/classes/class/lines/line")
        self.assertEqual(4, len(lines))
        branch_totals = [
            parse_covered_total(line.attrib["condition-coverage"])
            for line in lines if "condition-coverage" in line.attrib
        ]
        self.assertEqual((7, 7),
                         (sum(covered for covered, _ in branch_totals),
                          sum(total for _, total in branch_totals)))
        pair_totals = [
            parse_covered_total(line.attrib["mcdcpair-coverage"])
            for line in lines if "mcdcpair-coverage" in line.attrib
        ]
        self.assertEqual((2, 2),
                         (sum(covered for covered, _ in pair_totals),
                          sum(total for _, total in pair_totals)))


@unittest.skipUnless(
    MIXED_COVERAGE_PROJECT_PATH,
    "Set VECTORCAST_TEST_MIXED_COVERAGE_PROJECT to run the mixed coverage check",
)
class MixedCoverageCoberturaIntegrationTests(unittest.TestCase):
    def test_branch_only_and_mcdc_sources_keep_metrics_separate(self):
        project = Path(MIXED_COVERAGE_PROJECT_PATH).resolve()
        self.assertTrue(project.is_file(), "The mixed-coverage Manage project must exist")

        root, _ = generate_coverage_report(project)
        self.assertAlmostEqual(1.0, float(root.attrib["statement-rate"]))
        self.assertAlmostEqual(1.0, float(root.attrib["branch-rate"]))
        self.assertAlmostEqual(1.0, float(root.attrib["mcdcpair-coverage-rate"]))

        lines = root.findall("./packages/package/classes/class/lines/line")
        branch_totals = [
            parse_covered_total(line.attrib["condition-coverage"])
            for line in lines if "condition-coverage" in line.attrib
        ]
        self.assertEqual((15, 15),
                         (sum(covered for covered, _ in branch_totals),
                          sum(total for _, total in branch_totals)))

        pair_totals = [
            parse_covered_total(line.attrib["mcdcpair-coverage"])
            for line in lines if "mcdcpair-coverage" in line.attrib
        ]
        self.assertEqual((2, 2),
                         (sum(covered for covered, _ in pair_totals),
                          sum(total for _, total in pair_totals)))


if __name__ == "__main__":
    unittest.main()
