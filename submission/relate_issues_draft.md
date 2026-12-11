# DRAFT (not filed): two issues for the Relate maintainers

Two issue drafts for https://github.com/relatedb/relate. Nothing here has been filed; Max files them.
Everything below was run on 11 Dec 2026 in this repository. This file replaces
`submission/relate_issue_draft.md`, which now only points here.

Environment for both:

| | |
| --- | --- |
| OS | Ubuntu 24.04.5 LTS, Linux 6.18 x86_64, glibc 2.39 |
| Python | CPython 3.13.18 |
| Node.js | v22.23.5 |
| relate-db (PyPI) | 1.5.0 (the project's pinned version); 1.6.0 (latest on PyPI on 11 Dec 2026), installed in a throwaway venv only |
| `@relate/relate-wasm` (npm) | 1.5.0 (vendored unchanged in `web/public/relate-wasm/`); 1.6.0 (latest on npm on 11 Dec 2026), unpacked in a scratch directory only |

---

## Issue 1. Feature request: let `@relate/relate-wasm` open a `.rl` file

**Title:** relate-wasm: open an existing `.rl` store (read-only, from bytes or a URL) so one canonical store serves both native and browser

### Use case

ActPath (an EU AI Act screening app) keeps its whole legal graph in one canonical Relate file,
`data/ai_act.rl` (31,277,056 bytes; 1,838 nodes and 4,199 relationships), opened natively through
`relate-db` 1.5.0 with `read_only=True`. We also run Relate in the browser, through the WebAssembly
build, so that a user can run Cypher over the same graph locally with no server.

We would like the browser to open **the same store file** the native side uses, read-only: fetch the
`.rl` bytes (or a URL) and query it. Then the browser and native results come from one artifact with
one SHA-256, and there is nothing to keep in sync.

### What happens today

In `@relate/relate-wasm` 1.5.0 the only ways to get a database are `new RelateDb()` (in-memory) and
`RelateDb.open("opfs://<name>")` (dedicated worker only). There is no constructor that takes bytes, and
`open` refuses any other URI. Probe in Node v22.23.5, after `initSync` with the vendored
`relate_bg.wasm`:

```js
await RelateDb.open("/path/to/data/ai_act.rl", true, null)
// Error: OPFS open requires an opfs://name URI; use new RelateDb() for :memory:
await RelateDb.open("file:///path/to/data/ai_act.rl", true, null)
// Error: OPFS open requires an opfs://name URI; use new RelateDb() for :memory:
await RelateDb.open("opfs://ai_act", true, null)
// Error: storage error: OPFS needs a dedicated worker   (expected in Node)
```

`@relate/relate-wasm` 1.6.0 gives the same three errors. Its `RelateDb` gains `begin`, `commit`,
`rollback`, `classify` and `setStatementTimeout`, and `open` gains an `options` argument, but the
only static opener is still `open(uri, readOnly, preview, options)`, documented as "Open
`opfs://<name>` in a dedicated worker".

We did not test whether a `.rl` file copied byte for byte into OPFS under `opfs://<name>` opens: we do
not know whether the OPFS store layout is the `.rl` format, and the README does not say. If it is,
documenting that would already cover most of this request.

### Workaround we use

We export the decision layer of the graph (every node outside the official-text layer, with the
relationships between those nodes) as one Cypher script and load it into an in-memory database:

1. `python scripts/export_decision_layer.py` writes `web/public/decision.cypher` (171,377 bytes;
   168 nodes, 498 relationships) and `web/public/decision.cypher.json`, a manifest with its SHA-256
   `5a363104b8fd149d0479decc8ba18bbbc6429474b1f7220ff94e6fda55526c7a` and the graph version
   `2026-12-10-official-act-text-v24`.
2. In the browser, `web/components/RelateConsole.tsx` fetches the script and the manifest, checks the
   script's SHA-256 against the manifest, then runs `new RelateDb()` and `executeScript(script)`.
3. `python -m scripts.parity_wasm` checks that this gives the same answers: 863/863 read-only queries
   return identical results on native `relate-db` 1.5.0 and the vendored WebAssembly 1.5.0, both
   loaded from the same `decision.cypher`, and 726/726 of them also match native `data/ai_act.rl`
   (report: `submission/parity_wasm.md`).

The costs of the workaround:

- Two artifacts instead of one: the browser does not see the `.rl` file, so a hash check of the script
  plus a parity run is what ties the two together.
- Only part of the graph: the official-text layer (articles, paragraphs, points, recitals), its
  full-text and vector indexes, and the embeddings stay native-only, because a script that recreates
  them would be large and slow to load.
- Load time: loading the script in WebAssembly took 582.5 ms in the parity run (native: 123.8 ms) for
  168 nodes, on every page load.

### What would help, in order

1. `RelateDb.fromBytes(bytes: Uint8Array, readOnly?: boolean)` (or `new RelateDb({ bytes })`) that
   opens a `.rl` image in memory, read-only being enough for us.
2. Or: documentation, and a helper, for importing a `.rl` file into `opfs://<name>`.
3. A format/version check that fails clearly when the `.rl` file was written by a newer engine.

---

## Issue 2. Bug: `PanicException` at interpreter shutdown when a connection opened on another thread is finalised

**Title:** Python binding panics in `Database::check_owner_thread` during `Py_Finalize` ("The Python interpreter is not initialized and the `auto-initialize` feature is not enabled") when a connection owned by a worker thread is garbage-collected at exit

Re-run on 11 Dec 2026: reproduced on relate-db 1.5.0 (the system install) and on 1.6.0 (a fresh
throwaway venv; the project environment was not touched).

### Minimal reproduction

`repro.py`:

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

Steps:

```bash
# 1.5.0
python -m venv venv150 && venv150/bin/pip install relate-db==1.5.0
RUST_BACKTRACE=1 venv150/bin/python -I repro.py; echo "exit=$?"

# 1.6.0
python -m venv venv160 && venv160/bin/pip install relate-db==1.6.0
RUST_BACKTRACE=1 venv160/bin/python -I repro.py; echo "exit=$?"
```

(On our machine 1.5.0 was already installed system-wide, so the 1.5.0 run used `python -I repro.py`
directly; 1.6.0 was installed from the wheel `relate_db-1.6.0-cp39-abi3-manylinux2014_x86_64.manylinux_2_17_x86_64.whl`.)

The same panic happens with a file-backed database (`relate.connect("f.rl")` in the worker) on both
versions. In real code this shows up after a web test client (for example FastAPI's `TestClient`)
runs handlers on worker threads that open connections, and the connections are only finalised at
shutdown.

### Expected

The process exits quietly. A connection that can no longer be closed because its owner thread is
gone, or because the interpreter is finalising, is dropped silently, as `Connection.__del__` already
intends with its `try: self.close() except Exception: pass`.

### Actual

A Rust panic is printed during `Py_Finalize`, then "Exception ignored in `Connection.__del__`" with
`pyo3_runtime.PanicException`. Exit status is still 0. The visible effect is noise on stderr (which can
fail CI jobs that require a clean stderr), not data loss.

Output on relate-db 1.5.0 (thread id and addresses vary between runs):

```
thread '<unnamed>' (24770) panicked at /root/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/pyo3-0.30.1/src/interpreter_lifecycle.rs:138:13:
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
Exception ignored in: <function Connection.__del__ at 0x7fd27d1d7880>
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
exit=0
```

On relate-db 1.6.0 the output is the same line for line (same pyo3 0.30.1 location, same 28 native
frames) apart from the thread id, the address and the `connection.py` line numbers:

```
Exception ignored in: <function Connection.__del__ at 0x7f4b3f9de520>
Traceback (most recent call last):
  File ".../site-packages/relate/connection.py", line 419, in __del__
  File ".../site-packages/relate/connection.py", line 396, in close
  File ".../site-packages/relate/connection.py", line 101, in _capture_native_error
  File ".../site-packages/relate/connection.py", line 71, in _native
  File ".../site-packages/relate/connection.py", line 384, in _rollback_open_transaction
  File ".../site-packages/relate/connection.py", line 374, in _transaction_open
  File ".../site-packages/relate/connection.py", line 71, in _native
pyo3_runtime.PanicException: assertion `left != right` failed: The Python interpreter is not initialized and the `auto-initialize` feature is not enabled.
...
exit=0
```

### Analysis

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

Possible fixes: in `Connection.__del__`, skip `close()` when `sys.is_finalizing()` (or when the
current thread is not the owner) and let the native `Drop` release resources; and/or make
`check_owner_thread` / `native_error` avoid the Python API when the interpreter is not initialised
(check `Py_IsInitialized()` / `Py_IsFinalizing()` first, or return a Rust-side error that is
converted lazily).

### Workarounds

Workaround 1 was re-run on 11 Dec 2026; workarounds 2 and 3 come from the earlier draft and were not re-run.

1. Close the connection on the thread that opened it (`with relate.connect(...) as c:` inside the
   worker, or an explicit `close()` before the thread ends). Checked on 1.5.0: the variant of
   `repro.py` that uses `with relate.connect(":memory:") as connection:` in the worker exits with no
   output.
2. Do not keep references to worker-thread connections beyond the thread's lifetime (dropping the
   last reference before shutdown is enough; `__del__` then swallows the `ProgrammingError`).
3. Not a fix: an `atexit` hook that calls `close()` runs on the main thread, so it raises
   `ProgrammingError` (catch it). It does avoid the panic, because `close()` marks the connection
   closed before re-raising, so `__del__` no longer calls into the native object at finalisation.

### Versions checked

| relate-db | Reproduces | How |
| --- | --- | --- |
| 1.5.0 | yes | system install, `RUST_BACKTRACE=1 python -I repro.py`, in-memory and file-backed |
| 1.6.0 (latest on PyPI, 11 Dec 2026) | yes | fresh throwaway venv, same commands, in-memory and file-backed |
