"""Permissions regression tests for Windows export ACL inheritance.

Portable CI simulates Windows folder-creation arguments. Actual Explorer
access must still be verified on a Windows workstation.
"""
import os
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch

from export_permissions import create_export_staging_directory


class ExportFolderPermissionsTests(unittest.TestCase):
    def test_windows_does_not_request_python_0700_acl(self):
        with patch("export_permissions.Path") as path_type:
            directory = path_type.return_value
            result = create_export_staging_directory("C:/ChosenFolder/.media.partial",
                                                     platform_name="nt")
            directory.mkdir.assert_called_once_with()
            self.assertIs(result, directory)
            path_type.assert_called_once_with("C:/ChosenFolder/.media.partial")

    def test_posix_retains_owner_only_mode(self):
        with patch("export_permissions.Path") as path_type:
            directory = path_type.return_value
            create_export_staging_directory("/tmp/.evidence.partial",
                                            platform_name="posix")
            directory.mkdir.assert_called_once_with(mode=0o700)

    def test_new_directory_is_required_and_existing_is_untouched(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "staged"
            created = create_export_staging_directory(path)
            self.assertTrue(created.is_dir())
            with self.assertRaises(FileExistsError):
                create_export_staging_directory(path)
            self.assertTrue(created.exists())
            if os.name != "nt":
                self.assertEqual(stat.S_IMODE(created.stat().st_mode), 0o700)


if __name__ == "__main__":
    unittest.main()
