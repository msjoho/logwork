import dataclasses
from rich.console import Console
from logwork.parser import WorkEntry
from logwork.settings import Settings
from logwork.screens.main import _handle_log_all


def _range_entry():
    return WorkEntry(
        line_number=1, date="2026-07-08", key_path="Ops", tag="",
        hours=None, hours_str="[1-2h]", description="fix vault",
        comment="fix vault", mapped_issue="IIAT-9", needs_mapping=False,
        hours_min=1.0, hours_max=2.0, needs_hours=True,
    )


def test_notice_when_range_overlay_escaped(mocker):
    mocker.patch("logwork.screens.edit.run_hours_only_overlay", return_value=None)
    notice = _handle_log_all(Console(), Settings(), [_range_entry()], 0, None)
    assert notice == "1 entry skipped (unresolved range)"


def test_notice_when_range_kept_on_confirm(mocker):
    e = _range_entry()
    mocker.patch("logwork.screens.edit.run_hours_only_overlay",
                 return_value=dataclasses.replace(e))
    notice = _handle_log_all(Console(), Settings(), [e], 0, None)
    assert notice == "1 entry skipped (unresolved range)"


def test_no_notice_when_range_resolved(mocker):
    e = _range_entry()
    resolved = dataclasses.replace(e, hours=1.5, hours_str="[1.5h]",
                                   hours_min=None, hours_max=None, needs_hours=False)
    mocker.patch("logwork.screens.edit.run_hours_only_overlay", return_value=resolved)
    log_mock = mocker.patch("logwork.screens.log_progress.run_log_progress_overlay")
    notice = _handle_log_all(Console(), Settings(), [e], 0, None)
    assert notice is None
    log_mock.assert_called_once()
    assert log_mock.call_args[0][0] == [resolved]


def test_plural_notice_for_two_skipped_ranges(mocker):
    mocker.patch("logwork.screens.edit.run_hours_only_overlay", return_value=None)
    entries = [_range_entry(), dataclasses.replace(_range_entry(), line_number=2)]
    notice = _handle_log_all(Console(), Settings(), entries, 0, None)
    assert notice == "2 entries skipped (unresolved range)"
