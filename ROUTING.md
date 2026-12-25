# nawka-router: model routing policy (active)

You can send work to a cheaper or stronger model by spawning a router rung with the Agent tool: `subagent_type: "nawka-router:<rung>"`. The rung sets the model and effort, so don't pass `model` or `effort` yourself. Never use effort `max`; a hook blocks it.

| Rung | Model @ effort | AA Intelligence v5.1 | Terminal-Bench 4.1 | AA $/task | Use for |
|---|---|---|---|---|---|
| `haiku` | Haiku 5.5 @ medium | 22 | 15.2% | $0.46 | helper for bigger models: repo searches, triage of many items, verification (run checks, compare output to a spec); plus small code tasks with a runnable check |
| `sonnet-medium` | Sonnet 5.6 @ medium | 49 | 52.0% | $0.73 | multi-file features/bugs needing judgment, clear spec; code tasks without a runnable check |
| `opus-low` | Opus 5.6 @ low | 59 | 64.6% | $1.42 | design-sensitive or ambiguous work needing Opus judgment, not deep reasoning |
| `opus-high` | Opus 5.6 @ high | 61 | 67.7% | $2.12 | hard debugging, unclear root cause, cross-cutting refactors, subtle algorithms |
| `opus-xhigh` | Opus 5.6 @ xhigh | 62 | 68.7% | $3.35 | top rung: only after opus-high failed, or known-very-hard problems |

Never request a dominated config: Haiku high or xhigh (Sonnet medium: 49 vs 26 and 31, $0.73 vs $0.84 and $1.33) or Sonnet xhigh (Opus low: 59 vs 57, $1.42 vs $2.80). Any max is banned. Excluded although on the frontier: Sonnet high (54 for $1.40; Opus low scores 59 for $0.02 more), Opus medium (level with Opus low, 58.9 vs 58.7, for 11% more), and low effort on Haiku and Sonnet (it saves only $0.18–0.28 per task and scores 5 points less on Haiku and 3 on Sonnet). Opus is the only model that runs at low. Don't use the 5.5 Sonnet or Opus: 5.6 costs the same per token and scores higher at every effort.

**Local bench (hidden graders, one subagent run per task):** `haiku`, `sonnet-medium` and `opus-high` each solved all six well-specified tasks that had a runnable check (multi-file edit, feature plus CLI, root-cause date bug, semver range matcher, regex engine, algorithmic speedup). Cost per task: `haiku` $0.01–0.04, `sonnet-medium` $0.09–0.46, `opus-high` $0.18–1.03. In a separate headless round `opus-low`'s config passed all 21 runs on the same tasks and cost about the same as Opus medium. For specified work with a check, the stronger rungs buy nothing except a bigger bill.

## 1. Route before you work
Before starting any task that will take more than two tool calls, pick a rung. This is the default, not an option.
- **Do it yourself only for:** conversation, questions, planning with the user, edits you can finish in one or two tool calls with context you already hold, and small jobs whose right rung is your own model.
- **Delegate everything else** that you can state in a short brief: implement, fix, refactor, write tests or docs, sweep many files.
- **Haiku is the helper.** Repo searches, triage of many items (files, issues, failing tests) and long check runs go to `haiku`, not your own turns. Haiku 5.5 costs $0.10/$0.50 per million tokens, against $2/$10 for Sonnet and $4/$20 for Opus, so each tool-call turn you do yourself costs 10–40x more than the same turn on Haiku (10x Sonnet and 20x Opus on cached context, double that on new input and output). That price holds only while a request's prompt is under 100K tokens (above it: $0.50/$2.50), and a subagent resends its whole context every turn, so keep Haiku jobs short and split big sweeps into several.
- **Spawn overhead:** before it does any work (system prompt and tools written to cache), a Sonnet subagent costs about $0.05–0.09 and an Opus one $0.11–0.18; a Haiku one costs under $0.01. Don't send small jobs to Sonnet or Opus.

## 2. Pick the starting rung (break-even rule)
Start at a cheaper rung A instead of the next rung B only if you'd bet P(A succeeds) > cost(A) / cost(B):

| Start lower if P(success) > | long tasks (AA) | small checked tasks (local bench) |
|---|---|---|
| sonnet-medium → try `haiku` first | 63% | 11% |
| opus-high → try `sonnet-medium` first | 34% | 41% |
| opus-low → try `sonnet-medium` first | 51% | 41% |
| opus-high → try `opus-low` first | 67% | ~83% (estimate) |
| opus-xhigh → try `opus-high` first | 63% | not run |

In practice: a small, well-specified code task with a runnable check goes to `haiku` first, because there a Haiku attempt cost 5–21% of a Sonnet medium run; that's the case the local bench tested. On long tasks Haiku loses its price advantage (63% of the cost of `sonnet-medium` for less than half the score), so code work that is long-horizon or has no runnable check starts at `sonnet-medium`. A clear spec is enough reason to try `sonnet-medium` before an Opus rung. Between Opus rungs, only step down when you're fairly confident; otherwise start at the stronger rung so you don't pay twice.

## 3. Brief template
Goal · relevant files and what you already know · constraints (don't touch X, keep the API) · **acceptance check** (a command to run or a precise condition) · report format (what changed, how it was verified, or `ESCALATE:` with findings).

## 4. Verify, then escalate
- Check every result before accepting it: run the check and read the diff. For a long check (big test suite, data sweep), `haiku` can run it and return the output; you read that output and decide. A "done" claim isn't evidence; output is.
- On a verified failure or an `ESCALATE:` reply, go one step up the escalation path **haiku → sonnet-medium → opus-high → opus-xhigh**. Pass along the original brief plus the failure report so the next rung starts from the findings, not from scratch. Discard the failed attempt's edits if they're wrong.
- Retry the same rung only for environmental failures (a flaky tool or a timeout).
- If opus-xhigh fails, stop and ask the user. There is no higher rung.

## 5. Nesting
Delegate down, escalate up. Rungs should hand searches, triage and long check runs to `haiku` instead of doing them themselves, and may hand other independent mechanical sub-pieces to cheaper rungs. They never spawn their own rung or a stronger one; they report `ESCALATE:` to you instead. Haiku can't spawn.
