"""A minimal agent loop with brakes.

The inner loop is the boring, universal part: send context to the model, get a
tool call back, run the tool, append the result, repeat until the model
answers without asking for a tool. Every framework ships the same while-loop.

Everything interesting lives in the guards wrapped around it:

- max-iteration cap, so a stuck agent cannot run forever
- budget ceiling (chars stand in for tokens/cost)
- wall-clock timeout
- no-progress detection (same tool called with the same args repeatedly)
- a completion check that replaces the model's self-assessment with an
  objective signal - the model ending its turn is not the job being done
- context hygiene: compaction of long histories and offloading of large tool
  outputs, because a rotting context degrades every later decision
"""

import time

from tools import TOOLS


class StopReason:
    DONE_VERIFIED = "model stopped and the completion check PASSED"
    MAX_ITERATIONS = "brake: max-iteration cap hit"
    BUDGET = "brake: budget ceiling exceeded"
    TIMEOUT = "brake: wall-clock timeout"
    NO_PROGRESS = "brake: no progress (identical call repeated)"


class AgentLoop:
    def __init__(
        self,
        model,
        completion_check=None,
        max_iterations=12,
        budget_chars=20000,
        timeout_s=10.0,
        no_progress_window=3,
        context_limit_chars=1500,
        offload_threshold=300,
    ):
        self.model = model
        self.completion_check = completion_check
        self.max_iterations = max_iterations
        self.budget_chars = budget_chars
        self.timeout_s = timeout_s
        self.no_progress_window = no_progress_window
        self.context_limit_chars = context_limit_chars
        self.offload_threshold = offload_threshold

    # ------------------------------------------------------------------
    # context hygiene
    # ------------------------------------------------------------------

    def _compact(self, context, log):
        size = sum(len(m[1]) for m in context)
        if size <= self.context_limit_chars or len(context) <= 4:
            return context
        kept_tail = context[-3:]
        summary = (
            f"[compacted {len(context) - 4} earlier messages, "
            f"{size} chars total; task and recent turns retained]"
        )
        log.append(f"    (context compacted to {len(kept_tail) + 2} messages)")
        return [context[0], ("system", summary)] + kept_tail

    def _offload(self, result, workspace, log):
        if len(result) <= self.offload_threshold:
            return result
        path = f"artifacts/output_{len(workspace.files)}.txt"
        workspace.files[path] = result
        log.append(f"    (large output offloaded to {path})")
        return result[:120] + f"... [truncated; full output offloaded to {path}]"

    # ------------------------------------------------------------------
    # the loop
    # ------------------------------------------------------------------

    def run(self, task, workspace, verbose=True):
        context = [("user", task)]
        log = []
        spent = 0
        start = time.monotonic()
        recent_calls = []

        for iteration in range(1, self.max_iterations + 1):
            if time.monotonic() - start > self.timeout_s:
                return self._finish(log, StopReason.TIMEOUT, verbose)

            context = self._compact(context, log)
            action = self.model.step(context, workspace)

            spent += sum(len(str(m[1])) for m in context)
            if spent > self.budget_chars:
                return self._finish(log, StopReason.BUDGET, verbose)

            if action.get("tool") is None:
                # The model believes it is done. Never trust that alone.
                if self.completion_check is None or self.completion_check(workspace):
                    log.append(f"[{iteration}] model stopped -> completion check passed")
                    return self._finish(log, StopReason.DONE_VERIFIED, verbose)
                msg = (
                    "Completion check FAILED: the objective condition does not "
                    "hold yet. Keep working; run the tests to see what is wrong."
                )
                log.append(f"[{iteration}] model stopped -> completion check FAILED, pushed back")
                context.append(("verifier", msg))
                continue

            name = action["tool"]
            args = action.get("args", {})
            signature = (name, repr(sorted(args.items())))
            recent_calls.append(signature)
            window = recent_calls[-self.no_progress_window:]
            if len(window) == self.no_progress_window and len(set(window)) == 1:
                log.append(f"[{iteration}] {name} repeated {self.no_progress_window}x with same args")
                return self._finish(log, StopReason.NO_PROGRESS, verbose)

            if name not in TOOLS:
                result = f"ERROR: unknown tool '{name}'. Available: {sorted(TOOLS)}."
            else:
                result = TOOLS[name](workspace, args)
            result = self._offload(str(result), workspace, log)
            log.append(f"[{iteration}] {name}({args and list(args)[0] or ''}) -> {result[:90]}")
            context.append(("tool", f"{name} -> {result}"))

        return self._finish(log, StopReason.MAX_ITERATIONS, verbose)

    def _finish(self, log, reason, verbose):
        if verbose:
            for line in log:
                print("   ", line)
            print("    STOP:", reason)
        return reason
