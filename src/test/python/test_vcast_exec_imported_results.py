"""Tests the Manage command sequence for imported incremental results."""

import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock


SCRIPT_DIR = Path(__file__).resolve().parents[2] / "main" / "resources" / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))

import vcast_exec


class ImportedResultsExecutionTests(unittest.TestCase):
    def test_imported_results_are_loaded_before_incremental_build_execute(self):
        previous_directory = Path.cwd()
        with tempfile.TemporaryDirectory() as directory:
            os.chdir(directory)
            try:
                executor = object.__new__(vcast_exec.VectorCASTExecute)
                executor.FullMP = "Project.vcm"
                executor.build_execute = "--build-execute"
                executor.useCBT = "--incremental"
                executor.manageWait = mock.Mock()
                executor.manageWait.exec_manage_command.return_value = "build output"
                executor.importedResults = "previous-build.vcr"
                executor.useLevelEnv = False
                executor.mpName = "Project"
                executor.reportsName = ""
                executor.jobs = "1"
                executor.useCI = ""
                executor.verbose = False
                executor.vcast_action = "--vcast_action build-execute"
                executor.level_option = ""
                executor.env_option = ""
                executor.build_log_name = "Project_build.log"
                executor.encFmt = "utf-8"

                with mock.patch.object(vcast_exec, "checkVectorCASTVersion",
                                       return_value=True):
                    executor.runExec()

                commands = [call.args[0] for call in
                            executor.manageWait.exec_manage_command.call_args_list]
                import_command = "--force --import-result=previous-build.vcr"
                self.assertIn(import_command, commands)
                self.assertLess(commands.index(import_command),
                                next(index for index, command in enumerate(commands)
                                     if "--build-execute" in command))
                self.assertEqual(2, commands.count("--status"))
                self.assertIn("--incremental", commands[-1])
                self.assertTrue(Path("Project_build.log").exists())
                self.assertEqual("build output", Path("Project_build.log").read_text())
            finally:
                os.chdir(previous_directory)


if __name__ == "__main__":
    unittest.main()
