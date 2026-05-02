from textual.app import App, ComposeResult
from textual.containers import Container, Horizontal, Vertical
from textual.widgets import Header, Footer, Input, DataTable, Button, Static, Label, TabbedContent, TabPane, RichLog, LoadingIndicator
from textual.screen import Screen, ModalScreen
from textual import on, work
from textual.reactive import reactive
from textual.timer import Timer

from aur_manager.aur import AurClient
from aur_manager.pacman import Pacman
from aur_manager.builder import Builder

import asyncio

class PasswordScreen(ModalScreen[str]):
    """Screen to ask for sudo password."""
    
    def compose(self) -> ComposeResult:
        with Container(id="password-container"):
            yield Label("Sudo Password Required:")
            yield Input(password=True, id="password-input")
            with Horizontal():
                yield Button("Submit", variant="primary", id="submit-btn")
                yield Button("Cancel", variant="error", id="cancel-btn")

    @on(Button.Pressed, "#submit-btn")
    def submit_password(self):
        password = self.query_one("#password-input", Input).value
        self.dismiss(password)

    @on(Button.Pressed, "#cancel-btn")
    def cancel(self):
        self.dismiss(None)
        
    @on(Input.Submitted, "#password-input")
    def on_input_submitted(self):
        self.submit_password()

class DetailsScreen(ModalScreen):
    """Screen to show package details and actions."""

    def __init__(self, pkg_data):
        super().__init__()
        self.pkg_data = pkg_data
        self.pacman = Pacman()
        self.builder = Builder()

    def compose(self) -> ComposeResult:
        desc = self.pkg_data.get('Description') or 'No description'
        maintainer = self.pkg_data.get('Maintainer') or 'Orphan'
        votes = self.pkg_data.get('NumVotes', 0)
        popularity = self.pkg_data.get('Popularity', 0)

        with Container(id="details-container"):
            with Horizontal():
                with Vertical(id="left-pane"):
                    yield Label(self.pkg_data['Name'], id="pkg-name")
                    yield Label(f"v{self.pkg_data['Version']}", id="pkg-version")
                    yield Label(desc, id="pkg-desc")
                    yield Label(f"Maintainer: {maintainer}")
                    yield Label(f"Votes: {votes}  ·  Popularity: {popularity}")
                    yield Label("Checking...", id="install-status")
                    yield Container(id="action-buttons")
                    yield Button("Close", variant="default", id="close-btn")

                with Vertical(id="right-pane"):
                    yield Label("Build Output", id="log-header")
                    yield RichLog(id="status-log", highlight=True, markup=True)

    def on_mount(self):
        self.check_install_status()

    @work(thread=True)
    def check_install_status(self):
        """Check install status in background thread."""
        is_installed = self.pacman.is_installed(self.pkg_data['Name'])
        installed_ver = self.pacman.get_installed_version(self.pkg_data['Name']) if is_installed else None
        self.app.call_from_thread(self.update_install_ui, is_installed, installed_ver)

    def update_install_ui(self, is_installed: bool, installed_ver: str | None):
        """Update UI with install status (called on main thread)."""
        status_label = self.query_one("#install-status", Label)
        button_container = self.query_one("#action-buttons", Container)

        if is_installed:
            status_label.update(f"Installed Version: {installed_ver}")
            status_label.add_class("installed")
            button_container.mount(Button("Uninstall", variant="error", id="uninstall-btn"))
            if installed_ver != self.pkg_data['Version']:
                button_container.mount(Button("Update", variant="warning", id="update-btn"))
            else:
                button_container.mount(Button("Reinstall", variant="primary", id="install-btn"))
        else:
            status_label.update("Not Installed")
            status_label.add_class("not-installed")
            button_container.mount(Button("Install", variant="success", id="install-btn"))

    @on(Button.Pressed, "#close-btn")
    def close_modal(self):
        self.dismiss()

    @on(Button.Pressed, "#install-btn")
    def install_package(self):
        self.run_install()

    @on(Button.Pressed, "#update-btn")
    def update_package(self):
        self.run_install()

    @on(Button.Pressed, "#uninstall-btn")
    def uninstall_package(self):
        self.run_uninstall()

    @work(thread=True)
    def run_install(self):
        log = self.query_one("#status-log", RichLog)
        log.clear()
        
        def update_log(msg):
            self.app.call_from_thread(log.write, msg)
            
        update_log("Cloning repository...")
        
        repo_dir = self.builder.clone(self.pkg_data['Name'], progress_callback=update_log)
        if not repo_dir:
            update_log("Failed to clone repository.")
            return

        update_log("Building package (this may take a while)...")
        pkg_file = self.builder.build(repo_dir, progress_callback=update_log)
        
        if not pkg_file:
            update_log("Failed to build package.")
            return

        update_log("Installing package...")
        
        success = self.pacman.install_pkg(pkg_file, progress_callback=update_log)
        
        if not success:
             # Check if we need password
             # We can't easily check the exact error string from here since it's in the callback,
             # but we can try prompting if it failed.
             # Or better, we can assume if it failed it might be auth.
             
             # Let's ask for password and retry
             def on_password(password):
                 if password:
                     self.retry_install(pkg_file, password)
                 else:
                     update_log("Installation cancelled.")
             
             self.app.call_from_thread(self.app.push_screen, PasswordScreen(), on_password)
        else:
            update_log("Installation successful!")
            self.app.call_from_thread(self.dismiss, True)

    @work(thread=True)
    def retry_install(self, pkg_file, password):
        log = self.query_one("#status-log", RichLog)
        def update_log(msg):
            self.app.call_from_thread(log.write, msg)
            
        update_log("Retrying installation with password...")
        if self.pacman.install_pkg(pkg_file, progress_callback=update_log, password=password):
            update_log("Installation successful!")
            self.app.call_from_thread(self.dismiss, True)
        else:
            update_log("Installation failed even with password.")

    @work(thread=True)
    def run_uninstall(self):
        log = self.query_one("#status-log", RichLog)
        log.clear()
        
        def update_log(msg):
            self.app.call_from_thread(log.write, msg)
            
        update_log("Uninstalling package...")
        
        success = self.pacman.uninstall_pkg(self.pkg_data['Name'], progress_callback=update_log)
        
        if not success:
             # Ask for password and retry
             def on_password(password):
                 if password:
                     self.retry_uninstall(password)
                 else:
                     update_log("Uninstallation cancelled.")
             
             self.app.call_from_thread(self.app.push_screen, PasswordScreen(), on_password)
        else:
            update_log("Uninstallation successful!")
            self.app.call_from_thread(self.dismiss, True)

    @work(thread=True)
    def retry_uninstall(self, password):
        log = self.query_one("#status-log", RichLog)
        def update_log(msg):
            self.app.call_from_thread(log.write, msg)
            
        update_log("Retrying uninstallation with password...")
        if self.pacman.uninstall_pkg(self.pkg_data['Name'], progress_callback=update_log, password=password):
            update_log("Uninstallation successful!")
            self.app.call_from_thread(self.dismiss, True)
        else:
            update_log("Uninstallation failed even with password.")


