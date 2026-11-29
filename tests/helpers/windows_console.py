"""Run a command in a real Windows console of its own and type into it, as a person does.

For the one thing no captured stream can show: a passphrase asked for on the
terminal. `ssh-keygen` reads it from the console, not from standard input, so
a test that only replaces the streams never reaches it (finding F1 of the
owner's first use, 29 Nov 2026).

`run_in_console` starts this file as a script in a new, hidden console
(CREATE_NEW_CONSOLE). There the command and everything it starts, such as git
and ssh-keygen, have a console as in a command prompt. Each time the screen
shows a new "Enter passphrase", the next answer is put into the input buffer
of the console as key presses. Nothing is typed anywhere else, and nothing of
this touches the console of the caller.

Windows only. The console is hidden; it is the classic console host, not
Windows Terminal, and the keys come from this process, not from a keyboard.
"""

import json
import os
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

PROMPT = "Enter passphrase"


@dataclass
class Shown:
    """What the command did in its console."""
    code: int | None            # exit code; None if it had to be ended at the time limit
    prompts: int                # how often a passphrase was asked for and typed
    screen: str                 # what the console showed, one line per row of the screen

    @property
    def text(self) -> str:
        """The screen without any white space: the console breaks a long line wherever its width ends."""
        return "".join(self.screen.split())

    def at(self, words: str) -> int:
        """Where these words stand on the screen, white space aside. Raises ValueError if they do not."""
        return self.text.index("".join(words.split()))

    def has(self, words: str) -> bool:
        return "".join(words.split()) in self.text


def run_in_console(command, cwd, env=None, answers=(), timeout=240) -> Shown:
    """Run `command` in a new hidden console and type `answers`, one per passphrase prompt, each followed by Enter."""
    if os.name != "nt":
        raise RuntimeError("a Windows console exists on Windows only")
    with tempfile.TemporaryDirectory(prefix="factory-console-") as tmp:
        task, result = Path(tmp) / "task.json", Path(tmp) / "result.json"
        task.write_text(json.dumps({"command": [str(c) for c in command], "cwd": str(cwd), "answers": list(answers),
                                    "timeout": timeout, "result": str(result)}), encoding="utf-8")
        startup = subprocess.STARTUPINFO()
        startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startup.wShowWindow = 0                                  # SW_HIDE
        subprocess.run([sys.executable, str(Path(__file__).resolve()), str(task)], env=env, timeout=timeout + 60,
                       creationflags=subprocess.CREATE_NEW_CONSOLE, startupinfo=startup)
        if not result.is_file():
            raise RuntimeError("the console of the test wrote no result; no console could be made here")
        found = json.loads(result.read_text(encoding="utf-8"))
    if "error" in found:
        raise RuntimeError(f"the console of the test failed: {found['error']}")
    return Shown(found["code"], found["prompts"], found["screen"])


# ------------------------------------------------------------ inside the console

def _drive(task_file: str) -> None:
    import ctypes
    from ctypes import wintypes

    task = json.loads(Path(task_file).read_text(encoding="utf-8"))
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32.CreateFileW.restype = wintypes.HANDLE
    read_write, share, existing = 0x80000000 | 0x40000000, 3, 3
    conin = kernel32.CreateFileW("CONIN$", read_write, share, None, existing, 0, None)
    conout = kernel32.CreateFileW("CONOUT$", read_write, share, None, existing, 0, None)

    class Coord(ctypes.Structure):
        _fields_ = [("X", wintypes.SHORT), ("Y", wintypes.SHORT)]

    class KeyEvent(ctypes.Structure):
        _fields_ = [("bKeyDown", wintypes.BOOL), ("wRepeatCount", wintypes.WORD), ("wVirtualKeyCode", wintypes.WORD),
                    ("wVirtualScanCode", wintypes.WORD), ("UnicodeChar", wintypes.WCHAR), ("dwControlKeyState", wintypes.DWORD)]

    class InputRecord(ctypes.Structure):
        class Event(ctypes.Union):
            _fields_ = [("KeyEvent", KeyEvent), ("pad", ctypes.c_byte * 16)]
        _fields_ = [("EventType", wintypes.WORD), ("Event", Event)]

    class Rect(ctypes.Structure):
        _fields_ = [("Left", wintypes.SHORT), ("Top", wintypes.SHORT), ("Right", wintypes.SHORT), ("Bottom", wintypes.SHORT)]

    class BufferInfo(ctypes.Structure):
        _fields_ = [("dwSize", Coord), ("dwCursorPosition", Coord), ("wAttributes", wintypes.WORD),
                    ("srWindow", Rect), ("dwMaximumWindowSize", Coord)]

    def screen() -> str:
        info = BufferInfo()
        kernel32.GetConsoleScreenBufferInfo(conout, ctypes.byref(info))
        width, rows = info.dwSize.X, info.dwCursorPosition.Y + 1
        buffer = ctypes.create_unicode_buffer(width * rows + 1)
        read = wintypes.DWORD()
        kernel32.ReadConsoleOutputCharacterW(conout, buffer, width * rows, Coord(0, 0), ctypes.byref(read))
        text = buffer.value
        return "\n".join(text[i:i + width].rstrip() for i in range(0, len(text), width))

    def type_keys(text: str) -> None:
        for char in text:
            virtual = 0x0D if char == "\r" else (user32.VkKeyScanW(ord(char)) & 0xFF)
            for down in (1, 0):
                record = InputRecord()
                record.EventType = 1                             # KEY_EVENT
                record.Event.KeyEvent = KeyEvent(down, 1, virtual, 0, char, 0)
                written = wintypes.DWORD()
                kernel32.WriteConsoleInputW(conin, ctypes.byref(record), 1, ctypes.byref(written))
            time.sleep(0.02)

    try:
        answers = list(task["answers"])
        child = subprocess.Popen(task["command"], cwd=task["cwd"])
        prompts, deadline = 0, time.time() + task["timeout"]
        while child.poll() is None and time.time() < deadline:
            if screen().count(PROMPT) > prompts and prompts < len(answers):
                time.sleep(0.5)                                  # the prompt is shown before the reading starts
                type_keys(answers[prompts] + "\r")
                prompts += 1
            time.sleep(0.3)
        code = child.poll()
        if code is None:
            child.kill()
        found = {"code": code, "prompts": prompts, "screen": screen()}
    except BaseException as exc:                                 # the caller sees why, the console is gone by then
        found = {"error": f"{type(exc).__name__}: {exc}"}
    Path(task["result"]).write_text(json.dumps(found), encoding="utf-8")


if __name__ == "__main__":
    _drive(sys.argv[1])
