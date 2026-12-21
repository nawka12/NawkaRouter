# nawka-router

A Claude Code plugin that lets your main model hand each task to the cheapest model and effort level that can do it, and escalate only when a result fails verification. It never uses `max` effort.

## How it works

| Piece | File | What it does |
|---|---|---|
| Routing policy | `ROUTING.md`, injected by a `SessionStart` hook | Rung table, the break-even rule for choosing a starting rung, a brief template, and the escalation path |
| Per-prompt nudge | `UserPromptSubmit` hook (one line) | Reminds the model to route before working. Without it, Sonnet knew the policy but still did tasks itself |
| Rungs | `agents/*.md` | Subagents with the model and effort fixed in frontmatter: `haiku`, `sonnet-high`, `opus-medium`, `opus-high`, `opus-xhigh` |
| Max guard | `PreToolUse` hook on `Agent` and T3's `delegate_task` | Blocks any spawn that requests max effort (`effort`, `reasoningEffort` or `variant` set to `max`, or `ultrathink`) |
| Other providers (T3 Code only) | `PROVIDERS.md`, injected only when `T3CODE_THREAD_ID` is set | Maps enabled non-Claude models (ChatGPT via Codex, Gemini via Antigravity, DeepSeek via OpenCode) onto the rungs, so work runs on another provider's quota instead of your Claude limits. See [Other providers](#other-providers-t3-code) |
| Fable advisor (optional add-on) | `fable/` (separate plugin `nawka-fable`) | Fable 5.2 @ high that advises the main thread on hard calls. It has no access to the codebase. See [Fable advisor](#fable-advisor-optional) |

Delegation always goes down and escalation always goes up. A rung may hand mechanical sub-pieces to cheaper rungs (by default Claude Code allows subagents up to three layers below the main conversation; `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH` changes that), but it never spawns its own rung or a stronger one. Instead it replies `ESCALATE:` with its findings, and the main thread picks the next rung. Haiku has no `Agent` tool.

**Why subagents:** a model can't switch its own session's model or effort (`/model` and the PreModelSwitch hook only cover switches you or an SDK host request), so subagents are the only lever it can pull itself. The costs: a cold Sonnet or Opus subagent spends about $0.1–0.25 caching its system prompt before doing any work, and the result has to be handed back to the main thread. That is why the policy keeps tiny jobs in the main thread.

## Requirements

- Claude Code with plugin support. The rungs set their model and effort through the subagent `model` and `effort` frontmatter fields.
- Access to Haiku 5.5, Sonnet 5.5 and Opus 5.5. The rungs pin full model IDs (`claude-haiku-5-5`, `claude-sonnet-5-5`, `claude-opus-5-5`). If your account or provider names them differently, edit `model:` in `agents/*.md`.
- Optional: access to Fable 5.2 (`claude-fable-5-2`) for the advisor add-on. Not every plan includes it.
- The hooks are POSIX shell one-liners (`cat`, `grep`, `echo`).

## Install

```bash
claude plugin marketplace add nawka12/NawkaRouter
claude plugin install nawka-router@nawka
```

Inside a session, `/plugin marketplace add nawka12/NawkaRouter` followed by `/plugin install nawka-router@nawka` does the same thing. The policy is injected at session start, so start a new session after you install.

To try it for a single session without installing it, clone the repo and point `--plugin-dir` at the clone:

```bash
git clone https://github.com/nawka12/NawkaRouter.git
claude --plugin-dir ./NawkaRouter
```

## Fable advisor (optional)

`nawka-fable` is a second plugin in the same marketplace. It adds `nawka-fable:advisor`, which runs Fable 5.2 at high effort and only gives advice. The main model sends it one question, with the relevant code, errors and findings pasted into the brief, and gets back a recommendation, reasons, risks and a way to check it. Implementation still goes to the normal rungs. Fable costs $8/$40 per million tokens, twice Opus 5.5, so the advisor never reads, searches or edits the codebase; that would turn one billed answer into a tool loop at Fable rates. Claude Code won't launch a subagent with no tools, so the advisor lists only `ToolSearch` (plus `TaskList` and `TodoWrite` as fallbacks for builds that still have them), none of which can touch files.

Not every Claude plan includes Fable, so the advisor is off unless you install it. It also needs `nawka-router` installed.

```bash
claude plugin install nawka-fable@nawka   # turn on (start a new session)
claude plugin disable nawka-fable@nawka   # turn off
claude plugin enable nawka-fable@nawka    # turn back on
```

When the add-on is off, the advisor agent and its policy section (`fable/ADVISOR.md`) don't load, so the main model never sees it. When it's on, the policy has the main thread consult it before committing to an expensive-to-undo design, after opus-high or opus-xhigh fails with no clear root cause, or to review a risky plan or diff.

Why high effort: on the AA Intelligence Index v5.1, Fable 5.2 scores 58 at high (18.4 min/task) and 59 at xhigh (30.1 min/task), so xhigh takes 63% longer per task for one extra point. Medium scores 54, no better than Opus 5.5 xhigh. Max scores 62 at $32.63/task and is banned like every max. Opus 5.5's best score on v5.1 is 55, at max.

## Other providers (T3 Code)

T3 Code can run a child agent on another provider's model (`mcp__t3-code__delegate_task`). That work draws on the other provider's quota or bill, not your Claude usage limits. When the session runs inside T3 Code (`T3CODE_THREAD_ID` is set), the `SessionStart` hook also injects `PROVIDERS.md`. For each Claude rung it names one model per provider family: the family's lowest setting that matches or beats the rung on AA Intelligence Index v5.1.

| Instead of | Claude | ChatGPT (Codex) | Gemini (Antigravity) | DeepSeek (OpenCode) |
|---|---|---|---|---|
| `haiku` (small checked code tasks) | Haiku medium · 22 | — | — | V4.1 Flash @ high · 36 |
| `sonnet-high` | Sonnet high · 38 | GPT-6.1 Terra @ high · 38 | Helium @ medium · 40 | Flash, as a free first try |
| `opus-medium` / `opus-high` | Opus medium · 45 / high · 48 | GPT-6.2 Sol @ medium · 48 | Helium @ high · 50 | — |
| `opus-xhigh` | Opus xhigh · 54 | GPT-6.3 Astra @ medium · 54 | Helium @ xhigh · 55 | — |
| after that fails | Fable advisor · 58 (advice only) | Astra @ xhigh · 59 | Gemini 4 Neon @ xhigh · 59 | — |

These scores use the same index version as the tables below. Codex needs a ChatGPT plan, Neon needs Google AI Pro, and Helium works on any Google account. Left out: GPT-6 Luna (24 even at max), Gemini Hydrogen (Helium is better at the same price), Gemini 4 Carbon (no higher than Helium xhigh, at twice the time) and DeepSeek V4 Pro (no v5.1 score). Codex and Gemini skip the `haiku` row because their quota is metered and a Haiku-tier job saves little Claude usage.

The rules the policy adds:
- **Only enabled providers.** The main model calls `orchestrator_capabilities` once per session and uses only providers that can run cross-provider child tasks. A provider you haven't enabled in T3 is never used, and other Claude instances count as Claude.
- **External first.** A failed external attempt costs only the main thread's review turns, so it goes first. Within a row the order is free DeepSeek, then the metered provider with the most quota left, then the Claude rung. Quick searches and check runs stay on native `haiku`, because a T3 child answers asynchronously.
- **Escalation.** Each verified failure moves one row down, staying with the same provider while it has quota. After the last row fails, the main thread tries `opus-xhigh` once if it hasn't yet, then asks you.
- **Quota reserve.** Codex and Antigravity are metered. Before each job on one, the main model checks `t3 usage limits` and skips that provider when any of its windows has less than 30% left. A small Gemini task used about 3% of a free Google account's weekly quota. To change the reserve, edit that line in `PROVIDERS.md`.
- **A contract in every brief.** The child sees only its task, not the rung instructions, so every brief starts with a short contract: verify with the check, don't spawn agents, and reply `ESCALATE:` when stuck.
- **Privacy.** ChatGPT plans train on Codex tasks unless you turn off "Improve the model for everyone" (Settings → Data Controls), and some free OpenCode models train on what you send. The policy keeps private code away from those free models and reminds you once about the ChatGPT setting.

On the local bench, DeepSeek passed all 12 of its runs and Gemini Helium medium passed the 3 it ran. Codex models haven't been run yet. See [Other providers on the bench](#other-providers-on-the-bench).

To add a model, find its AA Intelligence Index v5.1 score. Then put the provider's lowest setting that matches or beats a Claude rung into that rung's row in `PROVIDERS.md`. Outside T3 Code nothing changes.

## The data behind the rungs

### Artificial Analysis (AA)

Cost is AA's dollar cost per Intelligence Index task. All scores are from Intelligence Index v5.1.

| Config | Intelligence Index v5.1 | Terminal-Bench 4.1 | $/task | Verdict |
|---|---|---|---|---|
| Haiku 5.5 low / med / high / xhigh | 17 / 22 / 26 / 31 | 12.6% / 15.2% / 22.7% / 28.8% | 0.18 / 0.46 / 0.84 / 1.33 | **medium** = `haiku` rung; low below the medium floor; high on the frontier but not a rung; xhigh dominated by Opus low |
| Sonnet 5.5 low / med | 23 / 28 | 20.2% / 30.3% | 0.63 / 0.94 | low below the floor; medium on the frontier but not a rung |
| Sonnet 5.5 high | 38 | 43.9% | 1.98 | `sonnet-high` |
| Sonnet 5.5 xhigh | 46 | 56.6% | 4.96 | dominated: Opus high is better and cheaper |
| Opus 5.5 low | 32 | 31.3% | 1.16 | on the frontier, below the medium floor |
| Opus 5.5 medium / high / xhigh | 45 / 48 / 54 | 53.0% / 56.1% / 59.6% | 2.91 / 4.17 / 7.40 | `opus-medium` / `opus-high` / `opus-xhigh` |
| any max (Haiku / Sonnet / Opus) | 34 / 52 / 55 | 33.3% / 65.2% / 59.1% | 2.28 / 12.25 / 12.22 | banned |

The break-even probabilities in `ROUTING.md` are cost ratios between adjacent rungs. Trying the cheaper rung first pays off only if P(it succeeds) > cost(cheap) / cost(next). Haiku's ratio is 23%, so it's still worth trying on well-specified work with a check. Above Haiku the ratios are 47–70%, so only step down when you're confident.

### Local bench (`bench/`, hidden graders, ground truth from node-semver, Python `re`, and a verified reference solution)

| Task | What it tests | Result |
|---|---|---|
| t1 brand color | multi-file edit, including an `rgba()` form of the color | every config passed |
| t2 discount | feature plus CLI flag, validation | every config passed |
| t3 billing drift | root-cause bug shared by 3 callers | every config passed |
| t4 semver | npm range matcher, 91 cases | every config passed |
| t5 regex | backtracking engine, 94 cases vs `re` | every config passed |
| t6 max-k subarrays | speed up an O(n·k) DP (needs a non-obvious algorithm) | Haiku low, Haiku medium, Sonnet high and Opus high all passed (via subagents) |

That's 63 headless runs plus the T6 subagents, every one passing. Mean cost per run: Haiku $0.01–0.29, Sonnet $0.16–1.25, Opus $0.14–1.73. **For specified work with a runnable check, the stronger rungs bought nothing but a bigger bill.** The tasks where the tiers really differ are long-horizon agentic work, which is what Terminal-Bench measures; there, the AA numbers above decide.

### Other providers on the bench

Same prompts and hidden graders, run as T3 Code threads (`t3 thread start --wait`). The results are in `bench/results/providers.jsonl`. None of these runs used Claude usage.

| Task | DeepSeek V4.1 Flash Free @ high | Gemini Helium @ medium |
|---|---|---|
| t1 brand color | 2/2, ~18 s | 1/1, 31 s |
| t2 discount | 2/2, ~20 s | 1/1, 27 s |
| t3 billing drift | 2/2, ~22 s | 1/1, 33 s |
| t4 semver | 2/2, ~5.5 min | not run |
| t5 regex | 2/2, 4.5 min (the other run hung, see below) | not run |
| t6 max-k | 2/2, ~3 min | not run |

For comparison, the Claude configs averaged 90–190 s per run on t1–t5. DeepSeek's free tier costs nothing. Gemini was stopped after three runs. Those three moved a free Google account's weekly Antigravity quota from 63.2% to 72.9% used, about 3 points per 30-second task. That's what the Gemini reserve in `PROVIDERS.md` is for. In one t5 run DeepSeek wrote correct code but its thread never returned, and the runner's 25-minute timeout ended it.

### Low effort: not worth it, so medium is the floor

Low passed every bench task too, but on Haiku it saved only about $0–0.09 per task. A failed attempt costs an escalation to `sonnet-high` (about $2 on AA v5.1), so low pays off only if it fails less than about 5% more often than medium. AA v5.1 measures low at 5–13 Intelligence Index points below medium on every model, and on Terminal-Bench 4.1 Opus drops from 53.0% to 31.3%. On v5.1 Sonnet low and Opus low are on the frontier, but the Terminal-Bench drop is the agentic work rungs do.

## Main-session model

The rungs work under any main model, but the main thread pays for every turn of conversation, review, and routing. Based on the table:
- **Sonnet 5.5 high** is the cheapest main model on the frontier with enough judgment to route. Avoid Sonnet medium: on v5.1 it scores 28, closer to Haiku medium (22) than to Sonnet high (38).
- **Opus 5.5 medium** if you want stronger judgment in the main thread. An Opus xhigh main thread costs about 2.5× as much as Opus medium per AA task ($7.40 vs $2.91), and that applies to everything the main thread does itself, including routing and review.

## Limits

- Routing is the main model's judgment. With the per-prompt nudge, Sonnet high delegated a 3-file color change to `haiku`, but did a small feature (t2) itself.
- The bench didn't find where Haiku breaks, because every task had a runnable check that the model could iterate against. For unverifiable or long-horizon work, start higher. The policy says so.
- Haiku writes code only for small tasks with a runnable check, the case the bench tested. Otherwise it's a helper for the bigger rungs (searches, triage, check runs). Its cheap price holds only for prompts under 100K tokens; above that it costs 5x.
- A T3 child can hang after finishing its work (1 of 12 DeepSeek bench runs). The router has no timeout for it, so if a child hasn't reported back long after its expected time, check its thread.
- Numbers are tied to the 5.5 models. Agents pin full model IDs, so re-check the tables when new models ship.

## Re-running the bench

```bash
python3 bench/run.py --configs haiku:medium,sonnet:high --tasks t1,t4 --trials 2 --out bench/results/mine.jsonl
```

This runs headless `claude -p` sessions, which **spend your usage**. It needs the `claude` CLI on your `PATH` and Python 3.9 or later; the runner and graders use only the standard library. Default tasks are t1–t5; add t6 with `--tasks`.

Results are appended to `--out`. The default, `bench/results/runs.jsonl`, already holds the recorded runs, and the runner skips any task, config and trial already recorded there without an error. So pass a new `--out` to get fresh numbers, and rerun the same command to resume after an interruption, such as hitting a usage limit. `r.<model>:<effort>` configs run a main session with this plugin loaded and record which rungs it spawned. `--warm` measures only the task turn of an already-warm session; that's the fair way to compare routed and solo cost, but it hasn't been run yet. `--summary bench/results/runs.jsonl` prints the table.

A `t3.<provider>/<model>:<option>=<value>` config runs the task as a T3 Code thread on another provider instead, for example `--configs 't3.opencode/opencode/deepseek-v4.1-flash-free:variant=high'`. It needs the T3 Code app running and spends that provider's quota, not your Claude usage, so it records no cost. Check the quota with `t3 usage limits` and run quota-limited providers with `--jobs 1`.
