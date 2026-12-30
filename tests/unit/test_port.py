"""Tests of the port of `factory serve` (issue #152; IR-025): one server per port, also on Windows, and a taken port said with
who holds it before a passphrase is asked."""

import errno
import http.client
import os
import socket
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from factory import shell
from factory.application import session as sessions, start_checks
from factory.application.errors import Environment
from factory.center import port as port_module, server
from factory.center.adapters import MockAdapter
from factory.center.port import HOST, holders, pids_of_netstat, pids_of_proc
from helpers.cli_project import CliProject

ENGLISH = rb"""
Active Connections

  Proto  Local Address          Foreign Address        State           PID
  TCP    0.0.0.0:135            0.0.0.0:0              LISTENING       1012
  TCP    127.0.0.1:8787         0.0.0.0:0              LISTENING       4312
  TCP    127.0.0.1:8787         127.0.0.1:60222        TIME_WAIT       0
  TCP    127.0.0.1:60300        127.0.0.1:8787         ESTABLISHED     7777
  TCP    127.0.0.1:18787        0.0.0.0:0              LISTENING       5555
  TCP    192.168.1.20:8787      0.0.0.0:0              LISTENING       6666
  TCP    [::]:135               [::]:0                 LISTENING       1012
  UDP    127.0.0.1:8787         *:*                                    8888
"""
# As a German Windows 11 wrote it on 26 Dec 2026, in the code page of its console.
GERMAN = b"""
Aktive Verbindungen

  Proto  Lokale Adresse         Remoteadresse          Status           PID
  TCP    0.0.0.0:22             0.0.0.0:0              ABH\x99REN         5556
  TCP    127.0.0.1:60221        0.0.0.0:0              ABH\x99REN         32424
  TCP    127.0.0.1:60221        127.0.0.1:60222        WARTEND         0
"""


@contextmanager
def running(made_server):
    threading.Thread(target=made_server.serve_forever, daemon=True).start()
    try:
        yield made_server.server_address[1]
    finally:
        made_server.shutdown()
        made_server.server_close()


def page_server(title):
    class Page(BaseHTTPRequestHandler):
        def do_GET(self):
            body = f"<!doctype html><title>{title}</title>".encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *words):
            pass
    return ThreadingHTTPServer((HOST, 0), Page)


