"""Run the research agent in setups A to D on the same tickets, and measure each run. Standard library only.

    python3 run.py plan   <trial folder>                      # what would run, free
    python3 run.py run    <trial folder> --budget 15 [--runs 4] [--jobs 3]   # paid: starts Claude
    python3 run.py table  <trial folder>                      # results, free
    python3 run.py blind  <trial folder>                      # copy the reports under random names, for scoring

The trial folder holds, for each ticket: tickets/<ticket>/prompt.md, key.md, and a workspace from before the fix in
snapshots/<ticket>/. Setups A and C need an index there (.codegraph/),
setup D one in cbm/<ticket>/ (CBM_CACHE_DIR). It stays outside this repository when the code is private.
Each run is one `claude -p` with only that agent's instructions and tools: no user or project settings, no other MCP
servers. Runs go in a mixed order, and a run that already has a result is not repeated.
"""

import argparse
import concurrent.futures
import contextlib
import json
import os
import random
import re
import statistics
import subprocess
import sys
import threading
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
AGENTS = {setup: os.path.join(HERE, f"agent-{setup.lower()}.md") for setup in "ABCD"}
MAX_RUN = 1.20  # dollars: a run that costs more is stopped and counted as failed
CODEGRAPH = os.environ.get("CODEGRAPH", "codegraph")
CBM = os.environ.get("CBM", "codebase-memory-mcp")
ONE_INDEX = threading.Lock()  # one index server at a time: two on one folder share settings, or the second one stops


def agent(setup):
    """(model, max turns, tools, instructions) of the setup's agent file."""
    with open(AGENTS[setup], encoding="utf-8") as f:
        _, head, body = f.read().split("---\n", 2)
    field = dict(line.split(": ", 1) for line in head.strip().splitlines())
    # Inside the plugin the server has a longer name than when it is given with --mcp-config, as here.
    tools = [t.strip().replace("mcp__plugin_openedx_codegraph__", "mcp__codegraph__") for t in field["tools"].split(",")]
    return field["model"], field["maxTurns"], tools, body


def command(setup, cache=""):
    model, turns, tools, body = agent(setup)
    servers = {}
    if setup == "D":
        servers["codebase-memory"] = {"command": CBM, "args": [], "env": {"CBM_CACHE_DIR": cache, "CBM_MEM_BUDGET_MB": "5771"}}
    elif setup != "B":
        # Without NO_DAEMON, runs in one folder share a server, and with it the tools of whichever run came first.
        env = {"CODEGRAPH_TELEMETRY": "0", "DO_NOT_TRACK": "1", "CODEGRAPH_NO_DAEMON": "1"}
        if setup == "C":  # A keeps codegraph's defaults, as plugin version 0.7.1 does
            env["CODEGRAPH_MCP_TOOLS"] = "callers,impact,search,node"
        servers["codegraph"] = {"command": CODEGRAPH, "args": ["serve", "--mcp"], "env": env}
    return ["claude", "-p", "--model", model, "--max-turns", turns, "--max-budget-usd", str(MAX_RUN),
            "--system-prompt", body, "--tools", ",".join(t for t in tools if not t.startswith("mcp__")),
            "--allowedTools", ",".join(tools), "--setting-sources", "", "--strict-mcp-config",
            "--mcp-config", json.dumps({"mcpServers": servers}), "--no-session-persistence",
            "--output-format", "stream-json", "--verbose"]


def tickets(trial):
    return sorted(os.listdir(os.path.join(trial, "tickets")))


def missing(trial):
    out = []
    for ticket in tickets(trial):
        for path in (f"tickets/{ticket}/prompt.md", f"tickets/{ticket}/key.md", f"snapshots/{ticket}/.codegraph",
                     f"cbm/{ticket}"):
            if not os.path.exists(os.path.join(trial, path)):
                out.append(path)
    return out


