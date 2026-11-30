"""Opt-in serial CBT integration test using a disposable Manage project.

Run with VectorCAST's vpython after setting VECTORCAST_DIR and
VECTORCAST_TEST_RUN_CBT=1. The test creates its project under a temporary
directory and removes it when the test finishes.
"""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

try:
    from .test_dataapi_cobertura import generate_coverage_report, parse_covered_total
    from .manage_command import build_execute_command
except ImportError:
    # Also support unittest discovery with this directory as the start directory.
    from test_dataapi_cobertura import generate_coverage_report, parse_covered_total
    from manage_command import build_execute_command


RESOURCE_DIR = Path(__file__).resolve().parents[3] / "test" / "resources" / "dataapi"
RUN_CBT = os.environ.get("VECTORCAST_TEST_RUN_CBT") == "1"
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


def coverage_counts(project):
    root, _ = generate_coverage_report(project)
    lines = root.findall("./packages/package/classes/class/lines/line")
    branch_counts = [
        parse_covered_total(line.attrib["condition-coverage"])
        for line in lines if "condition-coverage" in line.attrib
    ]
    line_count = (
        sum(int(line.attrib["hits"]) > 0 for line in lines), len(lines))
    branch_count = (
        sum(covered for covered, _ in branch_counts),
        sum(total for _, total in branch_counts),
    )
    statement_rate = float(root.attrib["statement-rate"])
    return root, line_count, branch_count, statement_rate


@unittest.skipUnless(
    RUN_CBT and VECTORCAST_DIR,
    "Set VECTORCAST_TEST_RUN_CBT=1 and VECTORCAST_DIR to run real serial CBT",
)
class SerialCbtDataApiIntegrationTests(unittest.TestCase):
    def test_adding_tests_increases_coverage_on_incremental_build(self):
        vectorcast_dir = Path(VECTORCAST_DIR).resolve()
        self.assertTrue(vectorcast_tool("manage"))
        self.assertTrue(vectorcast_tool("clicast"))

        temporary_directory = tempfile.TemporaryDirectory(prefix="vcast-serial-cbt-")
        try:
            working_directory = Path(temporary_directory.name)
            for filename in (
                "METRICS_STARTER.env",
                "METRICS_STARTER_CBT_BASELINE.tst",
                "METRICS_STARTER_CBT_ADDED.tst",
            ):
                shutil.copy2(RESOURCE_DIR / filename, working_directory / filename)
            environment_script = working_directory / "METRICS_STARTER.env"
            environment_text = environment_script.read_text(encoding="utf-8")
            environment_text = environment_text.replace(
                "ENVIRO.SEARCH_LIST: .",
                "ENVIRO.SEARCH_LIST: {}".format(
                    str(RESOURCE_DIR).replace("\\", "/")),
            )
            environment_script.write_text(environment_text, encoding="utf-8")
            shutil.copy2(
                working_directory / "METRICS_STARTER_CBT_BASELINE.tst",
                working_directory / "METRICS_STARTER.tst",
            )

            environment = os.environ.copy()
            environment["VECTORCAST_DIR"] = str(vectorcast_dir)
            environment["PATH"] = str(vectorcast_dir) + os.pathsep + environment.get("PATH", "")
            clicast = vectorcast_tool("clicast")
            manage = vectorcast_tool("manage")

            setup_commands = [
                [clicast, "-lc", "options", "VCAST_COVERAGE_FOR_HEADERS", "TRUE"],
                [manage, "-p", "Project", "--create"],
                [manage, "-p", "Project", "--level", "GNU_C_49/C_SUITE", "--create"],
                [clicast, "-lc", "TEMplate", "GNU_C_49"],
                [clicast, "option", "VCAST_NO_LONG_DOUBLE", "TRUE"],
                [clicast, "-lc", "environment", "build", "METRICS_STARTER.env"],
                [clicast, "-lc", "-e", "METRICS_STARTER", "TOols", "Script", "Run",
                 "METRICS_STARTER.tst"],
                [manage, "-p", "Project", "--import", "METRICS_STARTER.vce", "-lc"],
                [manage, "-p", "Project", "--level", "GNU_C_49/C_SUITE", "--add",
                 "METRICS_STARTER"],
                [manage, "-p", "Project", "--level", "GNU_C_49/C_SUITE", "-e",
                 "METRICS_STARTER", "--migrate"],
            ]
            for command in setup_commands:
                run_tool(command, working_directory, environment)

            project = working_directory / "Project.vcm"
            run_tool(
                build_execute_command(manage),
                working_directory, environment)
            build1, build1_lines, build1_branches, build1_statements = coverage_counts(project)

            self.assertEqual((10, 12), build1_lines)
            self.assertEqual((6, 8), build1_branches)
            self.assertAlmostEqual(6 / 8, build1_statements)

            shutil.copy2(
                RESOURCE_DIR / "METRICS_STARTER_CBT_ADDED.tst",
                working_directory / "METRICS_STARTER.tst",
            )
            run_tool(
                [manage, "-p", "Project", "--level", "GNU_C_49/C_SUITE", "-e",
                 "METRICS_STARTER", "--clicast-args", "test", "script", "run",
                 str(working_directory / "METRICS_STARTER.tst")],
                working_directory, environment)
            run_tool(
                build_execute_command(manage, incremental=True),
                working_directory, environment)
            build2, build2_lines, build2_branches, build2_statements = coverage_counts(project)

            self.assertEqual((12, 12), build2_lines)
            self.assertEqual((8, 8), build2_branches)
            self.assertAlmostEqual(8 / 8, build2_statements)
            self.assertGreater(build2_lines[0], build1_lines[0])
            self.assertGreater(build2_branches[0], build1_branches[0])
            self.assertGreater(
                float(build2.attrib["statement-rate"]),
                float(build1.attrib["statement-rate"]),
            )
        finally:
            temporary_directory.cleanup()


if __name__ == "__main__":
    unittest.main()
