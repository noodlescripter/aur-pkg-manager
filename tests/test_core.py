import unittest
import subprocess
from unittest.mock import MagicMock, patch
from aur_manager.aur import AurClient
from aur_manager.pacman import Pacman
from aur_manager.builder import Builder

class TestAurManager(unittest.TestCase):
    def test_aur_search(self):
        client = AurClient()
        # Mock requests.Session.get
        with patch('requests.Session.get') as mock_get:
            mock_response = MagicMock()
            mock_response.json.return_value = {
                "resultcount": 1,
                "results": [{"Name": "test-pkg", "Version": "1.0"}]
            }
            mock_get.return_value = mock_response
            
            results = client.search("test")
            self.assertEqual(len(results), 1)
            self.assertEqual(results[0]["Name"], "test-pkg")

    def test_pacman_is_installed(self):
        pacman = Pacman()
        with patch('shutil.which') as mock_which, \
             patch('subprocess.call') as mock_call:
            mock_which.return_value = "/usr/bin/pacman"
            mock_call.return_value = 0 # Success
            
            self.assertTrue(pacman.is_installed("test-pkg"))
            
            mock_call.return_value = 1 # Failure
            self.assertFalse(pacman.is_installed("test-pkg"))

    def test_pacman_install_with_password(self):
        pacman = Pacman()
        with patch('subprocess.Popen') as mock_popen:
            mock_process = MagicMock()
            mock_process.stdout = []
            mock_process.returncode = 0
            mock_process.wait.return_value = None
            mock_popen.return_value = mock_process
            
            # Test with password
            pacman.install_pkg("test.pkg", password="secret")
            
            # Verify sudo -S was used
            args, kwargs = mock_popen.call_args
            cmd = args[0]
            self.assertIn("sudo", cmd)
            self.assertIn("-S", cmd)
            
            # Verify -n is NOT used when password is provided
            self.assertNotIn("-n", cmd)
            
            # Verify input was passed
            self.assertEqual(kwargs['stdin'], subprocess.PIPE)
            mock_process.stdin.write.assert_called_with("secret\n")

    def test_builder_clone(self):
        builder = Builder()
        with patch('subprocess.Popen') as mock_popen, \
             patch('shutil.rmtree') as mock_rmtree, \
             patch('os.path.exists') as mock_exists:
            
            mock_exists.return_value = False
            
            # Mock process
            mock_process = MagicMock()
            mock_process.stdout = []
            mock_process.returncode = 0
            mock_process.wait.return_value = None
            mock_popen.return_value = mock_process
            
            target = builder.clone("test-pkg")
            self.assertTrue(target.endswith("test-pkg"))
            mock_popen.assert_called()

if __name__ == '__main__':
    unittest.main()
