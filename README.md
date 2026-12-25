# nawka-router

A Claude Code plugin that lets your main model hand each task to the cheapest model and effort level that can do it, and escalate only when a result fails verification. It never uses `max` effort.

## How it works

| Piece | File | What it does |
|---|---|---|
| Routing policy | `ROUTING.md`, injected by a `SessionStart` hook | Rung table, the break-even rule for choosing a starting rung, a brief template, and the escalation path |
| Per-prompt nudge | `UserPromptSubmit` hook (one line) | Reminds the model to route before working. Without it, Sonnet knew the policy but still did tasks itself |
| Rungs | `agents/*.md` | Subagents with the model and effort fixed in frontmatter: `haiku`, `sonnet-medium`, `opus-low`, `opus-high`, `opus-xhigh` |
| Max guard | `PreToolUse` hook on `Agent` and T3's `delegate_task` | Blocks any spawn that requests max effort (`effort`, `reasoningEffort` or `variant` set to `max`, or `ultrathink`) |
| Other providers (T3 Code only) | `PROVIDERS.md`, injected only when `T3CODE_THREAD_ID` is set | Maps enabled non-Claude models (ChatGPT via Codex, Gemini via Antigravity, DeepSeek via OpenCode) onto the rungs, so work runs on another provider's quota instead of your Claude limits. See [Other providers](#other-providers-t3-code) |
| Fable advisor (optional add-on) | `fable/` (separate plugin `nawka-fable`) | Fable 5.2 @ high that advises the main thread on hard calls. It has no access to the codebase. See [Fable advisor](#fable-advisor-optional) |

Delegation always goes down and escalation always goes up. A rung may hand mechanical sub-pieces to cheaper rungs (by default Claude Code allows subagents up to three layers below the main conversation; `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH` changes that), but it never spawns its own rung or a stronger one. Instead it replies `ESCALATE:` with its findings, and the main thread picks the next rung. Haiku has no `Agent` tool.

**Why subagents:** a model can't switch its own session's model or effort (`/model` and the PreModelSwitch hook only cover switches you or an SDK host request), so subagents are the only lever it can pull itself. The costs: a Sonnet or Opus subagent spends about $0.05–0.18 caching its system prompt before doing any work, and the result has to be handed back to the main thread. That is why the policy keeps tiny jobs in the main thread.

## Requirements

- Claude Code with plugin support. The rungs set their model and effort through the subagent `model` and `effort` frontmatter fields.
- Access to Haiku 5.5, Sonnet 5.6 and Opus 5.6. The rungs pin full model IDs (`claude-haiku-5-5`, `claude-sonnet-5-6`, `claude-opus-5-6`). If your account or provider names them differently, edit `model:` in `agents/*.md`.
- Claude Code 2.1.354 or later, which Anthropic requires for the 5.6 models (`claude update`).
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

`nawka-fable` is a second plugin in the same marketplace. It adds `nawka-fable:advisor`, which runs Fable 5.2 at high effort and only gives advice. The main model sends it one question, with the relevant code, errors and findings pasted into the brief, and gets back a recommendation, reasons, risks and a way to check it. Implementation still goes to the normal rungs. Fable costs $8/$40 per million tokens, twice Opus 5.6, so the advisor never reads, searches or edits the codebase; that would turn one billed answer into a tool loop at Fable rates. Claude Code won't launch a subagent with no tools, so the advisor lists only `ToolSearch` (plus `TaskList` and `TodoWrite` as fallbacks for builds that still have them), none of which can touch files.

Not every Claude plan includes Fable, so the advisor is off unless you install it. It also needs `nawka-router` installed.

```bash
claude plugin install nawka-fable@nawka   # turn on (start a new session)
claude plugin disable nawka-fable@nawka   # turn off
claude plugin enable nawka-fable@nawka    # turn back on
```

When the add-on is off, the advisor agent and its policy section (`fable/ADVISOR.md`) don't load, so the main model never sees it. When it's on, the policy has the main thread consult it before committing to an expensive-to-undo design, after opus-high or opus-xhigh fails with no clear root cause, or to review a risky plan or diff.

Fable 5.2 is no longer the top scorer. On the AA Intelligence Index v5.1 it scores 58 at high ($11.00/task), and Opus 5.6 scores 59 at medium ($1.58) and 62 at xhigh ($3.35). What the advisor still offers is a second opinion from a different model, so the policy now sends hard calls to an Opus rung first. If you don't want to pay for that, disable the add-on.

Why high effort: xhigh scores 59 and takes 63% longer per task (30.1 vs 18.4 min) for one extra point. Medium scores 54. Max scores 62 at $32.63/task and is banned like every max.

## Other providers (T3 Code)

T3 Code can run a child agent on another provider's model (`mcp__t3-code__delegate_task`). That work draws on the other provider's quota or bill, not your Claude usage limits. When the session runs inside T3 Code (`T3CODE_THREAD_ID` is set), the `SessionStart` hook also injects `PROVIDERS.md`. For each Claude rung it names one model per provider family: the family's lowest setting that matches or beats the rung on AA Intelligence Index v5.1.

| Instead of | Claude | ChatGPT (Codex) | Gemini (Antigravity) | DeepSeek (OpenCode) |
|---|---|---|---|---|
| `haiku` (small checked code tasks) | Haiku medium · 22 | — | — | V4.1 Flash @ high · 36 |
| `sonnet-medium` | Sonnet medium · 49 | GPT-6.2 Sol @ high · 51 | Helium @ high · 50 | Flash, as a free first try |
| `opus-low` | Opus low · 59 | GPT-6.3 Astra @ xhigh · 59 | Gemini 4 Neon @ xhigh · 59 | — |
| `opus-high` / `opus-xhigh` | Opus high · 61 / xhigh · 62 | — | — | — |
| after that fails (different model family) | Fable advisor · 58 (advice only) | Astra @ xhigh · 59 | Gemini 4 Neon @ xhigh · 59 | — |

These scores use the same index version as the tables below. Codex needs a ChatGPT plan, Neon needs Google AI Pro, and Helium works on any Google account. No external model reaches `opus-high` below max effort. Left out: GPT-6 Luna (24 even at max), GPT-6.1 Terra (47 even at max), Gemini Hydrogen (Helium is better at the same price), Gemini 4 Carbon (55 at high, under `opus-low`) and DeepSeek V4 Pro (no v5.1 score). Codex and Gemini skip the `haiku` row because their quota is metered and a Haiku-tier job saves little Claude usage.

The rules the policy adds:
- **Only enabled providers.** The main model calls `orchestrator_capabilities` once per session and uses only providers that can run cross-provider child tasks. A provider you haven't enabled in T3 is never used, and other Claude instances count as Claude.
- **External first.** A failed external attempt costs only the main thread's review turns, so it goes first. Within a row the order is free DeepSeek, then the metered provider with the most quota left, then the Claude rung. Quick searches and check runs stay on native `haiku`, because a T3 child answers asynchronously.
- **Escalation.** Each verified failure moves one row down, staying with the same provider while it has quota. `opus-high` and `opus-xhigh` have no external match, so those steps stay on Claude. After `opus-xhigh` fails, a different model family gets one try, then the main thread asks you.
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
| Haiku 5.5 low / med / high / xhigh | 17 / 22 / 26 / 31 | 12.6% / 15.2% / 22.7% / 28.8% | 0.18 / 0.46 / 0.84 / 1.33 | **medium** = `haiku` rung; low not worth it (5 points less); high and xhigh dominated by Sonnet medium |
| Sonnet 5.6 low | 46 | 46.0% | 0.55 | on the frontier but not a rung: checks its work less, 3 points less |
| Sonnet 5.6 medium | 49 | 52.0% | 0.73 | `sonnet-medium` |
| Sonnet 5.6 high | 54 | 57.1% | 1.40 | on the frontier but not a rung: Opus low scores 5 points more for $0.02 more |
| Sonnet 5.6 xhigh | 57 | 61.6% | 2.80 | dominated by Opus low |
| Opus 5.6 low | 59 | 64.6% | 1.42 | `opus-low` |
| Opus 5.6 medium | 59 | 66.2% | 1.58 | on the frontier but not a rung: level with low for 11% more |
| Opus 5.6 high / xhigh | 61 / 62 | 67.7% / 68.7% | 2.12 / 3.35 | `opus-high` / `opus-xhigh` |
| any max (Haiku / Sonnet / Opus) | 34 / 59 / 65 | 33.3% / 62.6% / 73.2% | 2.28 / 7.82 / 11.37 | banned |

The break-even probabilities in `ROUTING.md` are cost ratios between rungs. Trying the cheaper rung first pays off only if P(it succeeds) > cost(cheap) / cost(next). On AA's long tasks Haiku costs 63% of Sonnet medium, so it isn't worth trying there. On the small checked tasks of the local bench, `haiku` cost 5–21% of `sonnet-medium` (11% over all six), so there it goes first. Sonnet medium costs 51% of `opus-low` and 34% of `opus-high` on AA, and 41% and 41% on the bench. The ratios between Opus rungs are 63–67% on AA. On the bench `opus-low` hasn't run side by side with `opus-high`; the ~83% estimate multiplies Opus medium's 84% of `opus-high` by low's 99% of medium. So only step down there when you're confident.

### Local bench (`bench/`, hidden graders, ground truth from node-semver, Python `re`, and a verified reference solution)

Run on 2026-12-22, one trial per cell, before `opus-low` replaced `opus-medium` as a rung. All 24 runs passed. Each cell is cost and time:

| Task | What it tests | `haiku` | `sonnet-medium` | `opus-medium` | `opus-high` |
|---|---|---|---|---|---|
| t1 brand color | multi-file edit, including an `rgba()` form of the color | $0.007, 11 s | $0.13, 10 s | $0.24, 9 s | $0.18, 12 s |
| t2 discount | feature plus CLI flag, validation | $0.007, 16 s | $0.09, 10 s | $0.21, 18 s | $0.22, 22 s |
| t3 billing drift | root-cause bug shared by 3 callers | $0.007, 19 s | $0.10, 11 s | $0.21, 19 s | $0.24, 30 s |
| t4 semver | npm range matcher, 91 cases | $0.04, 217 s | $0.21, 65 s | $0.57, 129 s | $0.78, 189 s |
| t5 regex | backtracking engine, 94 cases vs `re` | $0.03, 167 s | $0.46, 853 s | $0.81, 700 s | $1.03, 597 s |
| t6 max-k subarrays | speed up an O(n·k) DP (needs a non-obvious algorithm) | $0.02, 242 s | $0.13, 30 s | $0.24, 29 s | $0.25, 33 s |
| **all six** | | **$0.12** | **$1.11** | **$2.27** | **$2.71** |

The rungs ran as subagents, and cost is computed from their token counts at API prices (`bench/results/rungs-5.6.jsonl`). The first spawn of a model pays the full cold start, which is why `opus-medium` costs more than `opus-high` on t1. The long t5 times are mostly the models' own fuzz tests against `re`. `opus-xhigh` wasn't run: it's only used after `opus-high` fails.

An earlier round on the 5.5 models at low to xhigh effort (63 headless runs in `bench/results/runs.jsonl`, plus four t6 subagents) also passed every run. Its costs include a separate headless session per run, so don't compare them with the table above.

**For specified work with a runnable check, the stronger rungs bought nothing but a bigger bill.** The tasks where the tiers really differ are long-horizon agentic work, which is what Terminal-Bench measures; there, the AA numbers above decide.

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

### Low effort: only on Opus

On Haiku and Sonnet, low isn't worth it. On AA v5.1 it saves $0.28 (Haiku) and $0.18 (Sonnet 5.6) per task and scores 5 and 3 points less. Anthropic also notes that Sonnet 5.6 checks its work less at low, and the rungs have to verify their own work.

Opus 5.6 is different: low is nearly level with medium (58.7 vs 58.9, Terminal-Bench 64.6% vs 66.2%) for 10% less, so `opus-low` replaced `opus-medium` as a rung. A headless round on 2026-12-25 (`bench/results/low-5.6.jsonl`, `bench/run.py`) compared it with its neighbours. Each cell is passes and average cost:

| Task | Sonnet medium | Opus low | Opus medium |
|---|---|---|---|
| t1 brand color | 9/10, $0.05 | 10/10, $0.09 | 2/2, $0.09 |
| t2 discount | 2/2, $0.06 | 3/3, $0.08 | 2/2, $0.07 |
| t3 billing drift | 2/2, $0.05 | 2/2, $0.12 | 2/2, $0.08 |
| t4 semver | 2/2, $0.29 | 2/2, $0.68 | 2/2, $0.79 |
| t5 regex | 2/2, $0.46 | 2/2, $1.30 | 2/2, $1.25 |
| t6 max-k | 1/1, $0.09 | 2/2, $0.18 | 2/2, $0.18 |
| **all six** | **18/19, $0.99** | **21/21, $2.43** | **12/12, $2.46** |

A second Sonnet t6 run was stopped unfinished after 13 minutes (the first took under a minute) and isn't counted.

On these tasks low cost about the same as medium, so the saving rests on the AA figure. The one Sonnet failure was a dropped space in a CSS line, which the grader counts as a collateral edit. Headless costs aren't comparable with the subagent table above.

`opus-low` doesn't replace `sonnet-medium`: it costs about twice as much, and on well-specified, checkable work a cheap first attempt plus escalation still costs less.

## Main-session model

The rungs work under any main model, but the main thread pays for every turn of conversation, review, and routing. Based on the table:
- **Sonnet 5.6 medium** is the cheapest main model with enough judgment to route: 49 on v5.1, above what Opus 5.5 high scored (48), for $0.73 per AA task.
- **Opus 5.6 medium** if you want stronger judgment in the main thread. An Opus xhigh main thread costs about 2.1× as much as Opus medium per AA task ($3.35 vs $1.58) for 3 more points, and that applies to everything the main thread does itself, including routing and review.

## Limits

- Routing is the main model's judgment. With the per-prompt nudge, Sonnet high delegated a 3-file color change to `haiku`, but did a small feature (t2) itself.
- The hidden graders check only the result. In one run (t5, `opus-high`) the rung replaced the project's existing test file without opening it. It said so in its report, and the original tests passed on its code, but that's why the policy has the main thread read the diff.
- The bench didn't find where Haiku breaks, because every task had a runnable check that the model could iterate against. For unverifiable or long-horizon work, start higher. The policy says so.
- Haiku writes code only for small tasks with a runnable check, the case the bench tested. Otherwise it's a helper for the bigger rungs (searches, triage, check runs). Its cheap price holds only for prompts under 100K tokens; above that it costs 5x.
- A T3 child can hang after finishing its work (1 of 12 DeepSeek bench runs). The router has no timeout for it, so if a child hasn't reported back long after its expected time, check its thread.
- Numbers are tied to Haiku 5.5, Sonnet 5.6 and Opus 5.6. Agents pin full model IDs, so re-check the tables when new models ship.

## Re-running the bench

To bench the rungs, run them as subagents from a Claude Code session with this plugin loaded:

```bash
python3 bench/rungs.py prep WORKDIR haiku,sonnet-medium t1,t2,t3,t4,t5,t6        # copy the tasks, write the briefs
python3 bench/rungs.py status WORKDIR SUBAGENTS_DIR                               # live table, e.g. under `watch -n 5`
python3 bench/rungs.py collect WORKDIR SUBAGENTS_DIR bench/results/mine.jsonl     # grade and record
```

`prep` prints one line per run: the Agent description, the rung and the brief to send. Ask Claude to spawn each one with exactly that description, because `status` and `collect` find the runs by it. `SUBAGENTS_DIR` is `~/.claude/projects/<project>/<session>/subagents`. All 24 runs above cost $6.22 at API prices. `collect` also records whether a run touched the bench folder, where the hidden graders are.

To compare any model and effort, not just the rungs, use the headless runner:

```bash
python3 bench/run.py --configs haiku:medium,sonnet:high --tasks t1,t4 --trials 2 --out bench/results/mine.jsonl
```

This runs headless `claude -p` sessions, which **spend your usage** faster than subagents do. It needs the `claude` CLI on your `PATH` and Python 3.9 or later; the runner and graders use only the standard library. Default tasks are t1–t5; add t6 with `--tasks`.

Results are appended to `--out`. The default, `bench/results/runs.jsonl`, already holds the recorded runs, and the runner skips any task, config and trial already recorded there without an error. So pass a new `--out` to get fresh numbers, and rerun the same command to resume after an interruption, such as hitting a usage limit. `r.<model>:<effort>` configs run a main session with this plugin loaded and record which rungs it spawned. `--warm` measures only the task turn of an already-warm session; that's the fair way to compare routed and solo cost, but it hasn't been run yet. `--summary bench/results/runs.jsonl` prints the table.

A `t3.<provider>/<model>:<option>=<value>` config runs the task as a T3 Code thread on another provider instead, for example `--configs 't3.opencode/opencode/deepseek-v4.1-flash-free:variant=high'`. It needs the T3 Code app running and spends that provider's quota, not your Claude usage, so it records no cost. Check the quota with `t3 usage limits` and run quota-limited providers with `--jobs 1`.
