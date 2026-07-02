"""Small, focused tools over an in-memory workspace.

Two properties matter because these run inside a loop:
- writes are idempotent (a retried write cannot create duplicates), and
- errors say what to do next, not just what went wrong, because the error
  message becomes the model's input on the next turn.
"""


class Workspace:
    """A pretend project: a dict of path -> file content."""

    def __init__(self, files):
        self.files = dict(files)


def read_file(ws, path):
    if path not in ws.files:
        return (
            f"ERROR: '{path}' does not exist. Available files: "
            f"{sorted(ws.files)}. Call read_file with one of these paths."
        )
    return ws.files[path]


def write_file(ws, path, content):
    ws.files[path] = content  # overwrite semantics: safe to retry
    return f"OK: wrote {len(content)} chars to {path}."


def run_tests(ws):
    """Execute the toy project's tests. This is the objective signal."""
    env = {}
    try:
        exec(ws.files.get("calc.py", ""), env)
        exec(ws.files.get("test_calc.py", ""), env)
    except AssertionError:
        return (
            "FAIL: add(2, 3) must equal 5. Edit the body of add() in calc.py "
            "with write_file, then call run_tests again."
        )
    except Exception as exc:  # noqa: BLE001 - report anything to the agent
        return (
            f"FAIL: {type(exc).__name__}: {exc}. Fix calc.py so it runs "
            "cleanly, then call run_tests again."
        )
    return "PASS: all tests passed."


def tests_pass(ws):
    """Completion check used by the harness (maker/checker separation)."""
    return run_tests(ws) == "PASS: all tests passed."


TOOLS = {
    "read_file": lambda ws, args: read_file(ws, args["path"]),
    "write_file": lambda ws, args: write_file(ws, args["path"], args["content"]),
    "run_tests": lambda ws, args: run_tests(ws),
}
