# nawka-router: other providers (T3 Code, active)

This session runs in T3 Code, which can start a child agent on another provider's model with `mcp__t3-code__delegate_task`. That child draws on its provider's own quota or bill, not on your Claude usage limits. On the Claude side you pay only to write the brief and check the result. So when an enabled external model below matches a Claude rung, send the job to it instead of that rung.

| Instead of | External model (T3 label) @ setting | AA Intelligence v5.1 | Claude rung on v5.1 | Notes |
|---|---|---|---|---|
| `haiku`, for small code tasks with a runnable check | DeepSeek V4.1 Flash 1214 @ `variant: "high"` | 36 | 22 | OpenCode. Free `DeepSeek V4.1 Flash 1214 Free` first (zero-retention); paid `DeepSeek V4.1 Flash 1214` ($0.30/$1.20 per MTok) if the free one is rate-limited |
| `sonnet-high` | Gemini Helium @ `thought_level: "medium"` | 40 | 38 | Antigravity; ~3 min/task |
| `opus-medium`, `opus-high` | Gemini Helium @ `thought_level: "high"` | 50 | 45 / 48 | ~6 min/task |
| `opus-xhigh` | Gemini Helium @ `thought_level: "xhigh"` | 55 | 54 | Terminal-Bench 4.1: 61.6% vs 59.6%; ~11 min/task |

Scores are all from AA Intelligence Index v5.1, Claude rungs included. The main rung table uses the same index version. On the local bench (hidden graders), DeepSeek V4.1 Flash Free @ high passed all 12 runs (t1–t6, two trials each), including the regex engine and the algorithm task; Gemini Helium @ medium passed the 3 it ran (t1–t3).

Never request: Gemini Hydrogen (Helium has the same price and scores higher at every level), DeepSeek V4 Pro (no v5.1 score), DeepSeek `variant: "max"` or any max (the hook blocks it). Use a model that isn't in this table only when the user asks for it.

## Setup, once per session
Before your first external delegation, load `mcp__t3-code__orchestrator_capabilities` and `mcp__t3-code__delegate_task` with ToolSearch and call `orchestrator_capabilities` once. Use only providers whose `canRunCrossProviderChildTask` is true, and take `providerInstanceId` and model ids from its output. Other Claude instances (`driverKind: claudeAgent`) don't count as external; use the native rungs for Claude.

## When to use one
- Code work at a tier in the table goes to its external model first. A failed attempt costs only your review turns, so the break-even rule (section 2) doesn't apply.
- Antigravity's weekly quota is small: on a free Google account each small Gemini task used about 3% of it. Before each Gemini job, run `"$T3CODE_CLI_PATH" usage limits`; if the Antigravity weekly window has under 30% left, use the Claude rung instead. The figure lags by up to 5 minutes, so run Gemini jobs one at a time.
- Searches, triage and check runs whose result you need right away stay on native `haiku`, because a T3 child is async and answers in a later turn.
- Some free OpenCode models (Big Pickle, Flint, Iceman, among others) keep or train on what you send. Before sending private code to a free model that isn't in the table, check the Privacy section of opencode.ai/docs/zen.
- Never put secrets in `task`.

## How to send
```
delegate_task({ title, role: "implementation", task: "<contract>\n\n<brief>",
  target: { providerInstanceId, model, options: { thought_level: "high" } } })
```
- The child sees only `task`: no history, and none of the rung instructions. Start every task with this contract: "You are a worker delegated by another agent. Do the task below, then verify it with its acceptance check. Don't start subagents or other agents. If you can't finish confidently after a real attempt, stop, revert or list any partial edits, and reply starting with `ESCALATE:` with what you tried and the evidence. End with what changed (paths) and how you verified it (command and result)." Then the usual brief (goal · files · constraints · acceptance check · report format).
- It runs async in your checkout. Follow the `next` it returns; don't poll it (`task_status`, sleep, Monitor). Don't edit the same files while it runs. For parallel writers, use `isolation: "worktree"`; it starts from the last commit, so uncommitted edits stay out.

## Verify, then escalate
- Verify exactly as with a Claude rung: run the check and read the diff.
- On a verified failure or `ESCALATE:`, take one step up the path, using the external model at each step it covers: **DeepSeek Flash → Helium medium → Helium high → Helium xhigh → `opus-xhigh` → ask the user.** `opus-xhigh` after Helium xhigh is a second try from a different model family, not a stronger model. Pass along the brief and the failure report as usual.
- If a provider is disabled, out of quota, under its reserve or erroring, use the Claude rung for that step. Don't send that provider more jobs this session.
- Only the main thread delegates to external models. Rungs keep using native rungs and `ESCALATE:`.
