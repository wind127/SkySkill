"""A small, local-only Win32 practice app with a non-activating mode for tests."""

from __future__ import annotations

import os
import re
import sys

TITLE = "SkySkill Trip Planner"
DEFAULT_GUI_FONT = 17


def run(title: str = TITLE, *, fixture: bool = False) -> None:
    from .native import _windows

    if not fixture:
        _windows()
    import win32api
    import win32con as c
    import win32gui as g

    module = win32api.GetModuleHandle(None)
    controls: dict[int, int] = {}

    def handle(hwnd, msg, wp, lp):
        if msg == c.WM_COMMAND and (wp & 0xFFFF) == 104:
            name = g.GetWindowText(controls[102])
            checked = g.SendMessage(controls[103], c.BM_GETCHECK, 0, 0)
            result = (
                f"Ready {name} {int(checked)}"
                if fixture
                else f"Ready: {name} · {'Map included' if checked else 'No map'}"
            )
            g.SetWindowText(controls[105], result)
            return 0
        if msg == c.WM_DESTROY:
            g.PostQuitMessage(0)
            return 0
        return g.DefWindowProc(hwnd, msg, wp, lp)

    wc = g.WNDCLASS()
    wc.hInstance = module
    wc.lpszClassName = "SkySkillFixture"
    wc.lpfnWndProc = handle
    wc.hbrBackground = c.COLOR_WINDOW + 1
    g.RegisterClass(wc)
    root = g.CreateWindowEx(
        c.WS_EX_TOOLWINDOW | c.WS_EX_NOACTIVATE if fixture else 0,
        wc.lpszClassName,
        title,
        c.WS_OVERLAPPEDWINDOW,
        -30000 if fixture else 250,
        -30000 if fixture else 180,
        520,
        310,
        0,
        0,
        module,
        None,
    )
    widgets = [
        (101, "STATIC", "Trip name", 0, 15, 20, 110, 28),
        (102, "EDIT", "", c.WS_TABSTOP | c.WS_BORDER | c.ES_AUTOHSCROLL, 135, 20, 300, 28),
        (103, "BUTTON", "Add a map", c.BS_AUTOCHECKBOX | c.WS_TABSTOP, 135, 70, 180, 30),
        (104, "BUTTON", "Preview", c.BS_PUSHBUTTON | c.WS_TABSTOP, 135, 120, 130, 30),
        (105, "STATIC", "Waiting", 0, 135, 174, 360, 26),
    ]
    if fixture:
        # Empty test control, useful for checking mask bounds. Never shown in practice.
        widgets.append(
            (106, "EDIT", "", c.WS_TABSTOP | c.ES_PASSWORD | c.WS_BORDER, 135, 210, 210, 24)
        )
    else:
        widgets.append(
            (107, "STATIC", "Offline practice  /  Result AutomationId 105", 0, 15, 221, 465, 23)
        )
    for ident, kind, text, style, x, y, w, h in widgets:
        controls[ident] = g.CreateWindowEx(
            0,
            kind,
            text,
            c.WS_CHILD | c.WS_VISIBLE | style,
            x,
            y,
            w,
            h,
            root,
            ident,
            module,
            None,
        )
        if not fixture:
            g.SendMessage(controls[ident], c.WM_SETFONT, g.GetStockObject(DEFAULT_GUI_FONT), 1)
    g.ShowWindow(root, c.SW_SHOWNOACTIVATE if fixture else c.SW_SHOW)
    g.UpdateWindow(root)
    if fixture:
        print(os.getpid(), flush=True)
    g.PumpMessages()


if __name__ == "__main__":
    if len(sys.argv) == 2 and re.fullmatch(r"SkySkill native [0-9a-f]{32}", sys.argv[1]):
        run(sys.argv[1], fixture=True)
    elif len(sys.argv) == 1:
        run()
    else:
        raise SystemExit("Invalid practice window arguments.")
