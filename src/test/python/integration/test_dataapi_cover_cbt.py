"""Opt-in system-test CBT integration check for a Manage Cover environment.

Run with VectorCAST's vpython after setting VECTORCAST_DIR and
VECTORCAST_TEST_RUN_COVER_CBT=1. The project is created in a temporary
directory and removed when the test passes. Failed projects are preserved for
diagnosis.
"""

import atexit
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

try:
    from .test_dataapi_cobertura import generate_coverage_report
    from .manage_command import build_execute_command
except ImportError:
    # Also support unittest discovery with this directory as the start directory.
    from test_dataapi_cobertura import generate_coverage_report
    from manage_command import build_execute_command


RESOURCE_DIR = Path(__file__).resolve().parents[3] / "test" / "resources" / "dataapi"
REPO_ROOT = Path(__file__).resolve().parents[4]
INTEGRATION_WORK_DIR = REPO_ROOT / "target" / "integration-work"
RUN_COVER_CBT = os.environ.get("VECTORCAST_TEST_RUN_COVER_CBT") == "1"
VECTORCAST_DIR = os.environ.get("VECTORCAST_DIR")


def vectorcast_tool(tool_name):
    if not VECTORCAST_DIR:
        raise RuntimeError("VECTORCAST_DIR is required for this integration test")
    suffix = ".exe" if os.name == "nt" else ""
    tool = Path(VECTORCAST_DIR) / (tool_name + suffix)
    if not tool.is_file():
        raise RuntimeError("VectorCAST tool does not exist: {}".format(tool))
    return str(tool)


def run_tool(command, working_directory, environment):
    result = subprocess.run(
        command,
        cwd=str(working_directory),
        env=environment,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        universal_newlines=True,
    )
    if result.returncode:
        raise AssertionError(
            "Command failed ({}): {}\n{}".format(
                result.returncode, " ".join(command), result.stdout))


def configure_system_tests(
        project_directory, test_names, executable_name="c_executable", make_names=None,
        environment_name="ENV_COVER"):
    """Update only the user configuration assignments in Manage's generated file."""
    script = project_directory / "python" / (environment_name + "_system_tests.py")
    if not script.is_file():
        raise AssertionError("Manage did not create {}".format(script))

    make_names = make_names or ("make_post.bat", "make_post.sh")
    make_command = make_names[0] if os.name == "nt" else "bash " + make_names[1]
    replacements = {
        "locationWhereWeRunMake": "r'.'",
        "topLevelMakeCommand": "'{}'".format(make_command),
        "masterListOfTestCases": "[{}]".format(
            ", ".join("TestCase('{}')".format(name) for name in test_names)),
        "locationWhereWeRunTests": "r'.'",
        "nameOfCoverageDataFile": "'TESTINSS.DAT'",
        "nameOfTestExecutable": "'{}'".format(executable_name),
    }
    contents = script.read_text(encoding="utf-8")
    for member, value in replacements.items():
        pattern = re.compile(r"^(\s*self\.{0}\s*=\s*).*$".format(member), re.MULTILINE)
        contents, count = pattern.subn(lambda match: match.group(1) + value, contents)
        if count != 1:
            raise AssertionError(
                "Expected one generated assignment for {}, found {}".format(member, count))
    script.write_text(contents, encoding="utf-8")


