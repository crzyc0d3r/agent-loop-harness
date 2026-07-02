"""Run four scenarios through the same loop and watch different brakes fire."""

from harness import AgentLoop
from model import BUGGY, ScriptedModel
from tools import Workspace, tests_pass

TASK = "Fix the bug in calc.py so the test suite passes."
TEST_FILE = "assert add(2, 3) == 5\n"


def fresh_workspace(extra=None):
    files = {"calc.py": BUGGY, "test_calc.py": TEST_FILE}
    if extra:
        files.update(extra)
    return Workspace(files)


def scenario(title, behavior, workspace, **loop_kwargs):
    print(f"\n=== {title} ===")
    loop = AgentLoop(
        ScriptedModel(behavior),
        completion_check=tests_pass,
        **loop_kwargs,
    )
    reason = loop.run(TASK, workspace)
    print(f"    tests pass at exit: {tests_pass(workspace)}")
    return reason


def main():
    # 1) The happy path: the model verifies its own work, the checker agrees.
    scenario("diligent agent (verified completion)", "diligent", fresh_workspace())

    # 2) The model claims success without evidence. The completion check - a
    #    signal the model does not control - rejects the stop and the loop
    #    continues until "done" is proven, not claimed.
    scenario(
        "overconfident agent (completion check says no)",
        "overconfident",
        fresh_workspace(),
    )

    # 3) A doom loop: the same call repeated with the same arguments. The
    #    no-progress brake stops it long before the iteration cap.
    scenario("doom loop (no-progress brake)", "doom", fresh_workspace())

    # 4) A context hoarder: giant tool outputs get offloaded to files, the
    #    history gets compacted, and eventually the budget brake fires.
    big_logs = {
        f"logs/server_{i}.log": ("timeout connecting to db\n" * 120)
        for i in range(1, 13, 2)
    }
    scenario(
        "context hoarder (offload + compaction + budget brake)",
        "hoarder",
        fresh_workspace(big_logs),
        budget_chars=6000,
    )

    print(
        "\nTakeaway: the while-loop is identical in all four runs. The behavior"
        "\ndifferences come entirely from the guards around it - the brakes,"
        "\nthe context hygiene, and a checker the model does not control."
    )


if __name__ == "__main__":
    main()
