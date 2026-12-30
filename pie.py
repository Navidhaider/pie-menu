"""Hold a key, point at a slice, let go. A small pie menu for Windows (standard library only)."""
import ctypes
import json
import math
import os
import queue
import shutil
import subprocess
import sys
import threading
import tkinter as tk
from ctypes import wintypes
from pathlib import Path
from tkinter import filedialog, messagebox

from settings import open_settings

HERE = Path(__file__).resolve().parent
CONFIG = HERE / "menu.json"
SIZE, DEAD, INNER, OUTER = 560, 46, 140, 262
GLASS = "#010203"  # this colour is made see-through
FILL, HOVER, LINE, TEXT = "#141a33", "#4b2fbf", "#4ff3ff", "#ffffff"
NAMED_KEYS = {"`": 0xC0, "capslock": 0x14, "tab": 0x09, "space": 0x20, "pause": 0x13,
              "insert": 0x2D, "scrolllock": 0x91, **{f"f{n}": 0x6F + n for n in range(1, 25)}}


MOUSE_BUTTONS = {"mouse4": 1, "mouse5": 2}  # the back and forward side buttons
mouse_held = False
enabled = True  # turned on and off with the "toggle" keys


def fills_screen(window, screen):
    return (window[0] <= screen[0] and window[1] <= screen[1]
            and window[2] >= screen[2] and window[3] >= screen[3])


def game_running():
    """True when the program in front covers a whole screen, as games do."""
    user32 = ctypes.windll.user32
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.MonitorFromWindow.restype = wintypes.HMONITOR
    window = user32.GetForegroundWindow()
    if not window:
        return False
    name = ctypes.create_unicode_buffer(64)
    user32.GetClassNameW(wintypes.HWND(window), name, 64)
    if name.value in ("Progman", "WorkerW", "Shell_TrayWnd"):  # the desktop and taskbar
        return False
    # an ordinary maximised window has a title bar; a full screen game does not
    if user32.IsZoomed(wintypes.HWND(window)) and user32.GetWindowLongW(wintypes.HWND(window), -16) & 0x00C00000 == 0x00C00000:
        return False

    class MONITORINFO(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("monitor", wintypes.RECT),
                    ("work", wintypes.RECT), ("flags", wintypes.DWORD)]

    info = MONITORINFO()
    info.size = ctypes.sizeof(info)
    rect = wintypes.RECT()
    user32.GetMonitorInfoW(wintypes.HMONITOR(user32.MonitorFromWindow(wintypes.HWND(window), 2)),
                           ctypes.byref(info))
    user32.GetWindowRect(wintypes.HWND(window), ctypes.byref(rect))
    screen = info.monitor
    return fills_screen((rect.left, rect.top, rect.right, rect.bottom),
                        (screen.left, screen.top, screen.right, screen.bottom))