@pytest.fixture
def made(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(port_module, "ASK_TIMEOUT", 0.3)
    made = CliProject(tmp_path, monkeypatch, capsys)
    monkeypatch.setattr(sessions, "session_open", lambda context: pytest.fail("a passphrase would be asked for a server that cannot start"))
    monkeypatch.setattr(start_checks, "require", lambda contexts: pytest.fail("the port comes first"))
    monkeypatch.setattr(server, "start", lambda *words, **options: pytest.fail("a second server would start"))
    return made


def refused(made, port, *arguments):
    answer = made.factory("serve", *arguments, "--port", port, "--json")
    assert answer.code == 3 and answer.json["error"]["code"] == "port_not_usable" and made.records("grant") == [], answer
    text = answer.json["error"]["text"]
    assert f"the port {port} on 127.0.0.1 is already in use" in text and f"--port {port + 1}" in answer.json["next"]["action"], text
    return text


# ------------------------------------------------------------- the taken port

@pytest.mark.req("IR-025", "SR-056")
@pytest.mark.parametrize("arguments", [(), ("--session",), ("--mock",)])
def test_a_port_held_by_a_factory_server_is_said_with_its_pid_and_how_to_stop_it(made, arguments):
    """Issue #152: before a passphrase is asked, and nothing is stopped."""
    with running(server.make_server(MockAdapter(), port=0)) as port:
        text = refused(made, port, *arguments)
        assert f"PID {os.getpid()}." in text and "It is a factory server" in text
        assert text.index("press Ctrl+C") < text.index("Only if that window is gone") and "factory session close" in text
        connection = http.client.HTTPConnection(HOST, port, timeout=10)
        connection.request("GET", "/v0/overview")
        assert connection.getresponse().status == 200                                  # it runs on
        connection.close()


@pytest.mark.req("IR-025")
@pytest.mark.parametrize("title, is_factory", [("Factory command center", True), ("Factory \u00b7 Command center", True),
                                               ("SYNAPT \u00b7 Command center", True), ("Another program", False)])
def test_the_pages_of_older_factory_servers_are_known(made, title, is_factory):
    """Issue #152: the titles of v0.2.0 and v0.3.0, of v0.4.0, and of today."""
    with running(page_server(title)) as port:
        text = refused(made, port)
        assert ("It is a factory server" in text) == is_factory and ("did not answer as a factory server" in text) != is_factory


@pytest.mark.req("IR-025")
@pytest.mark.parametrize("windows, look", [(True, 'tasklist /FI "PID eq {}"'), (False, "ps -p {}")])
def test_a_port_held_by_another_program_names_its_pid_and_no_command_that_ends_it(made, monkeypatch, windows, look):
    """Issue #152: a program that accepts and says nothing; the factory does not know what its end would break."""
    monkeypatch.setattr(port_module, "holders", lambda port: [4312])
    monkeypatch.setattr(port_module, "WINDOWS", windows)
    with socket.socket() as taken:
        taken.bind((HOST, 0))
        taken.listen()
        text = refused(made, taken.getsockname()[1])
    assert "PID 4312" in text and look.format(4312) in text and "kill" not in text


@pytest.mark.req("IR-025")
def test_a_holder_whose_pid_cannot_be_found_is_said_so(made, monkeypatch):
    """Issue #152: the message is complete without the PID."""
    monkeypatch.setattr(port_module, "holders", lambda port: [])
    with running(server.make_server(MockAdapter(), port=0)) as port:
        text = refused(made, port, "--session")
    assert "a process whose PID could not be found" in text and "press Ctrl+C" in text and "end its process" in text


@pytest.mark.req("IR-025")
def test_on_windows_the_last_resort_is_taskkill_for_every_process_on_the_port(monkeypatch):
    """Issue #152: two old servers can share one port there. Windows says 10013, a PermissionError, when one side is exclusive."""
    monkeypatch.setattr(port_module, "WINDOWS", True)
    monkeypatch.setattr(shell, "WINDOWS", True)
    monkeypatch.setattr(port_module, "holders", lambda port: [11, 12])
    with running(server.make_server(MockAdapter(), port=0)) as port:
        said = port_module.problem(port, PermissionError(errno.EACCES, "access forbidden"))
    assert "PID 11 and the PID 12" in said.text \
        and " and ".join(shell.in_words(f"taskkill /PID {pid} /F") for pid in (11, 12)) in said.text


@pytest.mark.req("IR-025")
def test_a_port_that_cannot_be_used_and_that_nobody_holds_keeps_the_words_of_the_system(monkeypatch):
    """Issue #152: a reserved port is not a taken one."""
    with socket.socket() as free:
        free.bind((HOST, 0))
        port = free.getsockname()[1]
    said = port_module.problem(port, PermissionError(errno.EACCES, "not allowed"))
    assert isinstance(said, Environment) and "cannot be used: " in said.text and "not allowed" in said.text and "in use" not in said.text


# ------------------------------------------------------------------- the option

class Recorded:
    def __init__(self):
        self.options = []

    def setsockopt(self, *words):
        self.options.append(words)


@pytest.mark.req("IR-025")
def test_windows_asks_for_exclusive_use_and_linux_for_a_restart_right_after_a_stop(monkeypatch):
    """Issue #152: with SO_REUSEADDR two servers listen on one port on Windows."""
    monkeypatch.setattr(socket, "SO_EXCLUSIVEADDRUSE", -5, raising=False)
    windows, linux = Recorded(), Recorded()
    port_module.claim(windows, windows=True)
    port_module.claim(linux, windows=False)
    assert windows.options == [(socket.SOL_SOCKET, -5, 1)] and linux.options == [(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)]
    assert server.Server.allow_reuse_address is False                    # http.server would add SO_REUSEADDR on Windows too


@pytest.mark.req("IR-025")
def test_a_second_server_never_gets_the_port_and_a_restart_right_after_a_stop_does():
    """Issue #152: also while connections of the stopped server still wait for their end."""
    first = server.make_server(MockAdapter(), port=0)
    with running(first) as port:
        with pytest.raises(Environment, match="already in use"):
            server.bind(port)
        for _ in range(3):                                               # HTTP/1.0: the server closes first and keeps TIME_WAIT
            connection = http.client.HTTPConnection(HOST, port, timeout=10)
            connection.request("GET", "/tokens.css")
            connection.getresponse().read()
            connection.close()
        open_page = socket.create_connection((HOST, port))
    server.bind(port).server_close()
    open_page.close()


@pytest.mark.req("IR-025", "SR-056")
def test_a_start_that_is_refused_after_the_port_was_bound_frees_it(tmp_path, monkeypatch, capsys):
    """Issue #152: the port is held from before the checks, so nobody takes it in between, and is given back."""
    made, seen = CliProject(tmp_path, monkeypatch, capsys), []
    bind = server.bind
    monkeypatch.setattr(server, "bind", lambda port: seen.append(bind(port)) or seen[-1])
    assert made.factory("serve", "--session", "--json").json["error"]["code"] == "policy_invalid"
    assert seen[0].socket.fileno() == -1


# ------------------------------------------------------------------- the PID

@pytest.mark.req("IR-025")
def test_the_listener_is_read_from_netstat_in_english_and_in_german():
    """Issue #152: by the columns, never by the word for the state."""
    assert pids_of_netstat(ENGLISH, 8787) == [4312] and pids_of_netstat(ENGLISH, 135) == [1012]
    assert pids_of_netstat(GERMAN, 60221) == [32424] and pids_of_netstat(GERMAN, 60222) == []
    assert pids_of_netstat(GERMAN.replace(b"\n", b"\r\n"), 60221) == [32424] and pids_of_netstat(b"", 8787) == []


@pytest.mark.req("IR-025")
def test_a_netstat_that_cannot_be_run_finds_no_pid(monkeypatch):
    """Issue #152: the start goes on to its message."""
    monkeypatch.setattr(port_module, "WINDOWS", True)
    monkeypatch.setenv("SYSTEMROOT", "/nowhere")
    assert holders(8787) == []


@pytest.mark.req("IR-025")
def test_the_listener_is_found_in_proc_and_a_connection_is_not_one(tmp_path):
    """Issue #152: Linux without a tool."""
    (tmp_path / "net").mkdir()
    row = "   {}: 0100007F:2253 {} {} 00000000:00000000 00:00000000 00000000  1000        0 {} 1 0000000000000000 100 0 0 10 0\n"
    (tmp_path / "net" / "tcp").write_text("  sl  local_address rem_address   st\n" + row.format(0, "00000000:0000", "0A", 111)
                                          + row.format(1, "0100007F:EB3E", "01", 222), encoding="ascii")
    for pid, inode in ((41, 111), (42, 222)):
        (tmp_path / str(pid) / "fd").mkdir(parents=True)
        os.symlink(f"socket:[{inode}]", tmp_path / str(pid) / "fd" / "3")
    assert pids_of_proc(8787, tmp_path) == [41] and pids_of_proc(8788, tmp_path) == []
    assert pids_of_proc(8787, tmp_path / "no-proc") == []
