from textual.app import App, ComposeResult
from textual.containers import Container, Horizontal, Vertical
from textual.widgets import Header, Footer, Input, DataTable, Button, Static, Label, TabbedContent, TabPane, RichLog
from textual.screen import Screen, ModalScreen
from textual import on, work
from textual.reactive import reactive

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
        with Container(id="details-container"):
            with Horizontal():
                with Vertical(id="left-pane"):
                    yield Label(f"Package: {self.pkg_data['Name']}", id="pkg-name")
                    yield Label(f"Version: {self.pkg_data['Version']}")
                    yield Label(f"Description: {self.pkg_data.get('Description', 'No description')}")
                    yield Label(f"Maintainer: {self.pkg_data.get('Maintainer', 'None')}")
                    yield Label(f"Votes: {self.pkg_data.get('NumVotes', 0)}")
                    yield Label(f"Popularity: {self.pkg_data.get('Popularity', 0)}")
                    
                    is_installed = self.pacman.is_installed(self.pkg_data['Name'])
                    installed_ver = self.pacman.get_installed_version(self.pkg_data['Name'])
                    
                    if is_installed:
                        yield Label(f"Installed Version: {installed_ver}", classes="installed")
                        yield Button("Uninstall", variant="error", id="uninstall-btn")
                        if installed_ver != self.pkg_data['Version']:
                             yield Button("Update", variant="warning", id="update-btn")
                        else:
                            yield Button("Reinstall", variant="primary", id="install-btn")
                    else:
                        yield Label("Not Installed", classes="not-installed")
                        yield Button("Install", variant="success", id="install-btn")
                    
                    yield Button("Close", variant="default", id="close-btn")

                with Vertical(id="right-pane"):
                    yield Label("Installation Logs:")
                    yield RichLog(id="status-log", highlight=True, markup=True)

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
    CSS = """
    #details-container {
        width: 95%;
        height: 90%;
        background: $surface;
        border: solid $primary;
        padding: 1;
        align: center middle;
    }
    
    #left-pane {
        width: 50%;
        height: 100%;
        padding: 1;
    }
    
    #right-pane {
        width: 50%;
        height: 100%;
        border-left: solid $primary;
        padding: 1;
    }
    
    #status-log {
        height: 1fr;
        border: solid $secondary;
        background: $background;
    }
    
    #password-container {
        width: 60;
        height: auto;
        background: $surface;
        border: solid $warning;
        padding: 2;
        align: center middle;
    }
    
    Label {
        padding: 1;
    }
    
    .installed {
        color: $success;
    }
    
    .not-installed {
        color: $warning;
    }
    
    DataTable {
        height: 1fr;
    }
    """
    
    BINDINGS = [("q", "quit", "Quit")]

    def __init__(self):
        super().__init__()
        self.aur = AurClient()
        self.pacman = Pacman()

    def compose(self) -> ComposeResult:
        yield Header()
        with TabbedContent():
            with TabPane("Search", id="search-tab"):
                yield Input(placeholder="Search AUR packages...", id="search-input")
                yield DataTable(id="results-table")
            
            with TabPane("Installed", id="installed-tab"):
                yield Button("Refresh", id="refresh-installed-btn")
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
    async def on_search_changed(self, event: Input.Changed):
        query = event.value
        if len(query) >= 2:
            self.search_aur(query)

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

    def refresh_installed(self):
        table = self.query_one("#installed-table", DataTable)
        table.clear()
        pkgs = self.pacman.list_foreign_pkgs()
        for pkg in pkgs:
            table.add_row(pkg["name"], pkg["version"], key=pkg["name"])

def main():
    app = AurManagerApp()
    app.run()

if __name__ == "__main__":
    main()
