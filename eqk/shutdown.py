"""If eqk itself is stopped by its caller (an agent or CI time limit), stop its tools too."""

from __future__ import annotations

import contextlib
import signal
import sys
import threading
from collections.abc import Callable, Iterator


@contextlib.contextmanager
def tools_end_with_eqk() -> Iterator[None]:
    """While active, ending eqk ends every process it started.

    POSIX: SIGTERM and SIGHUP become SystemExit, so run_check's cleanup runs. SIGKILL cannot be
    handled. Windows: TerminateProcess runs no eqk code at all, so the system has to do it.
    """
    release = _windows_job() if sys.platform == "win32" else _posix_signals()
    stopped = True
    try:
        yield
        stopped = False
    except Exception:  # eqk is not being stopped; it reports the error and ends by itself
        stopped = False
        raise
    finally:
        if sys.platform != "win32" or not stopped:
            release()


def _posix_signals() -> Callable[[], None]:
    if sys.platform == "win32" or threading.current_thread() is not threading.main_thread():
        return lambda: None
    # Only where the default applies: `nohup eqk ...` ignores SIGHUP on purpose.
    signals = [s for s in (signal.SIGTERM, signal.SIGHUP) if signal.getsignal(s) is signal.SIG_DFL]

    def stop(signum: int, _frame: object) -> None:
        for s in signals:
            signal.signal(s, signal.SIG_IGN)  # a second signal must not interrupt the cleanup
        raise SystemExit(128 + signum)

    for s in signals:
        signal.signal(s, stop)

    def release() -> None:
        for s in signals:
            signal.signal(s, signal.SIG_DFL)

    return release


def _windows_job() -> Callable[[], None]:
    """Put eqk into a Job Object that Windows ends when its last handle closes, i.e. with eqk.

    Processes eqk starts later are in the job from their first instant, so there is no moment in
    which a grandchild could escape. release() lifts the limit, so on a normal end anything a tool
    left running on purpose keeps running, as on POSIX.
    """
    if sys.platform != "win32":
        return lambda: None
    import ctypes
    from ctypes import wintypes

    class BasicLimits(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", wintypes.LARGE_INTEGER),
            ("PerJobUserTimeLimit", wintypes.LARGE_INTEGER),
            ("LimitFlags", wintypes.DWORD),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", wintypes.DWORD),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", wintypes.DWORD),
            ("SchedulingClass", wintypes.DWORD),
        ]

    class ExtendedLimits(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", BasicLimits),
            ("IoInfo", ctypes.c_ulonglong * 6),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        ]

    k32 = ctypes.WinDLL("kernel32")
    k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    k32.CreateJobObjectW.restype = wintypes.HANDLE
    k32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    k32.GetCurrentProcess.restype = wintypes.HANDLE
    k32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]

    job = k32.CreateJobObjectW(None, None)  # not inheritable: only eqk holds it

    def set_flags(flags: int) -> bool:
        info = ExtendedLimits()
        info.BasicLimitInformation.LimitFlags = flags
        extended_limit_information = 9
        return bool(
            k32.SetInformationJobObject(job, extended_limit_information, ctypes.byref(info), ctypes.sizeof(info))
        )

    # KILL_ON_JOB_CLOSE | BREAKAWAY_OK: without the second, programs that start children outside
    # their job (some browsers do) would fail under eqk only.
    if not job or not set_flags(0x2000 | 0x800) or not k32.AssignProcessToJobObject(job, k32.GetCurrentProcess()):
        return lambda: None  # not possible here: eqk works as before, without this guarantee

    def release() -> None:
        if set_flags(0x800):
            k32.CloseHandle(job)

    return release
