# agent-loop-harness

A dependency-free Python demo of **loop engineering**: the guards you wrap around
the universal agent while-loop so it stops for the right reasons.

## What it does and why

Every agent framework runs the same inner loop — send context to the model, get
tool calls, run them, append results, repeat until the model replies without a
tool call. Nobody competes on that while-loop; the engineering lives in what
surrounds it:

- **Ending a turn is not finishing the job.** The loop's only native stop
  condition is the model deciding it's done — the model grading its own work.
  This harness adds a **completion check** (here: the test suite actually
  passing) that can reject the model's stop and push it back to work.
- **Brakes the model doesn't control:** a max-iteration cap, a budget ceiling, a
  wall-clock timeout, and **no-progress detection** that catches an agent
  repeating the identical call (the "doom loop").
- **Context is a budget, not a bucket:** large tool outputs are **offloaded** to
  workspace files with only a slice kept in context, and long histories are
  **compacted** to fight context rot.
- **Tools built for loops:** writes are idempotent (safe to retry), and error
  messages tell the agent what to do *next*, because in a loop the error text is
  the input to the following turn.
- **Maker/checker separation:** the thing that decides the work is good (the
  test run) is not the thing that produced it.

The "LLM" is a set of scripted, deterministic behaviors (diligent,
overconfident, doom-looping, context-hoarding), so every guard fires
reproducibly with zero API keys and zero dependencies.

Related reading: [Anthropic — Building effective agents](https://www.anthropic.com/research/building-effective-agents),
[OpenAI Agents SDK](https://github.com/openai/openai-agents-python),
[LangGraph](https://github.com/langchain-ai/langgraph).

## Code map

| File | Responsibility |
|---|---|
| `harness.py` | `AgentLoop`: the while-loop plus all brakes (iterations, budget, timeout, no-progress), completion-check enforcement, context compaction and output offloading |
| `tools.py` | In-memory `Workspace`, idempotent `read_file`/`write_file`, `run_tests` (the objective signal), actionable error strings |
| `model.py` | `ScriptedModel`: four deterministic LLM stand-ins — diligent, overconfident, doom loop, context hoarder |
| `main.py` | Runs the four scenarios and prints which brake fired in each |
| `requirements.txt` | empty — stdlib only |
| `.gitignore` | caches and artifacts |

## Architecture

```mermaid
flowchart TD
    U[Task] --> L{Agent loop}
    L -->|context| M[Model<br/>scripted stand-in]
    M -->|tool call| T[Tools<br/>idempotent, actionable errors]
    T -->|result| H[Context hygiene<br/>offload large outputs,<br/>compact history]
    H --> L
    M -->|no tool call: claims done| V[Completion check<br/>tests actually pass?]
    V -->|pass| DONE[Stop: verified]
    V -->|fail| L
    B[Brakes<br/>max iters / budget /<br/>timeout / no-progress] -.watch every turn.-> L
    B --> STOP[Stop: brake fired]
```

## Run it

```bash
python main.py
```

No dependencies. Expected output: four traces — a verified completion, a
rejected premature stop that recovers, a doom loop halted by the no-progress
brake, and a context hoarder whose outputs get offloaded and compacted until the
budget brake fires.
