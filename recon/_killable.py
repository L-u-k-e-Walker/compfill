"""Run a function in a forked child process with a wall-clock timeout.

CoolProp's C++ solvers can loop for minutes and cannot be interrupted from
Python, so recon calls that might hang go through run(). Returns
("ok", value) | ("error", message) | ("hung", seconds).
"""
import multiprocessing as mp
import traceback

_CTX = mp.get_context("fork")


def _child(fn, args, q):
    try:
        q.put(("ok", fn(*args)))
    except Exception as e:  # noqa: BLE001 - recon wants every failure recorded
        q.put(("error", f"{type(e).__name__}: {str(e)[:200]}"))
    except BaseException:  # pragma: no cover
        q.put(("error", traceback.format_exc()[-200:]))


def run(fn, *args, timeout=20.0):
    q = _CTX.Queue()
    p = _CTX.Process(target=_child, args=(fn, args, q))
    p.start()
    p.join(timeout)
    if p.is_alive():
        p.kill()
        p.join()
        return ("hung", timeout)
    if q.empty():
        return ("error", f"child died, exit code {p.exitcode}")
    return q.get()
