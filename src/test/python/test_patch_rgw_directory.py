"""Tests rebasing a VectorCAST Requirements Gateway repository for a workspace."""

from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock


SCRIPT_DIR = Path(__file__).resolve().parents[2] / "main" / "resources" / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))

import patch_rgw_directory


class PatchRgwDirectoryTests(unittest.TestCase):
    def test_project_local_repository_is_rebased_and_configured(self):
        with tempfile.TemporaryDirectory() as root:
            workspace = Path(root) / "workspace"
            target_repository = workspace / "Project" / "requirements"
            target_repository.mkdir(parents=True)
            # The checkout-local project path is relative, while the previous
            # requirements repository is rooted under another checkout folder.
            project_file = "Project/Project.vcm"
            original_repository = "old_checkout/Project/requirements"

            manage = mock.Mock()
            with mock.patch.object(
                    patch_rgw_directory, "getReqRepo",
                    return_value=original_repository), \
                    mock.patch.object(
                        patch_rgw_directory, "ManageWait", return_value=manage) as manage_wait:
                patch_rgw_directory.updateReqRepo(
                    str(project_file), str(workspace), top_level=False)

            expected_repository = str(target_repository).replace("\\", "/")
            manage.exec_manage.assert_called_once_with(True)
            command_line = manage_wait.call_args.args[1]
            self.assertIn(expected_repository, command_line)
            self.assertIn("--config VCAST_REPOSITORY=", command_line)

    def test_external_repository_is_left_unchanged(self):
        with tempfile.TemporaryDirectory() as root:
            project_directory = Path(root) / "Project"
            workspace = Path(root) / "workspace"
            project_directory.mkdir()
            workspace.mkdir()
            external_repository = Path(root) / "shared" / "requirements"
            external_repository.mkdir(parents=True)
            manage = mock.Mock()

            with mock.patch.object(
                    patch_rgw_directory, "getReqRepo",
                    return_value=str(external_repository).replace("\\", "/")), \
                    mock.patch.object(patch_rgw_directory, "ManageWait", return_value=manage):
                patch_rgw_directory.updateReqRepo(
                    str(project_directory / "Project.vcm"), str(workspace), top_level=False)

            manage.exec_manage.assert_not_called()


if __name__ == "__main__":
    unittest.main()
