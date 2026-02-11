import subprocess
import os
import shutil
from typing import Optional, Callable

class Builder:
    def __init__(self, build_dir: str = "/tmp/aur_builder"):
        self.build_dir = build_dir
        if not os.path.exists(self.build_dir):
            os.makedirs(self.build_dir)

    def _run_command(self, cmd: list, cwd: Optional[str] = None, progress_callback: Optional[Callable[[str], None]] = None) -> bool:
        try:
            process = subprocess.Popen(
                cmd,
                cwd=cwd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1
            )
            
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

    def clone(self, pkgname: str, progress_callback: Optional[Callable[[str], None]] = None) -> str:
        """Clone the AUR repository for the package."""
        repo_url = f"https://aur.archlinux.org/{pkgname}.git"
        target_dir = os.path.join(self.build_dir, pkgname)
        
        if os.path.exists(target_dir):
            if progress_callback:
                progress_callback(f"Removing existing directory {target_dir}...")
            shutil.rmtree(target_dir)
            
        if progress_callback:
            progress_callback(f"Cloning {repo_url}...")

        if self._run_command(["git", "clone", repo_url, target_dir], progress_callback=progress_callback):
            return target_dir
        return ""

    def build(self, pkg_dir: str, progress_callback: Optional[Callable[[str], None]] = None) -> str:
        """
        Build the package using makepkg.
        Returns the path to the built package file.
        """
        # Run makepkg -sc --noconfirm
        cmd = ["makepkg", "-sc", "--noconfirm"]
        
        if self._run_command(cmd, cwd=pkg_dir, progress_callback=progress_callback):
            # Find the built package
            for file in os.listdir(pkg_dir):
                if file.endswith(".pkg.tar.zst"):
                    return os.path.join(pkg_dir, file)
        
        return ""