def measure(lines, workspace):
    """What one run used, from Claude's own stream."""
    out = {"calls": {}, "read_chars": 0, "chars": {}, "steps": 0, "report": "", "usd": None, "ok": False}
    names, steps, read = {}, set(), set()
    for line in lines:
        try:
            event = json.loads(line)
        except ValueError:
            continue
        message = event.get("message") or {}
        content = message.get("content") if isinstance(message.get("content"), list) else []
        if event.get("type") == "system" and event.get("subtype") == "init":
            out.update(tools=event.get("tools"), model=event.get("model"), servers=event.get("mcp_servers"))
        if event.get("type") == "assistant" and message.get("id"):
            steps.add(message["id"])
        for block in content:
            if block.get("type") == "tool_use":
                name = re.sub("^mcp__codebase-memory__", "cbm_", block["name"].replace("mcp__codegraph__", ""))
                names[block["id"]] = name
                out["calls"][name] = out["calls"].get(name, 0) + 1
                if name == "Read" and (block.get("input") or {}).get("file_path"):
                    read.add(os.path.relpath(os.path.realpath(os.path.join(workspace, block["input"]["file_path"])),
                                             os.path.realpath(workspace)))
            elif block.get("type") == "tool_result":
                body = block.get("content")
                size = len(body) if isinstance(body, str) else sum(len(b.get("text", "")) for b in body or [])
                name = names.get(block.get("tool_use_id"), "?")
                out["chars"][name] = out["chars"].get(name, 0) + size
        if event.get("type") == "result":
            usage = event.get("usage") or {}
            out.update(usd=event.get("total_cost_usd"), seconds=round((event.get("duration_ms") or 0) / 1000),
                       report=event.get("result") or "", ok=event.get("subtype") == "success" and not event.get("is_error"),
                       tokens={k: usage.get(k, 0) for k in ("input_tokens", "cache_creation_input_tokens",
                                                            "cache_read_input_tokens", "output_tokens")})
    if any(s.get("status") != "connected" for s in out.get("servers") or []):
        out["ok"] = False  # a run without its index says nothing about the index
    out["steps"] = len(steps)
    out["read_chars"] = sum(out["chars"].values())
    # A file that was read and is named in the report was relevant.
    out["files_read"] = sorted(read)
    out["files_used"] = sorted(f for f in read if os.path.basename(f) in out["report"])
    out["references"], out["bad_references"] = references(out["report"], workspace)
    return out


def references(report, workspace):
    """(how many path:line the report cites, those that no file in the workspace has)."""
    cited = sorted(set(re.findall(r"([\w./-]+\.(?:py|jsx?|tsx?|html|toml|yml|yaml|json|cfg)):(\d+)", report)))
    files = [os.path.relpath(os.path.join(d, name), workspace)
             for d, dirs, names in os.walk(workspace) if ".codegraph" not in d for name in names] if cited else []
    bad = []
    for path, line in cited:
        clean = path.lstrip("./")
        clean = clean.split(".../", 1)[-1]
        found = [f for f in files if f == clean or f.endswith("/" + clean)]
        if not any(_lines(os.path.join(workspace, f)) >= int(line) for f in found):
            bad.append(f"{path}:{line}")
    return len(cited), bad


def _lines(path):
    with open(path, errors="replace") as f:
        return sum(1 for _ in f)


def one(trial, ticket, setup, number):
    workspace = os.path.realpath(os.path.join(trial, "snapshots", ticket))
    with open(os.path.join(trial, "tickets", ticket, "prompt.md"), encoding="utf-8") as f:
        prompt = f.read()
    env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE")}  # not a part of the session that starts it
    with ONE_INDEX if setup != "B" else contextlib.nullcontext():
        r = subprocess.run(command(setup, os.path.realpath(os.path.join(trial, "cbm", ticket))), input=prompt, cwd=workspace,
                           env=env, capture_output=True, text=True, timeout=1200)
    result = measure(r.stdout.splitlines(), workspace)
    result.update(ticket=ticket, setup=setup, run=number, error=r.stderr[-500:])
    os.makedirs(os.path.join(trial, "runs"), exist_ok=True)
    os.makedirs(os.path.join(trial, "streams"), exist_ok=True)
    with open(os.path.join(trial, "streams", f"{ticket}-{setup}-{number}.jsonl"), "w", encoding="utf-8") as f:
        f.write(r.stdout)
    with open(_file(trial, ticket, setup, number), "w", encoding="utf-8") as f:
        json.dump(result, f, indent=1)
    return result


def _file(trial, ticket, setup, number):
    return os.path.join(trial, "runs", f"{ticket}-{setup}-{number}.json")


def results(trial):
    out = []
    for name in sorted(os.listdir(os.path.join(trial, "runs"))) if os.path.isdir(os.path.join(trial, "runs")) else []:
        with open(os.path.join(trial, "runs", name), encoding="utf-8") as f:
            out.append(json.load(f))
    return out


def todo(trial, runs, only=""):
    """Runs left to do, mixed so that a busy hour does not fall on one setup."""
    jobs = [(t, s, n) for n in range(1, runs + 1) for t in tickets(trial) for s in AGENTS]
    random.Random(11).shuffle(jobs)
    jobs.sort(key=lambda j: j[2])
    return [j for j in jobs if not os.path.exists(_file(trial, *j)) and re.search(only, f"{j[0]}-{j[1]}-{j[2]}")]