@unittest.skipUnless(
    RUN_COVER_CBT and VECTORCAST_DIR,
    "Set VECTORCAST_TEST_RUN_COVER_CBT=1 and VECTORCAST_DIR to run Cover CBT",
)
class CoverCbtDataApiIntegrationTests(unittest.TestCase):
    def test_adding_system_test_cases_increases_cover_statement_coverage(self):
        self.run_cover_cbt(
            "statement",
            "STATEMENT",
            ["positive"],
            ["negative", "zero", "positive-zero", "negative-zero", "zero-nonzero",
             "both-positive", "x-negative", "y-negative"],
        )

    def test_adding_system_test_cases_increases_branch_only_coverage(self):
        self.run_cover_cbt(
            "branch",
            "BRANCH",
            ["positive"],
            ["negative", "zero", "positive-zero", "negative-zero", "zero-nonzero",
             "both-positive", "x-negative", "y-negative"],
            expected_metrics=("branch",),
        )

    def test_adding_system_test_cases_increases_mcdc_coverage(self):
        self.run_cover_cbt(
            "mcdc",
            "STATEMENT+MC/DC",
            ["positive", "both-positive"],
            ["x-negative", "y-negative", "negative", "zero", "positive-zero",
             "negative-zero", "zero-nonzero"],
            expected_metrics=("mcdc",),
        )

    def test_adding_system_test_cases_increases_mixed_branch_and_mcdc_coverage(self):
        self.run_cover_cbt(
            "mixed",
            "BRANCH",
            ["positive", "both-positive"],
            ["negative", "zero", "positive-zero", "negative-zero", "zero-nonzero",
             "x-negative", "y-negative"],
            source_instrumentation=[("sign_checks.c", "STATEMENT+MC/DC")],
            expected_metrics=("branch", "mcdc"),
        )

    def test_cpp_coverage_matrix(self):
        scenarios = (
            ("cpp-statement", "STATEMENT", ["positive"], [
                "negative", "zero", "positive-zero", "negative-zero", "zero-nonzero",
                "both-positive", "x-negative", "y-negative"], (), ("statement",)),
            ("cpp-branch", "BRANCH", ["positive"], [
                "negative", "zero", "positive-zero", "negative-zero", "zero-nonzero",
                "both-positive", "x-negative", "y-negative"], (), ("branch",)),
            ("cpp-mcdc", "STATEMENT+MC/DC", ["positive", "both-positive"], [
                "x-negative", "y-negative", "negative", "zero", "positive-zero",
                "negative-zero", "zero-nonzero"], (), ("mcdc",)),
            ("cpp-mixed", "BRANCH", ["positive", "both-positive"], [
                "negative", "zero", "positive-zero", "negative-zero", "zero-nonzero",
                "x-negative", "y-negative"],
             (("sign_checks.c", "STATEMENT+MC/DC"),), ("branch", "mcdc")),
        )
        for scenario, instrumentation, baseline, added, overrides, metrics in scenarios:
            with self.subTest(coverage=scenario):
                self.run_cover_cbt(
                    scenario, instrumentation, baseline, added,
                    source_instrumentation=overrides,
                    expected_metrics=metrics,
                    language="cpp",
                )

    def test_c_cpp_ada_share_a_cover_environment_without_sfp(self):
        """Verify one Cover environment reports all three languages without SFP."""
        self.run_multilanguage_cover_cbt(source_file_perspective=False)

    def test_c_cpp_ada_share_a_cover_environment_with_sfp(self):
        """Verify Ada metrics are omitted in source-file-perspective mode."""
        self.run_multilanguage_cover_cbt(source_file_perspective=True)

    def run_multilanguage_cover_cbt(self, source_file_perspective):
        vectorcast_dir = Path(VECTORCAST_DIR).resolve()
        manage = vectorcast_tool("manage")
        clicast = vectorcast_tool("clicast")
        INTEGRATION_WORK_DIR.mkdir(parents=True, exist_ok=True)
        working_directory = Path(tempfile.mkdtemp(
            prefix="vcast-cover-cpp-ada-c-", dir=str(INTEGRATION_WORK_DIR)))
        source_names = (
            "main.c", "sign_checks.c", "zero_check.c",
            "main.cpp", "sign_checks.cpp", "zero_check.cpp",
            "sign_checks.ads", "sign_checks.adb", "zero_check.ads", "zero_check.adb",
            "ada_executable.adb", "make_post_multilang.bat", "make_post_multilang.sh",
            "system_test_runner.bat", "system_test_runner.sh",
        )
        baseline_tests = [
            "c-positive", "c-both-positive",
            "cpp-positive", "cpp-both-positive",
            "ada-positive", "ada-both-positive",
        ]
        added_tests = [
            prefix + suffix
            for prefix in ("c-", "cpp-", "ada-")
            for suffix in (
                "negative", "zero", "positive-zero", "negative-zero", "zero-nonzero",
                "x-negative", "y-negative",
            )
        ]
        build_script = "make_post_multilang.bat" if os.name == "nt" else "make_post_multilang.sh"
        runner = "system_test_runner.bat" if os.name == "nt" else "system_test_runner"
        try:
            for filename in source_names:
                shutil.copy2(RESOURCE_DIR / filename, working_directory / filename)
            for source_name, distinct_name in (
                    ("sign_checks.c", "c_sign_checks.c"),
                    ("zero_check.c", "c_zero_check.c"),
                    ("sign_checks.cpp", "cpp_sign_checks.cpp"),
                    ("zero_check.cpp", "cpp_zero_check.cpp")):
                shutil.copy2(working_directory / source_name,
                             working_directory / distinct_name)

            environment = os.environ.copy()
            environment["VECTORCAST_DIR"] = str(vectorcast_dir)
            mingw_bin = vectorcast_dir / "MinGW" / "bin"
            path_entries = [str(mingw_bin), str(vectorcast_dir)]
            environment["PATH"] = os.pathsep.join(path_entries + [environment.get("PATH", "")])

            setup_commands = [
                [manage, "-p", "Project", "--create"],
                [manage, "-p", "Project", "--level", "GNU_CPP_49/CPP_SUITE", "--create"],
                [clicast, "Cover", "Environment", "Create", "ENV_COVER"],
                [clicast, "TEMplate", "GNU_CPP_49"],
                [clicast, "option", "VCAST_NO_LONG_DOUBLE", "TRUE"],
                [clicast, "-lada", "options", "COMPILATION_SYSTEM", "GNAT"],
                [clicast, "-e", "ENV_COVER", "Cover", "Base_dir", "Add", "ROOT", "."],
            ]
            for filename in (
                    "c_sign_checks.c", "c_zero_check.c",
                    "cpp_sign_checks.cpp", "cpp_zero_check.cpp"):
                setup_commands.append([
                    clicast, "-e", "ENV_COVER", "Cover", "Base_dir", "ALlowlist", "ROOT",
                    filename,
                ])
            for filename in ("sign_checks.adb", "zero_check.adb"):
                setup_commands.append([
                    clicast, "-lada", "-e", "ENV_COVER", "Cover", "Base_dir", "ALlowlist",
                    "ROOT", filename,
                ])
            setup_commands.extend([
                [clicast, "-lada", "-e", "ENV_COVER", "Cover", "Base_dir", "update"],
                [clicast, "-e", "ENV_COVER", "Cover", "Base_dir", "update"],
                [clicast, "-e", "ENV_COVER", "Cover", "Instrument", "STATEMENT+MC/DC"],
                [clicast, "-lada", "-e", "ENV_COVER", "Cover", "Instrument", "STATEMENT+MC/DC"],
                [manage, "-p", "Project", "--import", "ENV_COVER.vcp"],
                [manage, "-p", "Project", "--level", "GNU_CPP_49/CPP_SUITE",
                 "-e", "ENV_COVER", "--add", "ENV_COVER"],
                [manage, "-p", "Project", "--config=VCAST_COVERAGE_FOR_HEADERS=TRUE"],
                [manage, "-p", "Project", "--config=VCAST_COVERAGE_SOURCE_FILE_PERSPECTIVE={}".format(
                    "TRUE" if source_file_perspective else "FALSE")],
                [manage, "-p", "Project", "--level", "GNU_CPP_49/CPP_SUITE/ENV_COVER",
                 "--apply-instrumentation=BUILD"],
            ])
            for command in setup_commands:
                run_tool(command, working_directory, environment)

            project_directory = working_directory / "Project"
            configure_system_tests(
                project_directory, baseline_tests, runner, (build_script, build_script))
            project_file = working_directory / "Project.vcm"
            run_tool(build_execute_command(manage),
                     working_directory, environment)
            report_command = [manage, "-p", "Project", "--create-report", "metrics"]
            run_tool(report_command, working_directory, environment)
            before_report = working_directory / "Project_metrics_report.html"
            metric_extensions = ((".c", ".cpp") if source_file_perspective else
                                 (".c", ".cpp", ".adb"))
            before = {
                extension: self.metrics_counts_by_extension(before_report, extension)
                for extension in metric_extensions
            }
            if source_file_perspective:
                self.assertEqual({}, self.metrics_counts_by_extension(before_report, ".adb"),
                                 "Ada metrics are not available in SFP mode")
            self.assert_ada_system_tests_passed(working_directory, baseline_tests)
            self.assert_ada_source_was_instrumented(working_directory)
            shutil.copy2(before_report, working_directory / "build1_metrics_report.html")

            source_edits = (
                ("c_sign_checks.c", b"if (value > 0)", b"if (value >= 1)"),
                ("cpp_sign_checks.cpp", b"if (value > 0)", b"if (value >= 1)"),
            )
            changed_sources = {}
            for filename, old, new in source_edits:
                path = working_directory / filename
                original = path.read_bytes()
                self.assertEqual(1, original.count(old), "Expected one condition in {}".format(filename))
                changed_sources[filename] = original.replace(old, new)
                path.write_bytes(changed_sources[filename])

            configure_system_tests(
                project_directory, baseline_tests + added_tests, runner,
                (build_script, build_script))
            run_tool(
                build_execute_command(manage, incremental=True),
                working_directory, environment)
            incremental_report = working_directory / "Project_manage_incremental_rebuild_report.html"
            self.assertTrue(incremental_report.is_file())
            incremental_contents = incremental_report.read_text(encoding="utf-8")
            self.assertIn("ENV_COVER", incremental_contents)
            self.assertTrue(
                "Incremental Build Succeeded" in incremental_contents or
                "Full Rebuild Succeeded" in incremental_contents,
                "Manage should report whether the incremental request completed")

            run_tool(report_command, working_directory, environment)
            after_report = working_directory / "Project_metrics_report.html"
            after = {
                extension: self.metrics_counts_by_extension(after_report, extension)
                for extension in metric_extensions
            }
            if source_file_perspective:
                self.assertEqual({}, self.metrics_counts_by_extension(after_report, ".adb"),
                                 "Ada metrics are not available in SFP mode")
            shutil.copy2(after_report, working_directory / "build2_metrics_report.html")
            self.assert_ada_system_tests_passed(working_directory, baseline_tests + added_tests)
            self.assert_ada_source_was_instrumented(working_directory)
            for extension in metric_extensions:
                for metric in ("statement", "mcdc"):
                    self.assertIn(metric, before[extension],
                                  "Build 1 {} files have no {} metrics".format(extension, metric))
                    self.assertIn(metric, after[extension],
                                  "Build 2 {} files have no {} metrics".format(extension, metric))
                    self.assertEqual(before[extension][metric][1], after[extension][metric][1],
                                     "{} {} total should not change".format(extension, metric))
                    self.assertGreater(after[extension][metric][0], before[extension][metric][0],
                                       "{} {} coverage should increase".format(extension, metric))

            cobertura, _ = generate_coverage_report(project_file)
            reported_extensions = {
                Path(source.attrib.get("filename", "")).suffix.lower()
                for source in cobertura.findall("./packages/package/classes/class")
            }
            expected_extensions = ({".c", ".cpp"} if source_file_perspective else
                                   {".c", ".cpp", ".adb"})
            self.assertTrue(expected_extensions.issubset(reported_extensions),
                            "DataAPI Cobertura should include {} source classes".format(
                                ", ".join(sorted(expected_extensions))))
            if source_file_perspective:
                self.assertNotIn(".adb", reported_extensions,
                                 "Ada Cobertura metrics require non-SFP mode")
        except Exception:
            print("Preserving mixed-language Cover project at {}".format(working_directory))
            raise
        else:
            if os.environ.get("VECTORCAST_TEST_PRESERVE_COVER_CBT") == "1":
                print("Preserving mixed-language Cover project at {}".format(working_directory))
                return
            try:
                shutil.rmtree(str(working_directory))
            except OSError:
                print("Deferring cleanup of {} until process exit".format(working_directory))
                atexit.register(shutil.rmtree, str(working_directory), ignore_errors=True)

    def metrics_counts_by_extension(self, report, extension):
        """Collect covered/total values from each file TOTALS row in Manage HTML."""
        self.assertTrue(report.is_file(), "Manage should generate its metrics report")
        contents = report.read_text(encoding="utf-8")
        table = next((match.group(0) for match in re.finditer(
            r"<table\b.*?</table>", contents, re.DOTALL)
            if "GRAND TOTALS" in match.group(0)), None)
        self.assertIsNotNone(table, "Metrics report should contain a GRAND TOTALS table")
        rows = re.findall(r"<tr\b[^>]*>(.*?)</tr>", table, re.DOTALL)
        header = next((row for row in rows if "col_metric" in row and
                       re.search(r">\s*(?:Statements|Branches|Pairs)\s*<", row)), None)
        self.assertIsNotNone(header, "Metrics report should label its coverage columns")
        labels = [re.sub(r"<.*?>", "", item).strip().lower() for item in re.findall(
            r"<(?:td|th)\b[^>]*col_metric[^>]*>(.*?)</(?:td|th)>", header, re.DOTALL)]
        counts = {}
        current_file_matches = False
        for row in rows:
            unit_cell = re.search(
                r"<(?:td|th)\b[^>]*col_unit[^>]*>(.*?)</(?:td|th)>", row, re.DOTALL)
            if unit_cell:
                unit_name = re.sub(r"<.*?>", "", unit_cell.group(1)).strip()
                if unit_name and unit_name.upper() != "TOTALS":
                    current_file_matches = unit_name.lower().endswith(extension)
                    continue
                if unit_name.upper() == "TOTALS" and current_file_matches:
                    cells = re.findall(
                        r"<(?:td|th)\b[^>]*col_metric[^>]*>(.*?)</(?:td|th)>",
                        row, re.DOTALL)
                    for label, cell in zip(labels, cells):
                        metric = ("statement" if label.startswith("statement") else
                                  "mcdc" if "pair" in label or "mcdc" in label else
                                  "branch" if label.startswith("branch") else None)
                        value = re.search(r"(\d+)\s*/\s*(\d+)", cell)
                        if metric and value:
                            covered, total = map(int, value.groups())
                            previous = counts.get(metric, (0, 0))
                            counts[metric] = (previous[0] + covered, previous[1] + total)
                    current_file_matches = False
        return counts

    def assert_ada_source_was_instrumented(self, working_directory):
        instrumented_source = working_directory / "ada_instrumented" / "sign_checks.adb"
        self.assertTrue(instrumented_source.is_file(),
                        "The shared Cover build should generate instrumented Ada source")
        self.assertIn("VCAST_COVER_IO", instrumented_source.read_text(encoding="utf-8"),
                      "The Ada source should contain VectorCAST coverage probes")

    def assert_ada_system_tests_passed(self, working_directory, expected_names):
        results_file = working_directory / "ENV_COVER" / "system_test_results.xml"
        self.assertTrue(results_file.is_file(), "The Cover build should record system test results")
        root = ET.parse(str(results_file)).getroot()
        ada_results = {
            result.findtext("name"): result
            for result in root.findall(".//result")
            if result.findtext("name", "").startswith("ada-")
        }
        expected_ada_names = {name for name in expected_names if name.startswith("ada-")}
        self.assertTrue(expected_ada_names.issubset(ada_results),
                        "Ada system tests should be present in the shared Cover results")
        for name in expected_ada_names:
            result = ada_results[name]
            self.assertEqual(result.findtext("total"), result.findtext("passed"),
                             "Ada test {} should pass".format(name))

    def test_ada_coverage_matrix(self):
        selected_scenario = os.environ.get("VECTORCAST_TEST_ADA_CBT_SCENARIO")
        scenarios = (
            ("ada-statement", "STATEMENT", [("positive", 5, 5)], [
                ("negative", -5, 0)], ("statement",), "POSITIVE_VALUE"),
            ("ada-branch", "BRANCH", [("positive", 5, 5)], [
                ("negative", -5, 0)], ("branch",), "POSITIVE_VALUE"),
            ("ada-mcdc", "STATEMENT+MC/DC", [("both-positive", 1, 1, True)], [
                ("x-negative", -1, 1, False), ("y-negative", 1, -1, False)],
             ("mcdc",), "BOTH_POSITIVE"),
            ("ada-mixed", "separate branch and MC/DC environments", [], [],
             ("branch", "mcdc"), ""),
        )
        for scenario, coverage_type, baseline, added, metrics, subprogram in scenarios:
            if selected_scenario and scenario != selected_scenario:
                continue
            with self.subTest(coverage=scenario):
                if scenario == "ada-mixed":
                    self.run_ada_mixed_unit_cbt()
                    continue
                self.run_ada_unit_cbt(
                    scenario, coverage_type, baseline, added, metrics, subprogram)

    def run_ada_unit_cbt(
            self, scenario, coverage_type, baseline_tests, added_tests,
            expected_metrics, subprogram):
        """Run Ada CBT through a native UnitTestApi environment.

        DataAPI UnitTestApi is the supported API for native unit-environment
        coverage. Manage Cover reports Ada system-test metrics when source file
        perspective is disabled.
        """
        from vector.apps.DataAPI.vcproject_api import VCProjectApi

        vectorcast_dir = Path(VECTORCAST_DIR).resolve()
        manage = vectorcast_tool("manage")
        clicast = vectorcast_tool("clicast")
        INTEGRATION_WORK_DIR.mkdir(parents=True, exist_ok=True)
        working_directory = Path(tempfile.mkdtemp(
            prefix="vcast-ada-cbt-{}-".format(scenario),
            dir=str(INTEGRATION_WORK_DIR)))
        environment_name = "ENV_{}".format(scenario.replace("-", "_").upper())
        unit = "SIGN_CHECKS"
        try:
            for filename in ("sign_checks.ads", "sign_checks.adb"):
                shutil.copy2(RESOURCE_DIR / filename, working_directory / filename)

            environment = os.environ.copy()
            environment["VECTORCAST_DIR"] = str(vectorcast_dir)
            mingw_bin = vectorcast_dir / "MinGW" / "bin"
            environment["PATH"] = os.pathsep.join(
                [str(mingw_bin), str(vectorcast_dir), environment.get("PATH", "")])

            env_script = self.write_ada_environment(
                working_directory, environment_name, coverage_type)
            setup_commands = [
                [manage, "-p", "Project", "--create"],
                [manage, "-p", "Project", "--level", "GNAT/ADA_SUITE", "--create"],
                [clicast, "-lada", "options", "COMPILATION_SYSTEM", "GNAT"],
                [str(mingw_bin / ("gcc.exe" if os.name == "nt" else "gcc")),
                 "-c", "sign_checks.adb"],
                [clicast, "-lada", "environment", "build", env_script.name],
            ]
            for command in setup_commands:
                run_tool(command, working_directory, environment)

            baseline_script = working_directory / (environment_name + "_baseline.tst")
            baseline_script.write_text(
                self.ada_test_script(unit, subprogram, baseline_tests), encoding="utf-8")
            run_tool(
                [clicast, "-lada", "-e", environment_name, "TOols", "Script", "Run",
                 baseline_script.name], working_directory, environment)
            run_tool(
                [manage, "-p", "Project", "--import", environment_name + ".vce", "-lada"],
                working_directory, environment)
            run_tool(
                [manage, "-p", "Project", "--level", "GNAT/ADA_SUITE", "--add",
                 environment_name], working_directory, environment)
            run_tool(
                build_execute_command(manage),
                working_directory, environment)
            before = self.ada_project_metrics(VCProjectApi, working_directory, environment_name)

            changed_source = working_directory / "sign_checks.adb"
            original = changed_source.read_bytes()
            if subprogram == "BOTH_POSITIVE":
                old_condition, new_condition = (
                    b"if X > 0 and then Y > 0 then",
                    b"if X >= 1 and then Y > 0 then")
            else:
                old_condition, new_condition = (
                    b"if Value > 0 then", b"if Value >= 1 then")
            self.assertEqual(1, original.count(old_condition))
            changed_source.write_bytes(original.replace(old_condition, new_condition))

            added_script = working_directory / (environment_name + "_added.tst")
            added_script.write_text(
                self.ada_test_script(unit, subprogram, added_tests), encoding="utf-8")
            run_tool(
                [clicast, "-lada", "-e", environment_name, "TOols", "Script", "Run",
                 added_script.name], working_directory, environment)
            run_tool(
                build_execute_command(manage, incremental=True),
                working_directory, environment)
            rebuild_report = working_directory / "Project_manage_incremental_rebuild_report.html"
            self.assertTrue(rebuild_report.is_file(), "Ada CBT should generate an incremental report")
            report_contents = rebuild_report.read_text(encoding="utf-8")
            self.assertIn(environment_name, report_contents)
            self.assertIn("Incremental Build Succeeded", report_contents)
            after = self.ada_project_metrics(VCProjectApi, working_directory, environment_name)

            for metric in expected_metrics:
                self.assertIn(metric, before, "Build 1 Ada DataAPI metrics missing {}".format(metric))
                self.assertIn(metric, after, "Build 2 Ada DataAPI metrics missing {}".format(metric))
                self.assertEqual(before[metric][1], after[metric][1],
                                 "Ada CBT must retain the {} denominator".format(metric))
                self.assertGreater(after[metric][0], before[metric][0],
                                   "Ada CBT should increase {} coverage".format(metric))
        except Exception:
            print("Preserving failed Ada CBT project at {}".format(working_directory))
            raise
        else:
            try:
                shutil.rmtree(str(working_directory))
            except OSError:
                print("Deferring cleanup of {} until process exit".format(working_directory))
                atexit.register(shutil.rmtree, str(working_directory), ignore_errors=True)

    def ada_test_script(self, unit, subprogram, cases):
        """Return VectorCAST .tst data for Ada Boolean/integer test cases."""
        lines = ["TEST.UNIT:{}".format(unit), "TEST.SUBPROGRAM:{}".format(subprogram)]
        for case in cases:
            name = case[0]
            lines.extend(["TEST.NEW", "TEST.NAME:{}".format(name)])
            if len(case) == 4:
                _, x, y, expected = case
                lines.extend([
                    "TEST.VALUE:{}.{}.X:{}".format(unit, subprogram, x),
                    "TEST.VALUE:{}.{}.Y:{}".format(unit, subprogram, y),
                    "TEST.EXPECTED:{}.{}.RETURN:{}".format(unit, subprogram, str(expected).upper()),
                ])
            else:
                _, value, expected = case
                lines.extend([
                    "TEST.VALUE:{}.{}.VALUE:{}".format(unit, subprogram, value),
                    "TEST.EXPECTED:{}.{}.RETURN:{}".format(unit, subprogram, expected),
                ])
            lines.append("TEST.END")
        return "\n".join(lines) + "\n"

    def run_ada_mixed_unit_cbt(self):
        """Combine separate Ada unit environments configured for branch and MC/DC."""
        from vector.apps.DataAPI.vcproject_api import VCProjectApi

        vectorcast_dir = Path(VECTORCAST_DIR).resolve()
        manage = vectorcast_tool("manage")
        clicast = vectorcast_tool("clicast")
        INTEGRATION_WORK_DIR.mkdir(parents=True, exist_ok=True)
        working_directory = Path(tempfile.mkdtemp(
            prefix="vcast-ada-cbt-ada-mixed-", dir=str(INTEGRATION_WORK_DIR)))
        environments = (
            ("ENV_ADA_BRANCH", "BRANCH", "POSITIVE_VALUE",
             [("positive", 5, 5)], [("negative", -5, 0)], "branch"),
            ("ENV_ADA_MCDC", "STATEMENT+MC/DC", "BOTH_POSITIVE",
             [("both-positive", 1, 1, True)],
             [("x-negative", -1, 1, False), ("y-negative", 1, -1, False)], "mcdc"),
        )
        try:
            for filename in ("sign_checks.ads", "sign_checks.adb"):
                shutil.copy2(RESOURCE_DIR / filename, working_directory / filename)
            environment = os.environ.copy()
            environment["VECTORCAST_DIR"] = str(vectorcast_dir)
            mingw_bin = vectorcast_dir / "MinGW" / "bin"
            environment["PATH"] = os.pathsep.join(
                [str(mingw_bin), str(vectorcast_dir), environment.get("PATH", "")])
            setup_commands = [
                [manage, "-p", "Project", "--create"],
                [manage, "-p", "Project", "--level", "GNAT/ADA_SUITE", "--create"],
                [clicast, "-lada", "options", "COMPILATION_SYSTEM", "GNAT"],
                [str(mingw_bin / ("gcc.exe" if os.name == "nt" else "gcc")),
                 "-c", "sign_checks.adb"],
            ]
            for command in setup_commands:
                run_tool(command, working_directory, environment)

            for name, coverage_type, subprogram, baseline, _, _ in environments:
                env_script = self.write_ada_environment(
                    working_directory, name, coverage_type)
                run_tool([clicast, "-lada", "environment", "build", env_script.name],
                         working_directory, environment)
                baseline_script = working_directory / (name + "_baseline.tst")
                baseline_script.write_text(
                    self.ada_test_script("SIGN_CHECKS", subprogram, baseline), encoding="utf-8")
                run_tool([clicast, "-lada", "-e", name, "TOols", "Script", "Run",
                          baseline_script.name], working_directory, environment)
                run_tool([manage, "-p", "Project", "--import", name + ".vce", "-lada"],
                         working_directory, environment)
                run_tool([manage, "-p", "Project", "--level", "GNAT/ADA_SUITE", "--add", name],
                         working_directory, environment)

            run_tool(build_execute_command(manage),
                     working_directory, environment)
            before = {
                metric: self.ada_project_metrics(VCProjectApi, working_directory, name)[metric]
                for name, _, _, _, _, metric in environments
            }

            source = working_directory / "sign_checks.adb"
            original = source.read_bytes()
            changed = original.replace(b"if Value > 0 then", b"if Value >= 1 then")
            changed = changed.replace(
                b"if X > 0 and then Y > 0 then", b"if X >= 1 and then Y > 0 then")
            self.assertNotEqual(original, changed)
            source.write_bytes(changed)

            for name, _, subprogram, _, added, _ in environments:
                added_script = working_directory / (name + "_added.tst")
                added_script.write_text(
                    self.ada_test_script("SIGN_CHECKS", subprogram, added), encoding="utf-8")
                run_tool([clicast, "-lada", "-e", name, "TOols", "Script", "Run",
                          added_script.name], working_directory, environment)
            run_tool(build_execute_command(manage, incremental=True),
                     working_directory, environment)

            rebuild_report = working_directory / "Project_manage_incremental_rebuild_report.html"
            self.assertTrue(rebuild_report.is_file(), "Ada mixed CBT should generate an incremental report")
            report_contents = rebuild_report.read_text(encoding="utf-8")
            for name, _, _, _, _, _ in environments:
                self.assertIn(name, report_contents)
                self.assertIn("Incremental Build Succeeded", report_contents)
            after = {
                metric: self.ada_project_metrics(VCProjectApi, working_directory, name)[metric]
                for name, _, _, _, _, metric in environments
            }
            for metric in ("branch", "mcdc"):
                self.assertEqual(before[metric][1], after[metric][1],
                                 "Mixed Ada CBT must retain the {} denominator".format(metric))
                self.assertGreater(after[metric][0], before[metric][0],
                                   "Mixed Ada CBT should increase {} coverage".format(metric))
        except Exception:
            print("Preserving failed Ada mixed CBT project at {}".format(working_directory))
            raise
        else:
            try:
                shutil.rmtree(str(working_directory))
            except OSError:
                print("Deferring cleanup of {} until process exit".format(working_directory))
                atexit.register(shutil.rmtree, str(working_directory), ignore_errors=True)

    def write_ada_environment(self, working_directory, name, coverage_type):
        """Write an Ada unit environment definition for a specific coverage mode."""
        env_script = working_directory / (name + ".env")
        env_script.write_text(
            "ENVIRO.NEW\n"
            "ENVIRO.NAME: {name}\n"
            "ENVIRO.STUB_BY_FUNCTION: SIGN_CHECKS\n"
            "ENVIRO.WHITE_BOX: NO\n"
            "ENVIRO.NO_RECURSION: FALSE\n"
            "ENVIRO.COVERAGE_TYPE: {coverage}\n"
            "ENVIRO.COMPILER: GNAT\n"
            "ENVIRO.STUB: ALL\n"
            "ENVIRO.PARENT_LIB: .\n"
            "ENVIRO.SEARCH_LIST: .\n"
            "ENVIRO.END\n".format(name=name, coverage=coverage_type),
            encoding="utf-8")
        return env_script

    def ada_project_metrics(self, project_api, working_directory, environment_name):
        """Read native Ada unit coverage counts from documented DataAPI models."""
        project = project_api(str(working_directory / "Project.vcm"))
        try:
            environment = next(
                item for item in project.Environment.all() if item.name == environment_name)
            unit_api = environment.api
            self.assertIsNotNone(unit_api, "Built Ada environment should expose UnitTestApi")
            try:
                counts = {}
                for source in unit_api.SourceFile.all():
                    metrics = source.cover_metrics
                    if not source.name or metrics is None:
                        continue
                    metric_names = {
                        "statement": ("statements", "aggregate_covered_statements"),
                        "branch": ("branches", "aggregate_covered_branches"),
                        "mcdc": ("mcdc_pairs", "aggregate_covered_mcdc_pairs"),
                    }
                    for metric, (total_name, covered_name) in metric_names.items():
                        total = getattr(metrics, total_name)
                        covered = getattr(metrics, covered_name)
                        previous = counts.get(metric, (0, 0))
                        counts[metric] = (previous[0] + covered, previous[1] + total)
                return counts
            finally:
                unit_api.close()
        finally:
            project.close()

    def run_cover_cbt(
            self, scenario, instrumentation, baseline_tests, added_tests,
            source_instrumentation=(), expected_metrics=("statement",), language="c"):
        vectorcast_dir = Path(VECTORCAST_DIR).resolve()
        manage = vectorcast_tool("manage")
        clicast = vectorcast_tool("clicast")
        INTEGRATION_WORK_DIR.mkdir(parents=True, exist_ok=True)
        working_directory = Path(tempfile.mkdtemp(
            prefix="vcast-cover-cbt-{}-".format(scenario),
            dir=str(INTEGRATION_WORK_DIR)))
        try:
            extension = {"c": ".c", "cpp": ".cpp"}[language]
            source_names = ["main" + extension, "sign_checks" + extension,
                            "zero_check" + extension]
            cover_source_names = source_names[1:]
            project_level = "GNU_CPP_49/CPP_SUITE"
            template = "GNU_CPP_49"
            make_names = (["make_post_cpp.bat", "make_post_cpp.sh"]
                          if language == "cpp" else ["make_post.bat", "make_post.sh"])
            executable_name = "cpp_executable" if language == "cpp" else "c_executable"
            for filename in source_names + make_names:
                shutil.copy2(RESOURCE_DIR / filename, working_directory / filename)

            environment = os.environ.copy()
            environment["VECTORCAST_DIR"] = str(vectorcast_dir)
            path_entries = [str(vectorcast_dir)]
            environment["PATH"] = os.pathsep.join(path_entries + [environment.get("PATH", "")])

            # Create a project and C++ level, then create and add the system-test
            # Cover environment using the same commands as the manual setup.
            setup_commands = [
                [manage, "-p", "Project", "--create"],
                [manage, "-p", "Project", "--level", project_level, "--create"],
                [clicast, "Cover", "Environment", "Create", "ENV_COVER"],
            ]
            clicast_prefix = [clicast]
            setup_commands.extend([
                [clicast, "TEMplate", template],
                [clicast, "option", "VCAST_NO_LONG_DOUBLE", "TRUE"],
            ])
            setup_commands.extend([
                clicast_prefix + ["-e", "ENV_COVER", "Cover", "Base_dir", "Add", "ROOT", "."],
                clicast_prefix + ["-e", "ENV_COVER", "Cover", "Base_dir", "ALlowlist", "ROOT", cover_source_names[0]],
                clicast_prefix + ["-e", "ENV_COVER", "Cover", "Base_dir", "ALlowlist", "ROOT", cover_source_names[1]],
                clicast_prefix + ["-e", "ENV_COVER", "Cover", "Base_dir", "update"],
                clicast_prefix + ["-e", "ENV_COVER", "Cover", "Instrument", instrumentation],
            ])
            for source, coverage in source_instrumentation:
                setup_commands.append(clicast_prefix + [
                    "-e", "ENV_COVER", "-u", Path(source).stem + extension,
                    "Cover", "Instrument", coverage,
                ])
            setup_commands.extend([
                [manage, "-p", "Project", "--import", "ENV_COVER.vcp"],
                [manage, "-p", "Project", "--level", project_level, "-e", "ENV_COVER", "--add", "ENV_COVER"],
            ])
            setup_commands.append(
                [manage, "-p", "Project", "--config=VCAST_COVERAGE_FOR_HEADERS=TRUE"])
            setup_commands.append([
                manage, "-p", "Project", "--level",
                project_level + "/ENV_COVER", "--apply-instrumentation=BUILD",
            ])
            for command in setup_commands:
                run_tool(command, working_directory, environment)

            project_directory = working_directory / "Project"
            configure_system_tests(project_directory, baseline_tests, executable_name, make_names)
            project_file = working_directory / "Project.vcm"
            run_tool(
                build_execute_command(manage),
                working_directory, environment)
            self.assert_cover_sources_restored(working_directory, cover_source_names)
            # Snapshot native Manage metrics between builds. Defer DataAPI
            # Cobertura generation until after the incremental build; invoking
            # it between builds made this fixture lose the subsequent results.
            run_tool(
                [manage, "-p", "Project", "--create-report", "metrics"],
                working_directory, environment)
            build1_metrics = working_directory / "Project_metrics_report.html"
            build1_metrics_counts = self.metrics_counts(build1_metrics)
            shutil.copy2(build1_metrics, working_directory / "build1_metrics_report.html")

            changed_sign_checks = self.change_source_for_incremental_build(
                working_directory, cover_source_names[0])
            # The generated system-test configuration dispatches these names
            # through main.c to sign_checks.c and zero_check.c. The source edit
            # should cause Manage to rerun tests affected by positive_value.
            configure_system_tests(
                project_directory, baseline_tests + added_tests, executable_name, make_names)
            run_tool(
                build_execute_command(manage, incremental=True),
                working_directory, environment)
            self.assert_incremental_rebuild_report(
                working_directory, added_tests, cover_source_names[0], project_level)
            self.assert_cover_sources_restored(
                working_directory, cover_source_names,
                {cover_source_names[0]: changed_sign_checks})
            run_tool(
                [manage, "-p", "Project", "--create-report", "metrics"],
                working_directory, environment)
            build2_metrics = working_directory / "Project_metrics_report.html"
            build2_metrics_counts = self.metrics_counts(build2_metrics)
            shutil.copy2(build2_metrics, working_directory / "build2_metrics_report.html")
            build2, _ = generate_coverage_report(project_file)
            build2_lines = build2.findall("./packages/package/classes/class/lines/line")
            self.assertTrue(build2_lines, "Cover report should include allowlisted C sources")
            for metric in expected_metrics:
                self.assertIn(metric, build1_metrics_counts,
                              "Build 1 metrics report is missing {} coverage".format(metric))
                self.assertIn(metric, build2_metrics_counts,
                              "Build 2 metrics report is missing {} coverage".format(metric))
                self.assertEqual(build1_metrics_counts[metric][1],
                                 build2_metrics_counts[metric][1],
                                 "Adding tests should not change the {} denominator".format(metric))
                self.assertGreater(
                    build2_metrics_counts[metric][0], build1_metrics_counts[metric][0],
                    "{} coverage should increase after adding system tests".format(metric))
                self.assertEqual(build2_metrics_counts[metric],
                                 self.metrics_counts_from_lines(build2_lines, metric),
                                 "Manage and Cobertura {} totals should agree".format(metric))
        except Exception:
            print("Preserving failed Cover CBT project at {}".format(working_directory))
            raise
        else:
            try:
                shutil.rmtree(str(working_directory))
            except OSError:
                # VectorCAST may briefly retain a handle to an instrumented
                # source backup on Windows. Retry after Python releases it.
                print("Deferring cleanup of {} until process exit".format(working_directory))
                atexit.register(shutil.rmtree, str(working_directory), ignore_errors=True)

    def change_source_for_incremental_build(self, working_directory, filename):
        source = working_directory / filename
        original = source.read_bytes()
        old_condition, new_condition = b"if (value > 0)", b"if (value >= 1)"
        self.assertEqual(1, original.count(old_condition))
        changed = original.replace(old_condition, new_condition)
        source.write_bytes(changed)
        return changed

    def assert_cover_sources_restored(
            self, working_directory, filenames, expected_sources=None):
        expected_sources = expected_sources or {}
        for filename in filenames:
            source = working_directory / filename
            backup = Path(str(source) + ".vcast.bak")
            self.assertTrue(source.is_file(), "BUILD instrumentation should leave {} present".format(filename))
            self.assertEqual(
                expected_sources.get(filename, (RESOURCE_DIR / filename).read_bytes()),
                source.read_bytes(),
                "BUILD instrumentation should leave {} uninstrumented".format(filename))
            self.assertFalse(backup.exists(), "BUILD instrumentation should remove {}".format(backup.name))

    def assert_incremental_rebuild_report(
            self, working_directory, added_tests, source_filename="sign_checks.c",
            project_level="GNU_CPP_49/CPP_SUITE"):
        report = working_directory / "Project_manage_incremental_rebuild_report.html"
        self.assertTrue(report.is_file(), "Incremental build should generate its rebuild report")
        contents = report.read_text(encoding="utf-8")
        self.assertIn(project_level.replace("/", " / ") + " / ENV_COVER", contents)
        self.assertIn("Full Rebuild Succeeded", contents)
        self.assertIn("<td>{}</td><td>1 / 3 (33%)</td>".format(source_filename), contents)
        self.assertIn("<td>positive</td><td>Source changed</td>", contents)
        for test_name in added_tests:
            self.assertIn("<td>{}</td><td>Missing</td>".format(test_name), contents)

    def metrics_counts(self, report):
        self.assertTrue(report.is_file(), "Manage should generate its metrics report")
        contents = report.read_text(encoding="utf-8")
        counts = {}
        tables = [match.group(0) for match in re.finditer(
            r"<table\b.*?</table>", contents, re.DOTALL)
            if "GRAND TOTALS" in match.group(0)]
        self.assertTrue(tables, "Metrics report should contain a GRAND TOTALS table")
        for table in tables:
            rows = re.findall(r"<tr\b[^>]*>(.*?)</tr>", table, re.DOTALL)
            header = next((row for row in rows if "col_metric" in row and
                           re.search(r">\s*(?:Statements|Branches|Pairs)\s*<", row)), None)
            totals = next((row for row in rows if "GRAND TOTALS" in row), None)
            self.assertIsNotNone(header, "Metrics report should label its coverage columns")
            self.assertIsNotNone(totals, "Metrics report should contain GRAND TOTALS")
            labels = [re.sub(r"<.*?>", "", item).strip().lower() for item in re.findall(
                r"<th\b[^>]*col_metric[^>]*>(.*?)</th>", header, re.DOTALL)]
            value_cells = re.findall(
                r"<th\b[^>]*col_metric[^>]*>(.*?)</th>", totals, re.DOTALL)
            self.assertEqual(len(labels), len(value_cells),
                             "Metrics headers and GRAND TOTALS values should align")
            values = []
            for cell in value_cells:
                match = re.search(r"(\d+)\s*/\s*(\d+)", cell)
                values.append(tuple(map(int, match.groups())) if match else None)
            for label, value in zip(labels, values):
                if value is None:
                    continue
                if label.startswith("statement"):
                    metric = "statement"
                elif label.startswith("branch"):
                    metric = "branch"
                elif "pair" in label or "mcdc" in label:
                    metric = "mcdc"
                else:
                    continue
                previous = counts.get(metric, (0, 0))
                counts[metric] = (previous[0] + value[0], previous[1] + value[1])
        return counts

    def metrics_counts_from_lines(self, lines, metric):
        if metric == "statement":
            return (sum(int(line.attrib["hits"]) > 0 for line in lines), len(lines))
        attribute = "condition-coverage" if metric == "branch" else "mcdcpair-coverage"
        totals = [self.parse_covered_total(line.attrib[attribute]) for line in lines
                  if attribute in line.attrib]
        if not totals:
            return (0, 0)
        return (sum(covered for covered, _ in totals),
                sum(total for _, total in totals))

    def parse_covered_total(self, value):
        match = re.search(r"\(\s*(\d+)\s*/\s*(\d+)\s*\)", value)
        self.assertIsNotNone(match, "Expected covered/total values in {!r}".format(value))
        return tuple(map(int, match.groups()))


if __name__ == "__main__":
    unittest.main()
