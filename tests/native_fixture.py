"""A non-activating, off-screen Win32 test form. Only used on Windows."""

from __future__ import annotations

import sys


def run(title: str) -> None:
    import win32api
    import win32con as c
    import win32gui as g

    module = win32api.GetModuleHandle(None)
    controls: dict[int, int] = {}

    def handle(hwnd, msg, wp, lp):
        if msg == c.WM_COMMAND and (wp & 0xFFFF) == 104:
            name = g.GetWindowText(controls[102])
            checked = g.SendMessage(controls[103], c.BM_GETCHECK, 0, 0)
            g.SetWindowText(controls[105], f"Ready {name} {int(checked)}")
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
        c.WS_EX_TOOLWINDOW | c.WS_EX_NOACTIVATE,
        wc.lpszClassName,
        title,
        c.WS_OVERLAPPEDWINDOW,
        -30000,
        -30000,
        520,
        310,
        0,
        0,
        module,
        None,
    )
    for ident, kind, text, style, x, y, w, h in [
        (101, "STATIC", "Trip name", 0, 15, 20, 110, 28),
        (102, "EDIT", "", c.WS_TABSTOP | c.WS_BORDER | c.ES_AUTOHSCROLL, 135, 20, 300, 28),
        (103, "BUTTON", "Add a map", c.BS_AUTOCHECKBOX | c.WS_TABSTOP, 135, 70, 180, 30),
        (104, "BUTTON", "Preview", c.BS_PUSHBUTTON | c.WS_TABSTOP, 135, 120, 130, 30),
        (105, "STATIC", "Waiting", 0, 135, 174, 260, 26),
        (106, "EDIT", "", c.WS_TABSTOP | c.ES_PASSWORD | c.WS_BORDER, 135, 210, 210, 24),
    ]:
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
    g.ShowWindow(root, c.SW_SHOWNOACTIVATE)
    g.UpdateWindow(root)
    print("ready", flush=True)
    g.PumpMessages()


if __name__ == "__main__":
    run(sys.argv[1])
