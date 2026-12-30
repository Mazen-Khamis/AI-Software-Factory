"""The port of `factory serve`: one server per port, and who holds a port that is taken (IR-025, issue #152).

Windows lets two sockets listen on the same address when both ask for SO_REUSEADDR, which `http.server` does: the browser
then shows the older server. So the server asks for exclusive use there. On Linux SO_REUSEADDR only means that a restart
right after a stop can bind; a second listener is refused all the same.

Nothing here stops a process. The message says how the human does.
"""

from __future__ import annotations

import errno
import http.client
import os
import re
import socket
import subprocess
import sys
from pathlib import Path

from factory import shell
from factory.application.errors import Environment, action

HOST = "127.0.0.1"                              # never another address: the server is for one person on one machine
WINDOWS = sys.platform == "win32"
ASK_TIMEOUT = 2.0                               # seconds the holder of the port has to answer
NETSTAT_TIMEOUT = 15.0
# The titles of the page of every command center since v0.2.0; it answers from a file, however long the records take to read.
FACTORY_TITLE = re.compile(r"<title>(?:Factory|SYNAPT)\W+command center</title>", re.IGNORECASE)
LISTENING = "0A"                                # the state of a listening socket in /proc/net/tcp
LOOPBACK_AND_ANY = ("0100007F", "0" * 8, "0" * 32)


def claim(listener: socket.socket, windows: bool = WINDOWS) -> None:
    """The option that keeps a second server off the port, set before the socket is bound."""
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE if windows else socket.SO_REUSEADDR, 1)


def problem(port: int, exc: OSError) -> Environment:
    """Why the port cannot be bound, and what the human can do: who holds it, or what the system said."""
    page = _page_of(port)
    another = f"--port {port + 1 if port < 65535 else port - 1}"
    if page is None and exc.errno != errno.EADDRINUSE:
        return Environment("port_not_usable", f"the port {port} on {HOST} cannot be used: {exc}", action(f"name another port, as in {another}"))
    pids = holders(port)
    who = f"by the process with the PID {' and the PID '.join(map(str, pids))}" if pids else "by a process whose PID could not be found"
    text = f"the port {port} on {HOST} is already in use {who}. No server was started, no passphrase was asked and no session was opened."
    if page and FACTORY_TITLE.search(page):
        return Environment("port_not_usable", f"{text}\n{_stop_a_factory_server(port, pids)}",
                           action(f"press Ctrl+C in the window of the running factory server, then run this command again; or add {another}"))
    return Environment("port_not_usable", f"{text}\n{_look_at_another_program(pids)}",
                       action(f"add {another} to this command, or close the program that holds the port {port}"))


def _stop_a_factory_server(port: int, pids: list[int]) -> str:
    kill = " and ".join(shell.in_words(f"taskkill /PID {pid} /F" if WINDOWS else f"kill {pid}") for pid in pids)
    last_resort = (f"Only if that window is gone: {kill}. " if kill else "Only if that window is gone, end its process. ")
    return (f"It is a factory server; it answers at http://{HOST}:{port}/. To stop it, press Ctrl+C in the window it runs in: it then "
            "ends its sessions and pauses its running plans.\n"
            f"{last_resort}That can leave a plan without a recorded pause ({shell.in_words('factory plan run PLAN')} goes on from there) and a session open "
            f"until its time runs out ({shell.in_words('factory session close')}, in each project, ends it).")


def _look_at_another_program(pids: list[int]) -> str:
    look = " and ".join(shell.in_words(f'tasklist /FI "PID eq {pid}"' if WINDOWS else f"ps -p {pid}") for pid in pids)
    return ("It did not answer as a factory server; a factory server that still waits for a passphrase does not answer either."
            + (f" To see which program it is: {look}" if look else ""))


def _page_of(port: int) -> str | None:
    """The first part of the page the holder of the port serves: None if nobody listens, empty if the answer is no page."""
    connection = http.client.HTTPConnection(HOST, port, timeout=ASK_TIMEOUT)
    try:
        connection.connect()
    except OSError:
        return None
    try:
        connection.request("GET", "/")
        return connection.getresponse().read1(16 * 1024).decode("utf-8", errors="replace")
    except (OSError, http.client.HTTPException):
        return ""
    finally:
        connection.close()


def holders(port: int) -> list[int]:
    """The PIDs of the processes that listen on the port of the loopback address; empty if they cannot be found."""
    if not WINDOWS:
        return pids_of_proc(port)
    netstat = Path(os.environ.get("SYSTEMROOT", r"C:\Windows")) / "System32" / "netstat.exe"
    try:
        done = subprocess.run([str(netstat), "-ano"], stdin=subprocess.DEVNULL, capture_output=True, timeout=NETSTAT_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired):
        return []
    return pids_of_netstat(done.stdout, port)


def pids_of_netstat(output: bytes, port: int) -> list[int]:
    """The listeners in the output of `netstat -ano`. The word for the state depends on the language of Windows, so a
    listener is known by its remote address, whose port is 0."""
    here = {f"{address}:{port}".encode() for address in (HOST, "0.0.0.0", "[::]")}
    rows = [line.split() for line in output.splitlines()]
    return sorted({int(row[-1]) for row in rows
                   if len(row) >= 5 and row[0] == b"TCP" and row[1] in here and row[2].endswith(b":0") and row[-1].isdigit()})


def pids_of_proc(port: int, proc: Path = Path("/proc")) -> list[int]:
    """The listeners from the tables of Linux: the socket in net/tcp, then the process that has it open. A process of
    another user cannot be looked into and is not found; a system without /proc finds none."""
    sockets = set()
    for table in ("tcp", "tcp6"):
        try:
            rows = [line.split() for line in (proc / "net" / table).read_text(encoding="ascii").splitlines()[1:]]
        except OSError:
            continue
        sockets |= {f"socket:[{row[9]}]" for row in rows
                    if row[3] == LISTENING and row[1] in [f"{address}:{port:04X}" for address in LOOPBACK_AND_ANY]}
    return sorted({int(opened.parts[-3]) for opened in proc.glob("[0-9]*/fd/*") if _link(opened) in sockets}) if sockets else []


def _link(path: Path) -> str | None:
    try:
        return os.readlink(path)
    except OSError:                                 # the process ended, or is another user's
        return None
