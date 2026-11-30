"""Build version-matched projects for the Cobertura DataAPI integration checks."""

import os
from pathlib import Path
import shutil
import subprocess
import sys

try:
    from .manage_command import build_execute_command
except ImportError:
    from manage_command import build_execute_command


PROJECT_LEVEL = "GNU_C_49/C_SUITE"
RESOURCE_DIR = Path(__file__).resolve().parents[3] / "test" / "resources" / "dataapi"
FIXTURES = {
    "branch-only": (("METRICS_BRANCH_ONLY", "metrics_starter.c"),),
    "mcdc": (("MCDC_STARTER", "mcdc_starter.c"),),
    "mixed": (
        ("METRICS_BRANCH_ONLY", "metrics_starter.c"),
        ("MCDC_STARTER", "mcdc_starter.c"),
    ),
}


def run(command, directory, environment):
    print("> {}".format(" ".join(command)), flush=True)
    subprocess.run(command, cwd=str(directory), env=environment, check=True)


def create_fixture(root, fixture_name, environments, manage, clicast, environment):
    working_directory = root / fixture_name
    working_directory.mkdir(parents=True, exist_ok=True)
    project_file = working_directory / "Project.vcm"

    if not project_file.is_file():
        for environment_name, source_name in environments:
            for extension in (".env", ".tst"):
                shutil.copy2(
                    RESOURCE_DIR / (environment_name + extension),
                    working_directory / (environment_name + extension),
                )
            shutil.copy2(RESOURCE_DIR / source_name, working_directory / source_name)

        commands = [
            [manage, "-p", "Project", "--create"],
            [manage, "-p", "Project", "--level", PROJECT_LEVEL, "--create"],
            [clicast, "-lc", "TEMplate", "GNU_C_49"],
            [clicast, "option", "VCAST_NO_LONG_DOUBLE", "TRUE"],
        ]
        for environment_name, _source_name in environments:
            commands.extend([
                [clicast, "-lc", "environment", "build", environment_name + ".env"],
                [clicast, "-lc", "-e", environment_name, "TOols", "Script", "Run",
                 environment_name + ".tst"],
                [manage, "-p", "Project", "--import", environment_name + ".vce", "-lc"],
                [manage, "-p", "Project", "--level", PROJECT_LEVEL, "--add", environment_name],
                [manage, "-p", "Project", "--level", PROJECT_LEVEL, "-e", environment_name,
                 "--migrate"],
            ])

        for command in commands:
            run(command, working_directory, environment)
    else:
        print("Reusing {}".format(project_file), flush=True)

    run([manage, "-p", "Project", "--group", "ALL", "--list"],
        working_directory, environment)
    run(build_execute_command(manage), working_directory, environment)
    return project_file


def main():
    vectorcast_dir = os.environ.get("VECTORCAST_DIR")
    if not vectorcast_dir:
        raise RuntimeError("Set VECTORCAST_DIR to the selected VectorCAST installation")
    vectorcast_dir = Path(vectorcast_dir)
    manage = str(vectorcast_dir / ("manage.exe" if os.name == "nt" else "manage"))
    clicast = str(vectorcast_dir / ("clicast.exe" if os.name == "nt" else "clicast"))
    output_root = Path(sys.argv[1]).resolve()
    output_root.mkdir(parents=True, exist_ok=True)

    environment = os.environ.copy()
    environment["VECTORCAST_DIR"] = str(vectorcast_dir)
    environment["PATH"] = os.pathsep.join([
        str(vectorcast_dir), str(vectorcast_dir / "mingw" / "bin"),
        environment.get("PATH", ""),
    ])

    for fixture_name, environments in FIXTURES.items():
        project = create_fixture(
            output_root, fixture_name, environments, manage, clicast, environment)
        variable = {
            "branch-only": "VECTORCAST_TEST_BRANCH_ONLY_PROJECT",
            "mcdc": "VECTORCAST_TEST_MCDC_PROJECT",
            "mixed": "VECTORCAST_TEST_MIXED_COVERAGE_PROJECT",
        }[fixture_name]
        environment[variable] = str(project)
        os.environ[variable] = str(project)


if __name__ == "__main__":
    main()
