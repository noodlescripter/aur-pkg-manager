# AUR Package Manager TUI

A terminal-based user interface for managing Arch User Repository (AUR) packages.

## Features
- Search for packages in the AUR.
- View package details (votes, popularity, maintainer).
- Install packages (builds from source using `makepkg`).
- Uninstall packages.
- Update packages.
- Real-time build/install logs.
- Split view for details and logs.

## Installation

You can install this tool globally on your system using `pip`.

1.  Clone the repository:
    ```bash
    git clone <repository-url>
    cd aur-pkg-manager
    ```

2.  Install using pip (user mode recommended):
    ```bash
    pip install .
    ```
    
    Or for development (editable mode):
    ```bash
    pip install -e .
    ```

3.  Ensure `~/.local/bin` is in your PATH.

## Usage

Run the application from anywhere:

```bash
aur-manager
```

## Keyboard Shortcut

To assign a key combo (e.g., `Super+A`) to launch the tool:

### GNOME
1.  Go to **Settings > Keyboard > View and Customize Shortcuts > Custom Shortcuts**.
2.  Click **Add Shortcut**.
3.  Name: `AUR Manager`
4.  Command: `gnome-terminal -- aur-manager` (or `kitry -- aur-manager`, `alacritty -e aur-manager`, etc.)
5.  Shortcut: Press your desired key combo (e.g., `Super+A`).

### KDE Plasma
1.  Go to **System Settings > Shortcuts > Custom Shortcuts**.
2.  Right-click > **New > Global Shortcut > Command/URL**.
3.  Name it `AUR Manager`.
4.  Trigger tab: Set your shortcut.
5.  Action tab: `konsole -e aur-manager`

### i3 / Sway
Add this to your config file (`~/.config/i3/config` or `~/.config/sway/config`):

```config
bindsym $mod+a exec terminal -e aur-manager
```
(Replace `terminal` with your terminal emulator, e.g., `alacritty`, `kitty`, `gnome-terminal`).

## Requirements
- Arch Linux (or derivative)
- `pacman`
- `makepkg`
- `git`
- `sudo`
- Python 3.8+
