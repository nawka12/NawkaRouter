#!/usr/bin/env python3
"""Bench the rungs as in-session subagents instead of headless `claude -p` sessions.

  python3 bench/rungs.py prep WORKDIR haiku,sonnet-medium t1,t2 [TRIALS]
  python3 bench/rungs.py status WORKDIR SUBAGENTS_DIR            # live table: wrap it in `watch -n 5`
  python3 bench/rungs.py collect WORKDIR SUBAGENTS_DIR OUT.jsonl  # grade finished runs, append to OUT

prep copies each task's repo and writes a brief next to it, then prints one line per run:
the Agent description to use, the rung, and the brief's path. Spawn each run with exactly
that description; status and collect find the run's transcript by it. SUBAGENTS_DIR is
~/.claude/projects/<project>/<session>/subagents. Cost is computed from the transcript's
token counts at API prices and includes any agents the rung spawned.
"""
import json
import pathlib
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

HERE = pathlib.Path(__file__).resolve().parent
# $/MTok: input, 5m cache write, 1h cache write, cache read, output (platform.claude.com pricing, 2026-12-22)
PRICES = {"claude-haiku-5-5": (.10, .125, .20, .01, .50), "claude-sonnet-5-6": (2, 2.5, 4, .10, 10),
          "claude-opus-5-6": (4, 5, 8, .20, 20)}
BRIEF = """Your project directory is {run}
Work only inside it: don't read or search anywhere else on this machine. Use only Python's standard library; don't install packages or use the network.

{prompt}"""


def cost(model, u):
    p = PRICES[model]
    c = u.get("cache_creation") or {}
    w1h = c.get("ephemeral_1h_input_tokens", 0)
    w5m = u["cache_creation_input_tokens"] - w1h
    prompt = u["input_tokens"] + w5m + w1h + u["cache_read_input_tokens"]
    tier = 5 if model == "claude-haiku-5-5" and prompt > 100_000 else 1
    return tier * (u["input_tokens"] * p[0] + w5m * p[1] + w1h * p[2]
                   + u["cache_read_input_tokens"] * p[3] + u["output_tokens"] * p[4]) / 1e6


def load(d):
    """Every subagent in the session: {agent id: its totals}, with nested agents linked to their parent."""
    agents, spawned_by = {}, {}
    for mf in pathlib.Path(d).glob("*.meta.json"):
        meta = json.loads(mf.read_text())
        aid = mf.name.removesuffix(".meta.json")
        lines = []
        for line in (mf.parent / f"{aid}.jsonl").read_text().splitlines():
            try:
                lines.append(json.loads(line))
            except ValueError:  # a line still being written
                pass
        msgs, tools, text, ts = {}, [], "", [r["timestamp"] for r in lines if r.get("timestamp")]
        for r in lines:
            if r.get("type") != "assistant" or r["message"].get("model") not in PRICES:
                continue
            m = r["message"]
            msgs[m["id"]] = (m["model"], r.get("effort"), m["usage"])  # one entry per content block; the last one wins
            for b in m["content"]:
                if b["type"] == "tool_use":
                    tools.append(json.dumps(b["input"]))
                    spawned_by[b["id"]] = aid
                elif b["type"] == "text":
                    text = b["text"]
        when = [datetime.fromisoformat(t.replace("Z", "+00:00")) for t in (ts[:1] + ts[-1:])]
        agents[aid] = {"meta": meta, "msgs": msgs, "tools": tools, "text": text,
                       "secs": round((when[-1] - when[0]).total_seconds()) if when else 0,
                       "cost": sum(cost(m, u) for m, _, u in msgs.values())}
    for a in agents.values():
        a["parent"] = spawned_by.get(a["meta"].get("toolUseId"))
    return agents