def listen_mouse(button, events):
    """Own thread: take over one side button, except while a game is in front."""
    user32 = ctypes.windll.user32
    result = ctypes.c_ssize_t
    hook_type = ctypes.WINFUNCTYPE(result, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
    user32.CallNextHookEx.restype = result
    user32.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
    user32.SetWindowsHookExW.restype = wintypes.HHOOK
    user32.SetWindowsHookExW.argtypes = [ctypes.c_int, hook_type, wintypes.HINSTANCE, wintypes.DWORD]
    ctypes.windll.kernel32.GetModuleHandleW.restype = wintypes.HMODULE

    class MOUSE(ctypes.Structure):
        _fields_ = [("point", wintypes.POINT), ("data", wintypes.DWORD), ("flags", wintypes.DWORD),
                    ("time", wintypes.DWORD), ("extra", ctypes.c_size_t)]

    def on_mouse(code, wparam, lparam):
        global mouse_held
        if code == 0 and wparam in (0x020B, 0x020C):  # side button down or up
            if MOUSE.from_address(lparam).data >> 16 == button:
                if wparam == 0x020B and enabled and not game_running():
                    mouse_held = True
                    events.put("down")
                    return 1  # swallow it, so the program below does not go back or forward
                if wparam == 0x020C and mouse_held:
                    mouse_held = False
                    return 1
        return user32.CallNextHookEx(None, code, wparam, lparam)

    callback = hook_type(on_mouse)
    if not user32.SetWindowsHookExW(14, callback, ctypes.windll.kernel32.GetModuleHandleW(None), 0):
        events.put("busy")
        return
    message = wintypes.MSG()
    while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
        pass


def load_config():
    if not CONFIG.exists():
        shutil.copy(HERE / "menu.example.json", CONFIG)
    with open(CONFIG, encoding="utf-8-sig") as handle:
        return json.load(handle)


# Show the folder in an Explorer window that is already there: one that has it open,
# otherwise the one used last.
FIND_FOLDER = (
    "$s = New-Object -ComObject Shell.Application; $all = @($s.Windows()); $hit = $null; "
    "foreach ($w in $all) { try { "
    "if ($w.Document.Folder.Self.Path -eq $env:PIE_FOLDER) { $hit = $w; break } } catch {} }; "
    "if (-not $hit) { $hit = $all | Where-Object { $_.HWND -eq $env:PIE_WINDOW } | Select-Object -First 1; "
    "if ($hit) { $hit.Navigate2($env:PIE_FOLDER) } }; "
    "if ($hit) { $hit.HWND }"
)


def last_explorer():
    """The Explorer window nearest the front, or 0."""
    find = ctypes.windll.user32.FindWindowW
    find.restype = wintypes.HWND
    return find("CabinetWClass", None) or 0


def log(text):
    try:
        with open(HERE / "pie.log", "a", encoding="utf-8") as f:
            f.write(text + "\n")
    except OSError:
        pass


def show_open_folder(path):
    """Show the folder in an open Explorer window. False if there is no window to use."""
    try:
        result = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", FIND_FOLDER],
                                env={**os.environ, "PIE_FOLDER": path, "PIE_WINDOW": str(last_explorer())}, capture_output=True, text=True,
                                timeout=6, creationflags=0x08000000)
        found = result.stdout.split()
        log(f"look for {path}: found={found} code={result.returncode} error={result.stderr[:300]!r}")
        if not found:
            return False
        window = wintypes.HWND(int(found[0]))
        user32 = ctypes.windll.user32
        if user32.IsIconic(window):
            user32.ShowWindow(window, 9)  # restore a minimised window
        user32.keybd_event(0x12, 0, 0, 0)  # a tap of Alt lets Windows switch windows
        user32.keybd_event(0x12, 0, 2, 0)
        shown = bool(user32.SetForegroundWindow(window))
        log(f"brought to front: {shown}")
        return shown
    except Exception as error:
        log(f"failed: {error!r}")
        return False


def add_folder():
    """Pick a folder in a window and save it in the "My folders" slice."""
    path = filedialog.askdirectory(title="Choose a folder for the pie menu")
    if not path:
        return
    path = os.path.normpath(path)
    config = load_config()
    group = next((g for g in config["groups"] if g["label"] == "My folders"), None)
    if group is None:
        group = {"label": "My folders", "items": []}
        config["groups"].append(group)
    name = Path(path).name or path
    group["items"].append({"label": name, "open": path})
    CONFIG.write_text(json.dumps(config, indent=2), encoding="utf-8")
    messagebox.showinfo("Pie menu", f"Added {name} to My folders.")


def key_code(name):
    name = str(name).lower()
    if name in NAMED_KEYS:
        return NAMED_KEYS[name]
    if len(name) == 1 and name.isalnum():
        return ord(name.upper())
    raise ValueError(f"Unknown key in menu.json: {name}")


MODIFIERS = {"alt": 1, "ctrl": 2, "shift": 4}


def key_combo(name):
    """Split "ctrl+shift+alt+w" into (modifier flags, key code)."""
    *held, key = str(name).lower().split("+")
    flags = 0
    for part in held:
        if part not in MODIFIERS:
            raise ValueError(f"Unknown key in menu.json: {name}")
        flags |= MODIFIERS[part]
    return flags, key_code(key)


