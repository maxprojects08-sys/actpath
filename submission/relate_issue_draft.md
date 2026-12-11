# DRAFT (not filed): PanicException at interpreter shutdown when a connection opened on another thread is finalised

**Title:** Python binding panics in `Database::check_owner_thread` during `Py_Finalize` ("The Python interpreter is not initialized and the `auto-initialize` feature is not enabled") when a connection owned by a worker thread is garbage-collected at exit

## Environment

| | |
| --- | --- |
| relate-db | 1.5.0 and 1.6.0 (latest on PyPI on 2026-12-11); both report pyo3 0.30.1 in the panic location |
| Python | CPython 3.13.18 |
| OS | Ubuntu 24.04.5 LTS, Linux 6.18 x86_64 (glibc 2.39) |
| Install | `pip install relate-db==1.5.0` / `pip install -U relate-db` in a fresh venv |

## Minimal reproduction

```python
"""A relate connection opened on a worker thread, still referenced at interpreter exit."""
import threading

import relate

KEEP = []  # module-level reference: the connection survives until interpreter shutdown


def worker() -> None:
    connection = relate.connect(":memory:")
    connection.execute("RETURN 1 AS n").fetchall()
    KEEP.append(connection)


thread = threading.Thread(target=worker)
thread.start()
thread.join()
```

Run with `RUST_BACKTRACE=1 python repro.py`. The same happens with a file-backed database. In real code
this shows up after a web test client (for example FastAPI's `TestClient`) runs handlers on worker
threads that open connections, and the connections are only finalised at shutdown.

## Expected

The process exits quietly. A connection that can no longer be closed because its owner thread is
gone (or because the interpreter is finalising) is dropped silently, as `Connection.__del__` already
intends with its `try: self.close() except Exception: pass`.

## Actual

A Rust panic is printed during `Py_Finalize`, followed by an "Exception ignored in
`Connection.__del__`" `pyo3_runtime.PanicException`. Exit status is still 0, and in our test the
data written by a file-backed connection (autocommit) was still on disk afterwards, so the visible
effect is noise on stderr (which can fail CI jobs that check for clean stderr), not data loss.

Output with relate-db 1.5.0 (1.6.0 prints the same native frames; only the `connection.py` line
numbers differ: 419/396/101/71/384/374/71):

```
thread '<unnamed>' (6046) panicked at /root/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/pyo3-0.30.1/src/interpreter_lifecycle.rs:138:13:
assertion `left != right` failed: The Python interpreter is not initialized and the `auto-initialize` feature is not enabled.

Consider calling `Python::initialize()` before attempting to use Python APIs.
  left: 0
 right: 0
stack backtrace:
   0: __rustc::rust_begin_unwind
   1: core::panicking::panic_fmt
   2: core::panicking::assert_failed_inner
   3: core::panicking::assert_failed::<i32, i32>
   4: <std::sync::once::Once>::call_once_force::<<pyo3::platform::sync::Once>::call_once_force<pyo3::interpreter_lifecycle::ensure_initialized::{closure#0}>::{closure#0}>::{closure#0}
   5: <std::sys::sync::once::futex::Once>::call
   6: <pyo3::internal::state::AttachGuard>::attach
   7: <std::sync::once::Once>::call_once::<<pyo3::err::err_state::PyErrState>::make_normalized::{closure#0}::{closure#0}>::{closure#0}
   8: <std::sys::sync::once::futex::Once>::call
   9: <pyo3::err::err_state::PyErrState>::make_normalized
  10: _native::native_error
  11: <_native::Database>::check_owner_thread
  12: <_native::Database>::__pymethod_transaction_active__
  13: pyo3::impl_::trampoline::trampoline::<pyo3::impl_::trampoline::noargs::inner::{closure#0}, *mut pyo3_ffi::object::PyObject>
  14: pyo3::impl_::trampoline::noargs::<<pyo3::impl_::pyclass::PyClassImplCollector<_native::Database> as pyo3::impl_::pyclass::PyMethods<_native::Database>>::py_methods::ITEMS::Def>
  15: cfunction_vectorcall_NOARGS
  16: _PyEval_EvalFrameDefault
  17: PyObject_CallOneArg
  18: slot_tp_finalize
  19: gc_collect_main.warm
  20: finalize_modules
  21: _Py_Finalize
  22: Py_RunMain
  23: pymain_main
  24: main
  25: __libc_start_call_main
             at ./csu/../sysdeps/nptl/libc_start_call_main.h:58:16
  26: __libc_start_main_impl
             at ./csu/../csu/libc-start.c:360:3
  27: _start
note: Some details are omitted, run with `RUST_BACKTRACE=full` for a verbose backtrace.
Exception ignored in: <function Connection.__del__ at 0x7f869e78b920>
Traceback (most recent call last):
  File ".../site-packages/relate/connection.py", line 356, in __del__
  File ".../site-packages/relate/connection.py", line 333, in close
  File ".../site-packages/relate/connection.py", line 85, in _capture_native_error
  File ".../site-packages/relate/connection.py", line 71, in _native
  File ".../site-packages/relate/connection.py", line 321, in _rollback_open_transaction
  File ".../site-packages/relate/connection.py", line 311, in _transaction_open
  File ".../site-packages/relate/connection.py", line 71, in _native
pyo3_runtime.PanicException: assertion `left != right` failed: The Python interpreter is not initialized and the `auto-initialize` feature is not enabled.

Consider calling `Python::initialize()` before attempting to use Python APIs.
  left: 0
 right: 0
```

## Analysis

- `Connection.__del__` → `close()` → `_rollback_open_transaction()` → `Database.transaction_active`
  runs on the finalising (main) thread, so `check_owner_thread` fails, as it should for a
  thread-affine connection (DB-API `threadsafety = 1`).
- While the interpreter is finalising, building that error (`native_error` →
  `PyErrState::make_normalized`) re-attaches to the interpreter through pyo3, which asserts that the
  interpreter is initialised, and panics.
- `PanicException` derives from `BaseException`, so `__del__`'s `except Exception: pass` does not
  catch it and Python prints "Exception ignored in ...".
- The same cross-thread `close()` during normal runtime raises a clean `ProgrammingError`
  ("Relate connection used from a thread other than the one that opened it ..."), so the bug is
  specific to finalisation, not to the thread check itself.

Possible fixes: in `Connection.__del__` skip `close()` when `sys.is_finalizing()` (or when the
current thread is not the owner) and let the native `Drop` release resources; and/or make
`check_owner_thread` / `native_error` avoid touching the Python API when the interpreter is not
initialised (for example, check `Py_IsInitialized()`/`Py_IsFinalizing()` first, or return a Rust-side
error that is converted lazily).

## Workarounds

1. Close the connection on the thread that opened it (`with relate.connect(...) as c:` inside the
   worker, or an explicit `close()` before the thread ends). No panic.
2. Do not keep references to worker-thread connections beyond the thread's lifetime (dropping the
   last reference before shutdown is enough; `__del__` then swallows the `ProgrammingError`).
3. Not a fix: an `atexit` hook that calls `close()` runs on the main thread, so it raises
   `ProgrammingError` (catch it). It does avoid the panic, because `close()` marks the connection closed
   before re-raising, so `__del__` no longer calls into the native object at finalisation.

## Versions checked

| relate-db | Reproduces |
| --- | --- |
| 1.5.0 | yes |
| 1.6.0 (latest) | yes |