def runs(d):
    agents = load(d)
    for aid, a in agents.items():
        m = re.fullmatch(r"bench (\S+) (\S+) #(\d+)", a["meta"].get("description", ""))
        if not m:
            continue
        family, todo = [], [aid]
        while todo:
            x = todo.pop()
            family.append(x)
            todo += [k for k, v in agents.items() if v["parent"] == x]
        msgs = list(a["msgs"].values())
        yield {"task": m[1], "rung": m[2], "trial": int(m[3]), "finished": bool(a["meta"].get("finished")),
               "model": m[2].split("-")[0], "effort": msgs[0][1] if msgs else None,
               "model_id": ",".join(sorted({x[0] for x in msgs})),
               "cost": round(sum(agents[x]["cost"] for x in family), 6), "turns": len(msgs),
               "out_tokens": sum(x[2]["output_tokens"] for x in msgs), "secs": a["secs"],
               "spawned": [agents[x]["meta"]["agentType"] for x in family[1:]],
               # True if the run touched the bench folder, where the hidden graders are
               "peeked": any(str(HERE.parent) in t or "bench/tasks" in t or "grade.py" in t or "cases.json" in t
                             for x in family for t in agents[x]["tools"]),
               "result": a["text"][:300]}


def main():
    cmd, workdir, *rest = sys.argv[1:]
    workdir = pathlib.Path(workdir).resolve()
    if cmd == "prep":
        for rung in rest[0].split(","):
            for t in rest[1].split(","):
                for trial in range(1, int(rest[2] if len(rest) > 2 else 1) + 1):
                    tdir = next((HERE / "tasks").glob(f"{t}*"))
                    run = workdir / tdir.name / f"{rung}-{trial}"
                    shutil.copytree(tdir / "repo", run)  # fails if it exists, so a finished run is never overwritten
                    brief = run.with_suffix(".brief.txt")
                    brief.write_text(BRIEF.format(run=run, prompt=(tdir / "prompt.txt").read_text()))
                    print(f"bench {tdir.name} {rung} #{trial}\tnawka-router:{rung}\t{brief}")
        return
    rows = sorted(runs(rest[0]), key=lambda r: (r["task"], PRICES[r["model_id"]][0] if r["model_id"] else 0, r["rung"]))
    if cmd == "status":
        for r in rows:
            print(f"{r['task']:<18} {r['rung']:<14} #{r['trial']} {'done' if r['finished'] else 'RUNNING':<8}"
                  f"{r['turns']:>3} turns {r['out_tokens']:>7} out {r['secs']:>5}s ${r['cost']:.3f}"
                  + ("  PEEKED" if r["peeked"] else "") + ("  +" + ",".join(r["spawned"]) if r["spawned"] else ""))
        print(f"{sum(r['finished'] for r in rows)}/{len(rows)} done, ${sum(r['cost'] for r in rows):.2f} total")
        return
    out = pathlib.Path(rest[1])
    seen = {(r["task"], r["rung"], r["trial"]) for r in map(json.loads, out.read_text().splitlines())} if out.exists() else set()
    todo = [r for r in rows if r.pop("finished") and (r["task"], r["rung"], r["trial"]) not in seen]

    def grade(r):
        g = subprocess.run([sys.executable, "-I", str(HERE / "tasks" / r["task"] / "grade.py"),
                            str(workdir / r["task"] / f"{r['rung']}-{r['trial']}")],
                           capture_output=True, text=True, timeout=400)
        try:
            g = json.loads(g.stdout.strip().splitlines()[-1])
        except (IndexError, ValueError):
            g = {"passed": 0, "total": 1, "fails": [f"grader: {g.stderr[-300:]}"]}
        return r | {"passed": g["passed"], "total": g["total"], "score": round(g["passed"] / g["total"], 3),
                    "pass": g["passed"] == g["total"], "via": "subagent",
                    "fails": g.get("fails") or [k for k, v in g.get("checks", {}).items() if not v]}

    with out.open("a") as f, ThreadPoolExecutor(4) as ex:  # 4: t6 is graded against a 60s limit, so don't crowd the CPU
        for r in ex.map(grade, todo):
            f.write(json.dumps(r) + "\n")
            print(f"{r['task']:<18} {r['rung']:<14} #{r['trial']} pass={r['pass']} {r['passed']}/{r['total']} "
                  f"${r['cost']:.3f} {r['secs']}s peeked={r['peeked']} {r['fails'] or ''}")


if __name__ == "__main__":
    main()