def pick(dx, dy, groups, current):
    """Return (group, item) under the pointer. Either can be None."""
    dist = math.hypot(dx, dy)
    if dist < DEAD or not groups:
        return None, None
    angle = math.degrees(math.atan2(dx, -dy)) % 360  # 0 is up, clockwise
    width = 360 / len(groups)
    if dist <= INNER:
        return int(((angle + width / 2) % 360) // width), None
    if current is None:
        return None, None
    if dist > OUTER:  # outside the wheel nothing is picked
        return current, None
    start, step = fan(current, groups)
    offset = (angle - start) % 360
    index = int(offset // step)
    return current, index if index < len(groups[current]["items"]) else None


def fan(group, groups):
    """Start angle and width of one item in the outer ring of a group."""
    count = max(len(groups[group]["items"]), 1)
    step = min(46, 300 / count)
    return group * 360 / len(groups) - step * count / 2, step


class PieMenu:
    def __init__(self, root):
        self.root = root
        self.window = tk.Toplevel(root)
        self.window.withdraw()
        self.window.overrideredirect(True)
        self.window.attributes("-topmost", True)
        self.window.attributes("-transparentcolor", GLASS)
        self.canvas = tk.Canvas(self.window, width=SIZE, height=SIZE, bg=GLASS, highlightthickness=0)
        self.canvas.pack()
        self.groups, self.group, self.item, self.open = [], None, None, False
        self.new_window_key = 0x11  # either Ctrl

    def cursor(self):
        point = wintypes.POINT()
        ctypes.windll.user32.GetCursorPos(ctypes.byref(point))
        return point.x, point.y

    def show(self, key):
        if self.open:
            return
        try:
            self.groups = load_config()["groups"]  # read every time, so edits apply at once
        except Exception as error:
            messagebox.showerror("Pie menu", f"menu.json has a mistake:\n{error}")
            return
        x, y = self.cursor()
        metric = ctypes.windll.user32.GetSystemMetrics
        left, top, width, height = metric(76), metric(77), metric(78), metric(79)
        px = min(max(x - SIZE // 2, left), left + width - SIZE)
        py = min(max(y - SIZE // 2, top), top + height - SIZE)
        self.centre = (px + SIZE // 2, py + SIZE // 2)
        self.group = self.item = None
        self.open = True
        self.new_window = False
        self.draw()
        self.window.geometry(f"{SIZE}x{SIZE}+{px}+{py}")
        self.window.deiconify()
        self.window.lift()
        self.track(key)

    def track(self, key):
        user32 = ctypes.windll.user32
        if user32.GetAsyncKeyState(0x1B) & 0x8000:  # Esc cancels
            return self.close()
        held = mouse_held if key is None else bool(user32.GetAsyncKeyState(key) & 0x8000)
        ctrl = bool(user32.GetAsyncKeyState(self.new_window_key) & 0x8000)
        if held and ctrl != self.new_window:
            self.new_window = ctrl
            self.draw()
        x, y = self.cursor()
        group, item = pick(x - self.centre[0], y - self.centre[1], self.groups, self.group)
        if (group is not None or item is None) and (group, item) != (self.group, self.item):
            if group is None and math.hypot(x - self.centre[0], y - self.centre[1]) > DEAD:
                group = self.group
            self.group, self.item = group, item
            self.draw()
        if held:
            self.root.after(15, self.track, key)
            return
        chosen = None
        if self.group is not None and self.item is not None:
            chosen = self.groups[self.group]["items"][self.item]
        self.close()
        if chosen:
            self.run(chosen, self.new_window or ctrl)

    def close(self):
        self.open = False
        self.window.withdraw()

    def run(self, entry, new_window=False):
        label = entry.get("label", "this")
        log(f"chose {label}, ctrl={new_window}")
        if entry.get("action") == "quit":
            self.root.destroy()
            return
        if entry.get("action") == "settings":
            open_settings(self.root)
            return
        if entry.get("action") == "add":
            add_folder()
            return
        if entry.get("confirm") and not messagebox.askyesno("Pie menu", f"Run {label}?"):
            return
        target = CONFIG if entry.get("action") == "edit" else entry.get("open", "")
        target = os.path.expanduser(os.path.expandvars(str(target)))
        folder = None
        if "://" not in target:
            path = Path(target) if os.path.isabs(target) else (HERE / target).resolve()
            if not path.exists():
                messagebox.showerror("Pie menu", f"{label}: not found\n{path}")
                return
            target, folder = str(path), str(path.parent)
            if path.is_dir() and not new_window and show_open_folder(target):
                return
        result = ctypes.windll.shell32.ShellExecuteW(None, "open", target, None, folder, 1)
        if result <= 32:
            messagebox.showerror("Pie menu", f"Windows could not open {label}.")

    def sector(self, r0, r1, start, end, label, lit, size):
        c = SIZE / 2
        steps = max(int((end - start) / 4), 2)
        angles = [math.radians(start + (end - start) * i / steps) for i in range(steps + 1)]
        points = [(c + r1 * math.sin(a), c - r1 * math.cos(a)) for a in angles]
        points += [(c + r0 * math.sin(a), c - r0 * math.cos(a)) for a in reversed(angles)]
        self.canvas.create_polygon(points, fill=HOVER if lit else FILL, outline=LINE, width=2 if lit else 1)
        middle, radius = math.radians((start + end) / 2), (r0 + r1) / 2
        self.canvas.create_text(c + radius * math.sin(middle), c - radius * math.cos(middle), text=label,
                                fill=TEXT, width=(r1 - r0) - 24, justify="center",
                                font=("Segoe UI", size, "bold"))

    def draw(self):
        self.canvas.delete("all")
        width = 360 / len(self.groups)
        for g, group in enumerate(self.groups):
            self.sector(DEAD, INNER, g * width - width / 2, g * width + width / 2,
                        group["label"], g == self.group, 10)
        if self.group is not None:
            start, step = fan(self.group, self.groups)
            for i, entry in enumerate(self.groups[self.group]["items"]):
                self.sector(INNER + 6, OUTER, start + i * step, start + (i + 1) * step,
                            entry["label"], i == self.item, 9)
        c = SIZE / 2
        self.canvas.create_oval(c - DEAD + 4, c - DEAD + 4, c + DEAD - 4, c + DEAD - 4, fill=FILL, outline=LINE)
        self.canvas.create_text(c, c, text="New\nwindow" if self.new_window else "Cancel", fill=TEXT, justify="center", font=("Segoe UI", 9))


def listen(key, flags, events):
    """Own thread: claim the key so it is not typed into other programs."""
    user32 = ctypes.windll.user32
    if not user32.RegisterHotKey(None, 1, 0x4000 | flags, key):
        events.put("busy")
        return
    if not flags:
        user32.RegisterHotKey(None, 2, 0x4002, key)  # also when Ctrl is pressed first
    message = wintypes.MSG()
    while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
        if message.message == 0x0312:
            events.put("down")


def notify(root, text):
    """A small message in the bottom right corner that goes away by itself."""
    note = tk.Toplevel(root)
    note.overrideredirect(True)
    note.attributes("-topmost", True)
    tk.Label(note, text=text, bg=FILL, fg=TEXT, font=("Segoe UI", 11, "bold"), padx=18, pady=12,
             highlightthickness=1, highlightbackground=LINE).pack()
    note.update_idletasks()
    x = note.winfo_screenwidth() - note.winfo_reqwidth() - 24
    y = note.winfo_screenheight() - note.winfo_reqheight() - 72
    note.geometry(f"+{x}+{y}")
    note.after(2000, note.destroy)


def listen_toggle(flags, key, events):
    """Own thread: wait for the keys that turn the menu on and off."""
    user32 = ctypes.windll.user32
    if not user32.RegisterHotKey(None, 3, 0x4000 | flags, key):
        events.put("no toggle")
        return
    message = wintypes.MSG()
    while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
        if message.message == 0x0312:
            events.put("toggle")


def main():
    if os.name != "nt":
        sys.exit("This tool runs on Windows.")
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass
    root = tk.Tk()
    root.withdraw()
    try:
        config = load_config()
        name = str(config.get("key", "mouse5")).lower()
        button = MOUSE_BUTTONS.get(name)
        flags, key = (0, None) if button else key_combo(name)
        toggle = str(config.get("toggle", "")).lower()
        toggle_keys = key_combo(toggle) if toggle else None
    except Exception as error:
        messagebox.showerror("Pie menu", f"menu.json has a mistake:\n{error}")
        return
    menu = PieMenu(root)
    if flags & MODIFIERS["ctrl"]:
        menu.new_window_key = 0xA3  # the combo already holds Ctrl, so use the right Ctrl key
    events = queue.Queue()
    if button:
        # only one copy may take the mouse button
        ctypes.windll.kernel32.CreateMutexW(None, False, "PieMenuMouse")
        if ctypes.windll.kernel32.GetLastError() == 183:
            messagebox.showerror("Pie menu", "The menu is already running.")
            return
        threading.Thread(target=listen_mouse, args=(button, events), daemon=True).start()
    else:
        threading.Thread(target=listen, args=(key, flags, events), daemon=True).start()
    log(f"started with {name}, toggle {toggle or 'none'}")
    if toggle_keys:
        global enabled
        enabled = False  # the button works as normal until it is turned on
        threading.Thread(target=listen_toggle, args=(*toggle_keys, events), daemon=True).start()
        notify(root, f"Pie menu is ready. Press {toggle.title()} to turn it on.")

    def poll():
        global enabled
        while not events.empty():
            event = events.get()
            if event == "toggle":
                enabled = not enabled
                log(f"enabled: {enabled}")
                notify(root, "Pie menu ON" if enabled else "Pie menu OFF")
                continue
            if event == "no toggle":
                enabled = True
                messagebox.showwarning("Pie menu", f"{toggle} is taken by another program. The menu stays on.")
                continue
            if event == "busy":
                messagebox.showerror("Pie menu", "That key is already taken. Is the menu already running?")
                root.destroy()
                return
            if enabled:
                menu.show(key)
        root.after(20, poll)

    poll()
    root.mainloop()


if __name__ == "__main__":
    main()