def run_all(trial, runs, jobs, budget, only=""):
    """Never starts a run that could take the total over the budget."""
    lock, spent = threading.Lock(), sum(r["usd"] or 0 for r in results(trial))
    state = {"spent": spent, "held": 0.0}

    def work(job):
        with lock:
            if state["spent"] + state["held"] + MAX_RUN > budget:
                return print("not started, budget:", *job, flush=True)
            state["held"] += MAX_RUN
        cost = MAX_RUN
        try:
            r = one(trial, *job)
            cost = r["usd"] if r["usd"] is not None else MAX_RUN
            print(*job, "ok" if r["ok"] else "FAILED " + r["error"][-200:], f"${cost:.2f}", f"{r['steps']} steps", flush=True)
        except subprocess.TimeoutExpired:
            print(*job, "FAILED: over 20 minutes", flush=True)
        finally:
            with lock:
                state["held"] -= MAX_RUN
                state["spent"] += cost
        return None

    with concurrent.futures.ThreadPoolExecutor(jobs) as pool:
        list(pool.map(work, todo(trial, runs, only)))
    print(f"spent ${state['spent']:.2f} of ${budget:.2f}")


def table(trial):
    rows = ["| Ticket | Setup | Runs | Cost, median (range) | Characters read | Steps | Tool calls | Index calls | Files read (named in the report) | Wrong references |",
            "|---|---|---|---|---|---|---|---|---|---|"]
    everything = results(trial)
    for ticket in tickets(trial):
        for setup in AGENTS:
            done = [r for r in everything if (r["ticket"], r["setup"]) == (ticket, setup)]
            good = [r for r in done if r["ok"]]
            if not good:
                continue
            mid = lambda key: statistics.median(key(r) for r in good)  # noqa: E731
            usd = [r["usd"] for r in good]
            rows.append(f"| {ticket} | {setup} | {len(good)} of {len(done)} | ${mid(lambda r: r['usd']):.2f} "
                        f"(${min(usd):.2f} to ${max(usd):.2f}) | {mid(lambda r: r['read_chars']):,.0f} "
                        f"| {mid(lambda r: r['steps']):.0f} "
                        f"| {mid(lambda r: sum(r['calls'].values())):.0f} "
                        f"| {mid(lambda r: sum(n for c, n in r['calls'].items() if c.startswith(('codegraph', 'cbm')))):.0f} "
                        f"| {mid(lambda r: len(r['files_read'])):.0f} ({mid(lambda r: len(r['files_used'])):.0f}) "
                        f"| {sum(len(r['bad_references']) for r in good)} of {sum(r['references'] for r in good)} |")
    return "\n".join(rows)


def blind(trial):
    """Reports under random names; names.json says which is which and is opened after scoring."""
    folder = os.path.join(trial, "blind")
    os.makedirs(folder)
    names = {}
    for r in results(trial):
        if r["ok"]:
            name = f"{r['ticket']}-{uuid.uuid4().hex[:6]}"
            names[name] = [r["ticket"], r["setup"], r["run"]]
            # Say nothing of the tools it had: that would give the setup away.
            text = re.sub(r"(?im)^.*(codegraph|codebase-memory|code index|trace_path|search_graph).*$", "[a line about tools was left out]", r["report"])
            with open(os.path.join(folder, name + ".md"), "w", encoding="utf-8") as f:
                f.write(text)
    with open(os.path.join(trial, "names.json"), "w", encoding="utf-8") as f:
        json.dump(names, f, indent=1)
    return len(names)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("plan", "run", "table", "blind"))
    parser.add_argument("trial")
    parser.add_argument("--runs", type=int, default=4)
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--budget", type=float)
    parser.add_argument("--only", default="", help="a pattern for <ticket>-<setup>-<run>")
    a = parser.parse_args()
    trial = os.path.abspath(a.trial)
    if a.action == "table":
        print(table(trial))
    elif a.action == "blind":
        print(blind(trial), "reports")
    else:
        gone = missing(trial)
        jobs = todo(trial, a.runs, a.only)
        print(len(jobs), "runs left;", "missing: " + ", ".join(gone) if gone else "nothing missing")
        if a.action == "run":
            if gone or not a.budget:
                sys.exit("not started: " + ("files are missing" if gone else "give --budget"))
            run_all(trial, a.runs, a.jobs, a.budget, a.only)


if __name__ == "__main__":
    main()
