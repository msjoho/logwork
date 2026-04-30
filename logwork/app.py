from __future__ import annotations
from logwork.__main__ import CliArgs
from logwork.settings import load_settings, save_settings, Settings


class LogworkApp:
    def __init__(self, cli_args: CliArgs):
        self.cli_args = cli_args
        self.settings: Settings = load_settings()

    def run(self) -> None:
        if self.settings.todo_file is None:
            self._run_file_select()
        else:
            self._run_main()

    def _run_file_select(self) -> None:
        from logwork.screens.file_select import run_file_select
        chosen = run_file_select(self.settings)
        if chosen:
            self.settings.todo_file = chosen
            save_settings(self.settings)
            self._run_main()

    def _run_main(self) -> None:
        from logwork.screens.main import run_main_screen
        # Store cli_args as transient attribute for header rendering
        self.settings._cli_args = self.cli_args  # type: ignore[attr-defined]
        run_main_screen(self.settings, self.cli_args)
