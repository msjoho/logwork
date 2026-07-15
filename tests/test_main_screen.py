from logwork.parser import WorkEntry
from logwork.screens.main import _carry_manual_skips, _build_footer


def _entry(line_number=1, desc="fix vault", skipped=False, skip_key=""):
    return WorkEntry(
        line_number=line_number, date="2026-07-08", key_path="Ops", tag="",
        hours=2.0, hours_str="[2h]", description=desc, comment=desc,
        mapped_issue="IIAT-9", needs_mapping=False, skipped=skipped,
        skip_key=skip_key,
    )


def test_manual_skip_carried_to_new_entries():
    old = [_entry(skipped=True)]
    new = [_entry()]
    _carry_manual_skips(old, new)
    assert new[0].skipped is True


def test_unskipped_entries_stay_unskipped():
    old = [_entry(line_number=1), _entry(line_number=2, desc="other", skipped=True)]
    new = [_entry(line_number=1), _entry(line_number=2, desc="other")]
    _carry_manual_skips(old, new)
    assert new[0].skipped is False
    assert new[1].skipped is True


def test_skip_not_carried_when_description_changed():
    old = [_entry(skipped=True)]
    new = [_entry(desc="fix vault v2")]
    _carry_manual_skips(old, new)
    assert new[0].skipped is False


def test_auto_skip_not_treated_as_manual():
    # Auto-skipped via skip_keys; re-parse no longer auto-skips → must not stick.
    old = [_entry(skipped=True, skip_key="Ops")]
    new = [_entry()]
    _carry_manual_skips(old, new)
    assert new[0].skipped is False


def test_footer_contains_refresh_key():
    footer = _build_footer("date", 100)
    assert any("[r]efresh" in t.plain for t in footer)
