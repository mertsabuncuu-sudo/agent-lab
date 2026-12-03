#!/usr/bin/env python3
"""Daily hands-on runner: Opus installs one tool in a sandbox and runs the shared task with it.

    python3 hands_on.py            next tool from hands_on_queue.json, run, commit, push
    python3 hands_on.py --dry      run but do not commit or push
    python3 hands_on.py --repo X   run a specific owner/repo

Safety: the agent runs inside Claude Code's sandbox (sandbox.json): it can write only to today's
work folder, cannot read secrets, and reaches only package registries, GitHub and the local
model bridge. User-level Claude settings are not loaded. git push happens here, never in the agent.
"""
import datetime, glob, json, os, re, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MODEL = os.environ.get("HANDS_MODEL", "opus")
BUDGET_MIN = 60
SHIM_LOG = ROOT / "harness" / "shim.log.jsonl"


def sh(*a, cwd=ROOT, check=True, timeout=180):
    return subprocess.run(a, cwd=cwd, check=check, capture_output=True, text=True, timeout=timeout).stdout.strip()


def claude_bin():
    ext = sorted(glob.glob(str(Path.home() / ".vscode/extensions/anthropic.claude-code-*-darwin-arm64")))
    if ext and (Path(ext[-1]) / "resources/native-binary/claude").exists():
        return str(Path(ext[-1]) / "resources/native-binary/claude")
    return shutil.which("claude") or sys.exit("claude not found")


def notify(msg):
    subprocess.run(["osascript", "-e", 'display notification "%s" with title "agent-lab"' % msg.replace('"', "'")], capture_output=True)


def shim_up():
    try:
        import urllib.request
        urllib.request.urlopen("http://127.0.0.1:8799/v1/models", timeout=3)
        return None
    except Exception:
        p = subprocess.Popen([sys.executable, str(ROOT / "harness" / "shim.py")], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(2)
        return p


def main():
    dry = "--dry" in sys.argv
    if not dry:
        sh("git", "pull", "--rebase", "--autostash", check=False)
    done = {json.loads(p.read_text())["repo"] for p in ROOT.glob("lab/*/run.json")}
    if "--repo" in sys.argv:
        repo = sys.argv[sys.argv.index("--repo") + 1]
    else:
        q = json.loads((ROOT / "hands_on_queue.json").read_text())
        repo = next((r for r in q if r not in done), None)
        if not repo:
            notify("hands-on queue is empty")
            sys.exit("hands-on queue is empty")
    # Reuse the tool's field-note folder if it has one, else make a new entry number.
    slug = re.sub(r"[^a-z0-9]+", "-", repo.split("/")[1].lower()).strip("-")
    existing = [d for d in (ROOT / "lab").glob("[0-9][0-9][0-9]-*") if (d / "meta.json").exists() and json.loads((d / "meta.json").read_text())["repo"] == repo]
    n = len(list((ROOT / "lab").glob("[0-9][0-9][0-9]-*"))) + 1
    edir = existing[0] if existing else ROOT / "lab" / ("%03d-%s" % (n, slug))
    edir.mkdir(parents=True, exist_ok=True)

    work = ROOT / "work" / ("%s-%s" % (datetime.date.today().isoformat(), slug))
    if work.exists():
        shutil.rmtree(work)
    (work / "fixtures").mkdir(parents=True)
    shutil.copy(ROOT / "harness" / "TASK.md", work / "TASK.md")
    shutil.copy(ROOT / "harness" / "fixtures" / "existing.md", work / "fixtures" / "existing.md")

    shim = shim_up()
    log_start = SHIM_LOG.stat().st_size if SHIM_LOG.exists() else 0
    prompt = (ROOT / "tasks" / "hands-on.md").read_text() + "\n\n---\nTool: %s (https://github.com/%s)\n" % (repo, repo)
    t0 = time.time()
    r = subprocess.run([claude_bin(), "-p", prompt, "--model", MODEL, "--settings", str(ROOT / "sandbox.json"), "--setting-sources", "",
                        "--strict-mcp-config", "--disable-slash-commands", "--no-session-persistence",
                        "--allowedTools", "Bash,Read,Write,Edit,Glob,Grep", "--output-format", "json"],
                       cwd=work, capture_output=True, text=True, timeout=BUDGET_MIN * 60 + 600, stdin=subprocess.DEVNULL)
    secs = round(time.time() - t0)
    if shim:
        shim.terminate()

    agent = {}
    try:
        res = json.loads(r.stdout)
        u = res.get("usage") or {}
        agent = {"turns": res.get("num_turns"), "out_tokens": u.get("output_tokens"), "cost_usd_equiv": round(res.get("total_cost_usd") or 0, 2), "reply": (res.get("result") or "")[:200]}
    except Exception:
        agent = {"error": (r.stdout[-300:] + r.stderr[-300:])}
    calls = []
    if SHIM_LOG.exists():
        with SHIM_LOG.open() as f:
            f.seek(log_start)
            calls = [json.loads(l) for l in f if l.strip()]

    if not (work / "RUN.md").exists():
        notify("hands-on %s: no RUN.md" % repo)
        sys.exit("no RUN.md; work folder kept at %s\n%s" % (work, json.dumps(agent)[:600]))
    text = (work / "RUN.md").read_text()
    text = text.replace(str(work), ".").replace(str(Path.home()), "~")
    (edir / "RUN.md").write_text(text)
    for sub in ("pipeline", "out"):
        if (work / sub).exists():
            if (edir / sub).exists():
                shutil.rmtree(edir / sub)
            shutil.copytree(work / sub, edir / sub, ignore=shutil.ignore_patterns(".venv", "node_modules", "__pycache__", "*.pyc", ".git"))
    m = re.search(r"^Result:\s*(.+)$", text, re.M)
    run = {"repo": repo, "date": datetime.date.today().isoformat(), "result": m.group(1).strip() if m else "unknown", "agent_model": MODEL,
           "agent_minutes": round(secs / 60, 1), "agent": agent, "bridge_model": "haiku", "bridge_calls": len(calls),
           "bridge_tokens_in": sum(c.get("in", 0) for c in calls), "bridge_tokens_out": sum(c.get("out", 0) for c in calls)}
    (edir / "run.json").write_text(json.dumps(run, indent=1) + "\n")
    print(json.dumps(run, indent=1))
    if dry:
        return
    if (ROOT / "run.py").exists():
        sh(sys.executable, "run.py", "--index")
    sh("git", "add", "lab/" + edir.name, "README.md")
    sh("git", "commit", "-q", "-m", "%s %s: hands-on run (%s)\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" % (edir.name[:3], repo, run["result"]))
    sh("git", "push", "-q", timeout=120)
    shutil.rmtree(work, ignore_errors=True)
    notify("%s hands-on: %s" % (repo, run["result"]))


if __name__ == "__main__":
    main()
