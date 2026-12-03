#!/usr/bin/env python3
"""Daily runner: one repository from the queue becomes one field note.

    python3 run.py            take the next repo, write the entry, commit, push
    python3 run.py --dry      do everything except commit and push
    python3 run.py --index    only rebuild README.md from the entries
    python3 run.py --adopt D  take NOTE.md and try.sh from folder D instead of calling the model

The script does the deterministic part (clone, digest, repo stats, validation, index, git).
A small model does only the writing, with read and write tools and no shell.
The cloned code is never executed on this machine; `try.sh` runs in CI.
"""
import datetime, glob, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MODEL = os.environ.get("LAB_MODEL", "haiku")
TOOLS = "Read,Glob,Grep,Write"
MAX_NOTE_CHARS, MAX_TRY_LINES = 6000, 40
# try.sh only ever runs in CI (read-only token, no secrets), so the documented `curl | sh` installers are allowed.
BANNED_TRY = ("sudo", "rm -rf /", "ssh ", "scp ", "base64 -d", "GITHUB_TOKEN", "secrets.")


def sh(*a, cwd=ROOT, check=True, timeout=180):
    return subprocess.run(a, cwd=cwd, check=check, capture_output=True, text=True, timeout=timeout).stdout.strip()


def claude_bin():
    ext = sorted(glob.glob(str(Path.home() / ".vscode/extensions/anthropic.claude-code-*-darwin-arm64")))
    cand = [Path(ext[-1]) / "resources/native-binary/claude"] if ext else []
    cand.append(Path(shutil.which("claude") or "/nonexistent"))
    for c in cand:
        if c.exists():
            return str(c)
    sys.exit("claude binary not found")


def notify(msg):
    subprocess.run(["osascript", "-e", 'display notification "%s" with title "agent-lab"' % msg.replace('"', "'")], capture_output=True)


def digest(src, out):
    """A bounded summary of the clone so the writer reads one file instead of browsing."""
    parts = ["# Digest\n"]
    tree = []
    for p in sorted(src.rglob("*")):
        rel = p.relative_to(src)
        if rel.parts[0] in (".git", "node_modules") or len(rel.parts) > 2:
            continue
        tree.append(str(rel) + ("/" if p.is_dir() else ""))
    parts.append("## File tree (depth 2, first 150)\n```\n%s\n```\n" % "\n".join(tree[:150]))
    for name, n in (("README.md", 260), ("readme.md", 260), ("README.rst", 200), ("package.json", 70), ("pyproject.toml", 80), ("Cargo.toml", 50), ("go.mod", 30)):
        f = src / name
        if f.exists():
            lines = f.read_text(encoding="utf-8", errors="replace").splitlines()[:n]
            lines = [l[:400] for l in lines]
            parts.append("## %s (first %d lines)\n````\n%s\n````\n" % (name, n, "\n".join(lines)))
    ex = [str(p.relative_to(src)) for d in ("examples", "example", "docs", "cookbook") for p in sorted((src / d).glob("*"))[:25] if (src / d).exists()]
    if ex:
        parts.append("## Examples and docs (names only)\n```\n%s\n```\n" % "\n".join(ex))
    out.write_text("\n".join(parts), encoding="utf-8")


def entries():
    out = []
    for d in sorted((ROOT / "lab").glob("[0-9][0-9][0-9]-*")):
        m = d / "meta.json"
        if not m.exists() and (d / "run.json").exists():  # hands-on entry without a field note
            j = json.loads((d / "run.json").read_text(encoding="utf-8"))
            m.write_text(json.dumps({"repo": j["repo"], "date": j["date"]}, indent=1) + "\n", encoding="utf-8")
        if m.exists():
            e = json.loads(m.read_text(encoding="utf-8"))
            e["dir"] = d.name
            note = (d / "NOTE.md").read_text(encoding="utf-8") if (d / "NOTE.md").exists() else ""
            v = re.search(r"^Verdict:\s*(.+)$", note, re.M)
            e["verdict"] = v.group(1).strip() if v else ""
            r = d / "result.json"
            e["ci"] = json.loads(r.read_text(encoding="utf-8")) if r.exists() else None
            h = d / "run.json"
            e["run"] = json.loads(h.read_text(encoding="utf-8")) if h.exists() else None
            out.append(e)
    return out


def index():
    es = entries()
    rows = []
    for e in reversed(es):
        ci = "pending" if e["ci"] is None else ("installs in %ss" % e["ci"].get("seconds", "?") if e["ci"].get("exit") == 0 else "smoke test fails")
        run = "not yet" if not e["run"] else "[%s](lab/%s/RUN.md)" % (e["run"]["result"], e["dir"])
        first = "RUN.md" if e["run"] else "NOTE.md"
        rows.append("| [%s](lab/%s/%s) | [%s](https://github.com/%s) | %s | %s | %s | %s |" % (
            e["dir"][:3], e["dir"], first, e["repo"], e["repo"], e.get("language") or "", ci, run, e["verdict"].replace("|", "/")))
    tpl = (ROOT / "tasks" / "README.tpl.md").read_text(encoding="utf-8")
    (ROOT / "README.md").write_text(tpl.replace("{{COUNT}}", str(len(es))).replace("{{ROWS}}", "\n".join(rows) or "| | | | | | |"), encoding="utf-8")


