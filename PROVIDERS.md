# nawka-router: other providers (T3 Code, active)

This session runs in T3 Code, which can start a child agent on another provider's model with `mcp__t3-code__delegate_task`. That child draws on its provider's own quota or bill, not on your Claude usage limits. On the Claude side you pay only to write the brief and check the result. So when an enabled provider has a model in a row below, send the job to it instead of the Claude rung.

Each cell is that provider's lowest setting whose AA Intelligence Index v5.1 score (after the ·) matches or beats the row's Claude rung. The main rung table uses the same index version.

| Row (instead of) | Claude (native rung) | ChatGPT (Codex) | Gemini (Antigravity) | DeepSeek (OpenCode) |
|---|---|---|---|---|
| 1. `haiku`: small code tasks with a runnable check | Haiku 5.5 medium · 22 | — | — | V4.1 Flash 1214 @ high · 36 |
| 2. `sonnet-medium` | Sonnet 5.6 medium · 49 | GPT-6.2 Sol @ high · 51 | Helium @ high · 50 | V4.1 Flash 1214 @ high · 36, as a free first try only |
| 3. `opus-medium` | Opus 5.6 medium · 59 | GPT-6.3 Astra @ xhigh · 59 | Gemini 4 Neon @ xhigh · 59 | — |
| 4. `opus-high`, `opus-xhigh` | Opus 5.6 high · 61 / xhigh · 62 | — | — | — |
| 5. after row 4 failed (a different model family, not a higher score) | `nawka-fable:advisor` if installed (Fable 5.2 high · 58, advice only) | GPT-6.3 Astra @ xhigh · 59 | Gemini 4 Neon @ xhigh · 59 | — |

- **ChatGPT (Codex):** option `reasoningEffort`. Needs a ChatGPT plan; Plus publishes a per-5-hour allowance per model (Sol 17–180, Astra 18–150 messages) plus a weekly cap, shared with ChatGPT chat. Per AA task: Sol high 5.8 min, Astra xhigh 7.4.
- **Gemini (Antigravity):** option `thought_level`. Helium is on every plan; Neon needs Google AI Pro. On a free Google account a small Helium task used about 3% of the weekly quota; AI Pro refreshes every 5 hours. Per AA task: Helium high 6.5 min, Neon xhigh 20 min.
- **DeepSeek (OpenCode):** option `variant`. Use the free `DeepSeek V4.1 Flash 1214 Free` (zero-retention) first, and the paid `DeepSeek V4.1 Flash 1214` ($0.30/$1.20 per MTok) if the free one is rate-limited.
- Codex and Gemini stay out of row 1: their quota is metered, and a row-1 job saves little Claude usage ($0.46 per AA task, and far less on a small one). Row 4 has no external model: none reaches 61 below max effort.
- **Never request:** GPT-6 Luna (24 even at max), GPT-6.1 Terra (47 even at max, under `sonnet-medium`), Gemini Hydrogen (Helium has the same price and scores higher at every level), Gemini 4 Carbon (55 at high, under `opus-medium`), DeepSeek V4 Pro (no v5.1 score), and any max (`effort`, `reasoningEffort` or `variant`; the hook blocks it). Use a model that isn't in the table only when the user asks for it.
- **Local bench (hidden graders):** DeepSeek V4.1 Flash Free @ high passed all 12 runs (t1–t6, two trials each), including the regex engine and the algorithm task; Gemini Helium @ medium passed the 3 it ran (t1–t3). Codex models haven't been run.

## Setup, once per session
Before your first external delegation, load `mcp__t3-code__orchestrator_capabilities` and `mcp__t3-code__delegate_task` with ToolSearch and call `orchestrator_capabilities` once. Use only providers whose `canRunCrossProviderChildTask` is true, and match models by their T3 label to take `providerInstanceId`, model id and option values from its output. Other Claude instances (`driverKind: claudeAgent`) don't count as external; use the native rungs for Claude.

## When to use one
- Code work in a row goes to an external model first. A failed attempt costs only your review turns, so the break-even rule (section 2) doesn't apply.
- Within a row, pick the free DeepSeek first where the row has it, then the metered provider with the most quota left, then the Claude rung.
- Codex and Antigravity are metered. Before each job on one, run `"$T3CODE_CLI_PATH" usage limits`. If any of that provider's windows has under 30% left, use another provider in the row or the Claude rung. The figures lag by up to 5 minutes, so run one metered job per provider at a time.
- Searches, triage and check runs whose result you need right away stay on native `haiku`, because a T3 child is async and answers in a later turn.
- Privacy: ChatGPT plans train on Codex tasks unless the user turned off "Improve the model for everyone" (Settings → Data Controls); if you don't know, remind them once before the first Codex job on private code. Some free OpenCode models (Big Pickle, Flint, Iceman, among others) keep or train on what you send; check the Privacy section of opencode.ai/docs/zen before sending private code to a free model that isn't in the table.
- Never put secrets in `task`.

## How to send
```
delegate_task({ title, role: "implementation", task: "<contract>\n\n<brief>",
  target: { providerInstanceId, model, options: { <option>: "<setting>" } } })
```
- The child sees only `task`: no history, and none of the rung instructions. Start every task with this contract: "You are a worker delegated by another agent. Do the task below, then verify it with its acceptance check. Don't start subagents or other agents. If you can't finish confidently after a real attempt, stop, revert or list any partial edits, and reply starting with `ESCALATE:` with what you tried and the evidence. End with what changed (paths) and how you verified it (command and result)." Then the usual brief (goal · files · constraints · acceptance check · report format).
- It runs async in your checkout. Follow the `next` it returns; don't poll it (`task_status`, sleep, Monitor). Don't edit the same files while it runs. For parallel writers, use `isolation: "worktree"`; it starts from the last commit, so uncommitted edits stay out.

## Verify, then escalate
- Verify exactly as with a Claude rung: run the check and read the diff.
- On a verified failure or `ESCALATE:`, move one row down and pick again, preferring the same provider while it has quota. Row 4 is Claude only: `opus-high`, then `opus-xhigh`. In row 5, use a model that hasn't already failed this task in row 3; if there is none or it fails too, ask the user. Pass along the brief and the failure report as usual.
- If a provider is disabled, out of quota, under its reserve or erroring, use another provider in the row or the Claude rung. Don't send that provider more jobs this session.
- Only the main thread delegates to external models. Rungs keep using native rungs and `ESCALATE:`.
