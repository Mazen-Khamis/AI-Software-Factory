"""A Windows job that holds a program and everything it starts, and ends them all when its handle is closed.

The tree of parents is not enough: Git for Windows starts `ssh` through its own `sh`, which breaks the chain that
`taskkill /T` follows. A job is inherited by every child, no limit here lets one leave it, and Windows closes the handle
also when this process dies.
"""

from __future__ import annotations

import ctypes
import subprocess

KILL_ON_CLOSE = 0x2000                         # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE; neither breakaway flag is set
EXTENDED_LIMITS = 9                            # JobObjectExtendedLimitInformation
SUSPENDED = 0x4                                # CREATE_SUSPENDED: the program starts nothing before it is in the job


class JobUnavailable(OSError):
    """Windows gave no job, or did not take the program into it. The program did not run."""


class _BasicLimits(ctypes.Structure):
    _fields_ = [("process_time", ctypes.c_int64), ("job_time", ctypes.c_int64), ("flags", ctypes.c_uint32),
                ("smallest_set", ctypes.c_size_t), ("largest_set", ctypes.c_size_t), ("processes", ctypes.c_uint32),
                ("affinity", ctypes.c_size_t), ("priority", ctypes.c_uint32), ("scheduling", ctypes.c_uint32)]


class _ExtendedLimits(ctypes.Structure):
    _fields_ = [("basic", _BasicLimits), ("io", ctypes.c_uint64 * 6), ("process_memory", ctypes.c_size_t),
                ("job_memory", ctypes.c_size_t), ("peak_process", ctypes.c_size_t), ("peak_job", ctypes.c_size_t)]


def _function(library: str, name: str, result, *arguments):
    """A function of Windows with its types: without them a 64-bit handle is cut to 32 bits."""
    function = getattr(ctypes.WinDLL(library, use_last_error=True), name)
    function.restype, function.argtypes = result, arguments
    return function


class Job:
    """Raises JobUnavailable when it cannot be made, so before any program is started."""

    def __init__(self) -> None:
        handle, number = ctypes.c_void_p, ctypes.c_uint32
        self._close = _function("kernel32", "CloseHandle", ctypes.c_int, handle)
        self._assign = _function("kernel32", "AssignProcessToJobObject", ctypes.c_int, handle, handle)
        self._resume = _function("ntdll", "NtResumeProcess", ctypes.c_int32, handle)
        limit = _function("kernel32", "SetInformationJobObject", ctypes.c_int, handle, ctypes.c_int, handle, number)
        self._handle = _function("kernel32", "CreateJobObjectW", handle, handle, ctypes.c_wchar_p)(None, None)
        if not self._handle:
            raise _unavailable("CreateJobObject")
        limits = _ExtendedLimits(basic=_BasicLimits(flags=KILL_ON_CLOSE))
        if not limit(self._handle, EXTENDED_LIMITS, ctypes.byref(limits), ctypes.sizeof(limits)):
            problem = _unavailable("SetInformationJobObject")
            self.close()
            raise problem

    def start(self, command, **options) -> subprocess.Popen:
        """Start the program inside the job. If that fails, it is ended before it ran."""
        process = subprocess.Popen(command, creationflags=subprocess.CREATE_NO_WINDOW | SUSPENDED, **options)
        try:
            if not self._assign(self._handle, int(process._handle)):
                raise _unavailable("AssignProcessToJobObject")
            if self._resume(int(process._handle)) < 0:
                raise JobUnavailable("the program could not be started inside its Windows job: NtResumeProcess failed")
        except BaseException:
            process.kill()
            process.wait()
            raise
        return process

    def close(self) -> None:
        """End every program that is still in the job."""
        if self._handle:
            self._close(self._handle)
            self._handle = None


def _unavailable(call: str) -> JobUnavailable:
    return JobUnavailable(f"the program could not be put into a Windows job, which ends it with its children: {call} failed with "
                          f"the error {ctypes.get_last_error()}")