def main():
    if "--index" in sys.argv:
        return index()
    dry = "--dry" in sys.argv
    if not dry:
        sh("git", "pull", "--rebase", "--autostash", check=False)
    q = json.loads((ROOT / "queue.json").read_text(encoding="utf-8"))
    done = {e["repo"] for e in entries()}
    nxt = next((r for r in q if r not in done), None)
    if not nxt:
        notify("queue is empty")
        sys.exit("queue is empty: add repositories to queue.json")
    n = len(done) + 1
    slug = re.sub(r"[^a-z0-9]+", "-", nxt.split("/")[1].lower()).strip("-")
    edir = ROOT / "lab" / ("%03d-%s" % (n, slug))
    edir.mkdir(parents=True, exist_ok=True)

    info = json.loads(sh("gh", "api", "repos/" + nxt))
    meta = {"repo": nxt, "date": datetime.date.today().isoformat(), "description": info.get("description") or "",
            "stars": info.get("stargazers_count"), "language": info.get("language"), "license": (info.get("license") or {}).get("spdx_id"),
            "last_push": (info.get("pushed_at") or "")[:10], "model": MODEL}

    adopt = sys.argv[sys.argv.index("--adopt") + 1] if "--adopt" in sys.argv else None
    r = subprocess.CompletedProcess([], 0, "", "")
    if adopt:  # reuse files a previous run already wrote (e.g. after a validator fix) instead of calling the model again
        for f in ("NOTE.md", "try.sh"):
            shutil.copy(Path(adopt) / f, edir / f)
    else:
        with tempfile.TemporaryDirectory(prefix="agent-lab-") as tmp:
            tmp = Path(tmp)
            sh("git", "clone", "--depth", "1", "--quiet", "https://github.com/%s.git" % nxt, str(tmp / "src"), cwd=tmp, timeout=300)
            meta["commit"] = sh("git", "rev-parse", "--short", "HEAD", cwd=tmp / "src")
            digest(tmp / "src", tmp / "digest.md")
            prompt = (ROOT / "tasks" / "daily.md").read_text(encoding="utf-8") + "\n\n---\nENTRY_DIR: %s\nDIGEST: %s\nSRC: %s\nRepository: %s\n" % (
                edir, tmp / "digest.md", tmp / "src", nxt)
            r = subprocess.run([claude_bin(), "-p", prompt, "--model", MODEL, "--allowedTools", TOOLS, "--add-dir", str(tmp), "--output-format", "json"],
                               cwd=ROOT, capture_output=True, text=True, timeout=900)
    try:
        res = json.loads(r.stdout)
        u = res.get("usage") or {}
        meta["tokens_in"] = (u.get("input_tokens") or 0) + (u.get("cache_creation_input_tokens") or 0)
        meta["tokens_cached"] = u.get("cache_read_input_tokens") or 0  # context re-read from cache on each turn, billed at a fraction
        meta["turns"] = res.get("num_turns")
        meta["tokens_out"] = u.get("output_tokens")
        meta["cost_usd"] = round(res.get("total_cost_usd") or 0, 4)
    except Exception:
        pass

    # Validation: the writer may only have touched its own folder, and the files must be sane.
    note, tr = edir / "NOTE.md", edir / "try.sh"
    problems = []
    if not note.exists() or "Verdict:" not in note.read_text(encoding="utf-8"):
        problems.append("NOTE.md missing or has no verdict")
    elif len(note.read_text(encoding="utf-8")) > MAX_NOTE_CHARS or "/Users/" in note.read_text(encoding="utf-8") or "/private/" in note.read_text(encoding="utf-8"):
        problems.append("NOTE.md too long or leaks a local path")
    if not tr.exists():
        problems.append("try.sh missing")
    else:
        t = tr.read_text(encoding="utf-8")
        code = "\n".join(l.split(" #")[0] for l in t.splitlines() if not l.lstrip().startswith("#"))  # comments may say "no sudo"
        if len(t.splitlines()) > MAX_TRY_LINES or any(b in code for b in BANNED_TRY):
            problems.append("try.sh too long or uses a banned command")
    changed = [l[3:] for l in sh("git", "status", "--porcelain", "--untracked-files=all").splitlines()]
    stray = [c for c in changed if not c.startswith("lab/%s/" % edir.name)]
    if stray and not dry:
        problems.append("files changed outside the entry: %s" % ", ".join(stray[:5]))
    if problems:
        shutil.move(str(edir), str(ROOT / (".failed-%s-%s" % (edir.name, datetime.datetime.now().strftime("%H%M%S")))))
        notify("entry rejected: " + problems[0])
        sys.exit("rejected: " + "; ".join(problems) + "\n" + r.stdout[-400:] + r.stderr[-400:])

    (edir / "meta.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    os.chmod(tr, 0o755)
    index()
    print("entry %s: %s tokens in, %s out, $%s" % (edir.name, meta.get("tokens_in"), meta.get("tokens_out"), meta.get("cost_usd")))
    if dry:
        return
    sh("git", "add", "lab/" + edir.name, "README.md")
    sh("git", "commit", "-q", "-m", "%03d %s: field note" % (n, nxt))
    sh("git", "push", "-q", timeout=120)
    notify("%03d %s pushed" % (n, nxt))


if __name__ == "__main__":
    main()
