from __future__ import annotations
import sys
import shutil
from rich.console import Console
from rich.text import Text

# Windows arrow key scan codes (preceded by \x00 or \xe0)
_WIN32_SPECIAL: dict[str, str] = {
    'H': 'up',
    'P': 'down',
    'K': 'left',
    'M': 'right',
    'G': 'home',
    'O': 'end',
    'R': 'insert',
    'S': 'delete',
    '\x49': 'pageup',
    '\x51': 'pagedown',
}


def read_key() -> str:
    """Block until one keypress and return a normalised key name.

    Returns 'up', 'down', 'enter', 'escape', 'backspace', 'c-c', or the
    character itself for printable keys.
    """
    if sys.platform == "win32":
        return _read_key_win32()
    return _read_key_pt()


def _read_key_win32() -> str:
    import msvcrt
    ch = msvcrt.getwch()
    if ch in ('\x00', '\xe0'):          # special key prefix (arrows, F-keys, …)
        ch2 = msvcrt.getwch()
        return _WIN32_SPECIAL.get(ch2, f'special:{ord(ch2)}')
    if ch == '\r':   return 'enter'
    if ch == '\n':   return 'enter'
    if ch == '\x1b': return 'escape'
    if ch == '\x08': return 'backspace'
    if ch == '\x7f': return 'backspace'
    if ch == '\x03': return 'c-c'
    if ch == '\x04': return 'c-d'
    if ch == '\x13': return 'c-s'
    return ch


def _read_key_pt() -> str:
    """Fallback for non-Windows: use prompt_toolkit."""
    from prompt_toolkit.input import create_input
    inp = create_input()
    with inp.raw_mode():
        while True:
            keys = inp.read_keys()
            if keys:
                key_obj = keys[0].key
                # key_obj may be a Keys enum or a plain str character
                try:
                    key_str = key_obj.value
                except AttributeError:
                    key_str = key_obj
                _NORMALIZE = {
                    'c-m': 'enter', 'c-j': 'enter',
                    'c-h': 'backspace', 'c-?': 'backspace',
                    '\r': 'enter', '\n': 'enter',
                    '\x1b': 'escape', '\x7f': 'backspace',
                }
                return _NORMALIZE.get(key_str, key_str)


def read_text_field(prompt_str: str, default: str = "", nav_keys: bool = False) -> str | None:
    """Read a line of text with basic editing support.

    The cursor must already be positioned (via move_cursor) before calling.

    When nav_keys=True, up/down arrow keys and ctrl+s return the strings
    "up", "down", or "c-s" instead of being consumed silently.
    Returns the entered string, None (ESC), or a nav key string.
    """
    if sys.platform == "win32":
        return _read_text_field_win32(default, nav_keys=nav_keys)
    return _read_text_field_pt(default)


def _read_text_field_win32(default: str, nav_keys: bool = False) -> str | None:
    import msvcrt
    buf = list(default)
    # Show the default value in place (cursor is already positioned)
    sys.stdout.write(default)
    sys.stdout.flush()

    while True:
        ch = msvcrt.getwch()
        if ch == '\r':                  # Enter
            return ''.join(buf).strip()
        if ch == '\x1b':                # ESC
            return None
        if ch == '\x13' and nav_keys:   # Ctrl+S
            return 'c-s'
        if ch in ('\x08', '\x7f'):      # Backspace
            if buf:
                buf.pop()
                sys.stdout.write('\b \b')
                sys.stdout.flush()
        elif ch in ('\x00', '\xe0'):    # Arrow / special
            ch2 = msvcrt.getwch()
            if nav_keys and ch2 == 'H':     # Up arrow
                return 'up'
            if nav_keys and ch2 == 'P':     # Down arrow
                return 'down'
            # Otherwise consume and ignore
        elif ch.isprintable():
            buf.append(ch)
            sys.stdout.write(ch)
            sys.stdout.flush()


def _read_text_field_pt(default: str) -> str | None:
    """Fallback for non-Windows."""
    from prompt_toolkit import prompt as pt_prompt
    from prompt_toolkit.key_binding import KeyBindings

    kb = KeyBindings()

    @kb.add("escape")
    def _esc(event):
        event.app.current_buffer.text = "\x00ESC\x00"
        event.app.exit(result="\x00ESC\x00")

    try:
        result = pt_prompt("", default=default, key_bindings=kb)
        if result == "\x00ESC\x00":
            return None
        return result.strip()
    except (EOFError, KeyboardInterrupt):
        return None


def move_cursor(row: int, col: int) -> None:
    """Move terminal cursor to 1-based (row, col)."""
    sys.stdout.write(f"\033[{row};{col}H")
    sys.stdout.flush()


def clear_screen() -> None:
    sys.stdout.write("\033[2J\033[H")
    sys.stdout.flush()


def render_overlay(
    console: Console,
    bg_lines: list[Text],
    overlay_lines: list[Text],
) -> tuple[int, int]:
    """Clear screen and render background + centred overlay in one pass.

    The background is trimmed to avoid terminal scrolling.  The overlay is
    merged into the output stream using Text.assemble() — no ANSI cursor
    repositioning during rendering.

    Returns (ol_start_row, ol_start_col) — **1-based** — suitable for a
    subsequent move_cursor() call to position the cursor inside the overlay.
    """
    term_cols, term_rows = shutil.get_terminal_size()

    ol_h = len(overlay_lines)
    ol_w = max((len(l.plain) for l in overlay_lines), default=40)
    ol_w = min(ol_w, term_cols - 4)

    # Limit background to avoid scrolling (leave 2 spare rows at bottom).
    bg_limit = max(term_rows - 2, ol_h + 4)
    effective_bg = bg_lines[:min(len(bg_lines), bg_limit)]
    bg_h = len(effective_bg)

    # Centre overlay vertically in the (limited) background.
    # Horizontally: centre within the content area (width of the widest background line),
    # so the overlay stays over the content rather than the full terminal.
    ol_start = max(0, (bg_h - ol_h) // 2)
    content_width = max((len(l.plain) for l in effective_bg), default=term_cols)
    ol_col = max(0, (content_width - ol_w) // 2)

    clear_screen()

    ol_idx = 0
    total = max(bg_h, ol_start + ol_h)
    for i in range(total):
        if ol_start <= i < ol_start + ol_h and ol_idx < ol_h:
            row = Text.assemble((" " * ol_col, ""), overlay_lines[ol_idx])
            console.print(row)
            ol_idx += 1
        elif i < bg_h:
            console.print(effective_bg[i])
        else:
            console.print()

    sys.stdout.flush()
    # Return 1-based positions for the overlay top-left corner.
    return ol_start + 1, ol_col + 1