class AurManagerApp(App):
    DEBOUNCE_MS = 300
    TITLE = "AUR Manager"

    CSS = """
    /* Catppuccin Mocha palette */
    $base: #1e1e2e;
    $mantle: #181825;
    $crust: #11111b;
    $surface0: #313244;
    $surface1: #45475a;
    $surface2: #585b70;
    $overlay0: #6c7086;
    $text: #cdd6f4;
    $subtext0: #a6adc8;
    $subtext1: #bac2de;
    $lavender: #b4befe;
    $blue: #89b4fa;
    $sapphire: #74c7ec;
    $sky: #89dceb;
    $teal: #94e2d5;
    $green: #a6e3a1;
    $yellow: #f9e2af;
    $peach: #fab387;
    $maroon: #eba0ac;
    $red: #f38ba8;
    $mauve: #cba6f7;
    $pink: #f5c2e7;

    Screen {
        background: $base;
        align: center middle;
    }

    TabbedContent {
        width: 80%;
        height: 100%;
    }

    TabPane {
        align: center top;
    }

    TabPane > * {
        width: 100%;
    }

    Header {
        background: $mantle;
        color: $text;
    }

    Footer {
        background: $mantle;
        color: $subtext0;
    }

    /* Search input */
    #search-input {
        margin: 1 0;
        background: $surface0;
        color: $text;
        border: solid $surface1;
        width: 100%;
    }

    #search-input:focus {
        border: solid $lavender;
    }

    /* Tables */
    DataTable {
        height: 1fr;
        background: $mantle;
        color: $text;
    }

    DataTable > .datatable--header {
        background: $surface0;
        color: $subtext0;
        text-style: bold;
    }

    DataTable > .datatable--cursor {
        background: $surface1;
        color: $text;
    }

    DataTable:focus > .datatable--cursor {
        background: $mauve;
        color: $crust;
    }

    /* Buttons */
    Button {
        margin: 1 1 0 0;
        background: $surface0;
        color: $text;
        border: solid $surface1;
    }

    Button:hover {
        background: $surface1;
    }

    Button:focus {
        border: solid $lavender;
    }

    Button.-primary {
        background: $blue;
        color: $crust;
        border: solid $blue;
    }

    Button.-primary:hover {
        background: $sapphire;
    }

    Button.-success {
        background: $green;
        color: $crust;
        border: solid $green;
    }

    Button.-success:hover {
        background: $teal;
    }

    Button.-warning {
        background: $yellow;
        color: $crust;
        border: solid $yellow;
    }

    Button.-warning:hover {
        background: $peach;
    }

    Button.-error {
        background: $red;
        color: $crust;
        border: solid $red;
    }

    Button.-error:hover {
        background: $maroon;
    }

    #refresh-installed-btn {
        margin: 1 0;
        width: auto;
    }

    /* Details modal */
    #details-container {
        width: 90%;
        height: 85%;
        background: $base;
        border: solid $surface1;
        padding: 2;
    }

    #left-pane {
        width: 45%;
        height: 100%;
        padding: 1;
    }

    #right-pane {
        width: 55%;
        height: 100%;
        border-left: solid $surface1;
        padding: 1;
    }

    #pkg-name {
        text-style: bold;
        color: $mauve;
    }

    #pkg-version {
        color: $overlay0;
    }

    #pkg-desc {
        color: $subtext1;
    }

    Label {
        color: $subtext0;
    }

    #action-buttons {
        height: auto;
        margin: 1 0;
    }

    #status-log {
        height: 1fr;
        background: $mantle;
        color: $text;
        border: solid $surface0;
    }

    /* Password modal */
    #password-container {
        width: 50;
        height: auto;
        background: $surface0;
        border: solid $yellow;
        padding: 2;
    }

    #password-container Label {
        color: $yellow;
    }

    #password-container Horizontal {
        height: auto;
    }

    /* Status colors */
    .installed {
        color: $green;
    }

    .not-installed {
        color: $yellow;
    }

    #install-status {
        margin: 1 0;
    }

    #log-header {
        color: $overlay0;
        text-style: bold;
    }
    """
    
    BINDINGS = [("q", "quit", "Quit")]

    def __init__(self):
        super().__init__()
        self.aur = AurClient()
        self.pacman = Pacman()
        self._search_timer: Timer | None = None
        self._pending_query: str = ""

    def compose(self) -> ComposeResult:
        yield Header()
        with TabbedContent():
            with TabPane("Search", id="search-tab"):
                yield Input(placeholder="Search packages...", id="search-input")
                yield DataTable(id="results-table")

            with TabPane("Installed", id="installed-tab"):
                yield Button("Refresh", variant="default", id="refresh-installed-btn")
                yield DataTable(id="installed-table")
        yield Footer()

    def on_mount(self):
        table = self.query_one("#results-table", DataTable)
        table.add_columns("Name", "Version", "Description", "Votes", "Popularity")
        table.cursor_type = "row"
        
        installed_table = self.query_one("#installed-table", DataTable)
        installed_table.add_columns("Name", "Version")
        installed_table.cursor_type = "row"
        self.refresh_installed()

    @on(Input.Changed, "#search-input")
    def on_search_changed(self, event: Input.Changed):
        query = event.value
        if len(query) >= 2:
            self._pending_query = query
            if self._search_timer:
                self._search_timer.stop()
            self._search_timer = self.set_timer(
                self.DEBOUNCE_MS / 1000,
                self._do_debounced_search
            )
        else:
            if self._search_timer:
                self._search_timer.stop()
            self.query_one("#results-table", DataTable).clear()

    def _do_debounced_search(self):
        if self._pending_query:
            self.search_aur(self._pending_query)

    @work(exclusive=True)
    async def search_aur(self, query: str):
        results = await asyncio.to_thread(self.aur.search, query)
        table = self.query_one("#results-table", DataTable)
        table.clear()
        
        # Sort by popularity desc
        results.sort(key=lambda x: float(x.get("Popularity", 0)), reverse=True)
        
        for pkg in results:
            table.add_row(
                pkg["Name"],
                pkg["Version"],
                (pkg.get("Description") or "")[:50], # Truncate desc
                str(pkg.get("NumVotes", 0)),
                str(pkg.get("Popularity", 0)),
                key=pkg["Name"] # Use name as row key
            )
            
        # Store results for details lookup
        self.current_results = {pkg["Name"]: pkg for pkg in results}

    @on(DataTable.RowSelected, "#results-table")
    def on_result_selected(self, event: DataTable.RowSelected):
        pkg_name = event.row_key.value
        if hasattr(self, 'current_results') and pkg_name in self.current_results:
            pkg_data = self.current_results[pkg_name]
            self.push_screen(DetailsScreen(pkg_data), self.refresh_installed_callback)

    @on(DataTable.RowSelected, "#installed-table")
    def on_installed_selected(self, event: DataTable.RowSelected):
        pkg_name = event.row_key.value
        # We need to fetch info for this package to show details
        self.fetch_and_show_details(pkg_name)

    @work(thread=True)
    def fetch_and_show_details(self, pkg_name: str):
        results = self.aur.info([pkg_name])
        if results:
            self.app.call_from_thread(self.push_screen, DetailsScreen(results[0]), self.refresh_installed_callback)

    def refresh_installed_callback(self, result=None):
        # Called when DetailsScreen is dismissed
        if result: # If something changed (optional, currently dismiss returns None)
            pass
        self.refresh_installed()

    @on(Button.Pressed, "#refresh-installed-btn")
    def on_refresh_click(self):
        self.refresh_installed()

    @work(thread=True)
    def refresh_installed(self):
        pkgs = self.pacman.list_foreign_pkgs()
        self.call_from_thread(self._populate_installed_table, pkgs)

    def _populate_installed_table(self, pkgs: list):
        table = self.query_one("#installed-table", DataTable)
        table.clear()
        rows = [(pkg["name"], pkg["version"]) for pkg in pkgs]
        for name, version in rows:
            table.add_row(name, version, key=name)

def main():
    app = AurManagerApp()
    app.run()

if __name__ == "__main__":
    main()
