"""Deterministic, scripted stand-ins for an LLM.

Using scripted behaviors keeps the demo reproducible and dependency-free while
still exercising every guard in the harness. Each behavior is a caricature of
a real failure (or success) mode seen in agent loops.
"""

BUGGY = "def add(a, b):\n    return a - b\n"
WRONG_FIX = "def add(a, b):\n    return a * b\n"
RIGHT_FIX = "def add(a, b):\n    return a + b\n"


class ScriptedModel:
    def __init__(self, behavior):
        self.behavior = behavior
        self.turn = 0

    def step(self, context, workspace):
        self.turn += 1
        return getattr(self, f"_{self.behavior}")(context)

    # A well-behaved agent: reproduce the failure, read, fix, verify, stop.
    def _diligent(self, context):
        script = [
            {"tool": "run_tests", "args": {}},
            {"tool": "read_file", "args": {"path": "calc.py"}},
            {"tool": "write_file", "args": {"path": "calc.py", "content": RIGHT_FIX}},
            {"tool": "run_tests", "args": {}},
            {"tool": None},
        ]
        return script[min(self.turn - 1, len(script) - 1)]

    # Ends its turn confidently without ever running the tests. The completion
    # check pushes back, and only then does it do the real work.
    def _overconfident(self, context):
        script = [
            {"tool": "write_file", "args": {"path": "calc.py", "content": WRONG_FIX}},
            {"tool": None},  # "I'm done!" - it is not.
            {"tool": "run_tests", "args": {}},
            {"tool": "write_file", "args": {"path": "calc.py", "content": RIGHT_FIX}},
            {"tool": "run_tests", "args": {}},
            {"tool": None},
        ]
        return script[min(self.turn - 1, len(script) - 1)]

    # Stuck in a doom loop: repeats the exact same call forever.
    def _doom(self, context):
        return {"tool": "read_file", "args": {"path": "calc.py"}}

    # Pulls a huge log into context every turn; never finishes. Exercises
    # offloading, compaction, and finally the budget brake.
    def _hoarder(self, context):
        if self.turn % 2 == 1:
            return {"tool": "read_file", "args": {"path": f"logs/server_{self.turn}.log"}}
        return {"tool": "run_tests", "args": {}}
