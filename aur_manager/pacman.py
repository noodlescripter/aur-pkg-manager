import subprocess
import shutil
from typing import Optional, List, Dict, Callable

class Pacman:
    def _run_command(self, cmd: list, progress_callback: Optional[Callable[[str], None]] = None, input_str: Optional[str] = None) -> bool:
        try:
            process = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE if input_str else None,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1
            )
            
            if input_str:
                process.stdin.write(input_str)
                process.stdin.close()
            
            if process.stdout:
                for line in process.stdout:
                    if progress_callback:
                        progress_callback(line.strip())
            
            process.wait()
            return process.returncode == 0
        except Exception as e:
            if progress_callback:
                progress_callback(f"Error executing command: {e}")
            return False

    def is_installed(self, pkgname: str) -> bool:
        """Check if a package is installed."""
        return shutil.which("pacman") is not None and subprocess.call(
            ["pacman", "-Q", pkgname], 
            stdout=subprocess.DEVNULL, 
            stderr=subprocess.DEVNULL
        ) == 0

    def get_installed_version(self, pkgname: str) -> Optional[str]:
        """Get the installed version of a package."""
        try:
            output = subprocess.check_output(
                ["pacman", "-Q", pkgname], 
                stderr=subprocess.DEVNULL,
                text=True
            ).strip()
            # Output format: "pkgname version"
            return output.split(" ")[1]
        except subprocess.CalledProcessError:
            return None

    def install_pkg(self, pkg_file_path: str, progress_callback: Optional[Callable[[str], None]] = None, password: Optional[str] = None) -> bool:
        """Install a package from a file using pacman -U."""
        if password:
            # Use sudo -S (read password from stdin)
            cmd = ["sudo", "-S", "pacman", "-U", "--noconfirm", pkg_file_path]
            input_str = password + "\n"
        else:
            # Use sudo -n (non-interactive)
            cmd = ["sudo", "-n", "pacman", "-U", "--noconfirm", pkg_file_path]
            input_str = None
        
        if progress_callback:
            progress_callback(f"Running: {' '.join(cmd)}")
            
        success = self._run_command(cmd, progress_callback, input_str=input_str)
        
        if not success and not password and progress_callback:
            # If failed without password, it might be a permission issue
            progress_callback("Installation failed. Authentication may be required.")
            
        return success

    def uninstall_pkg(self, pkgname: str, progress_callback: Optional[Callable[[str], None]] = None, password: Optional[str] = None) -> bool:
        """Uninstall a package."""
        if password:
            cmd = ["sudo", "-S", "pacman", "-Rns", "--noconfirm", pkgname]
            input_str = password + "\n"
        else:
            cmd = ["sudo", "-n", "pacman", "-Rns", "--noconfirm", pkgname]
            input_str = None
        
        if progress_callback:
            progress_callback(f"Running: {' '.join(cmd)}")

        success = self._run_command(cmd, progress_callback, input_str=input_str)
        
        if not success and not password and progress_callback:
             progress_callback("Uninstallation failed. Authentication may be required.")
             
        return success

    def list_foreign_pkgs(self) -> List[Dict[str, str]]:
        """List foreign packages (likely AUR) installed."""
        try:
            output = subprocess.check_output(
                ["pacman", "-Qm"], 
                stderr=subprocess.DEVNULL,
                text=True
            ).strip()
            
            pkgs = []
            if output:
                for line in output.split("\n"):
                    parts = line.split(" ")
                    if len(parts) >= 2:
                        pkgs.append({"name": parts[0], "version": parts[1]})
            return pkgs
        except subprocess.CalledProcessError:
            return []
