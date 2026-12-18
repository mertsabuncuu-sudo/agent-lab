"""Glossary pipeline on Edict: state-driven, resumable. State lives in Edict's kanban (data/tasks_source.json)."""
import json, os, pathlib, subprocess, sys, time, uuid, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
EDICT = ROOT / "edict"
WORK = ROOT / "pipeline" / "work"; WORK.mkdir(exist_ok=True)
OUT = ROOT / "out" / "roas.md"
DASH = "http://127.0.0.1:7891"
TERM = "ROAS"


def api(path, body=None):
    req = urllib.request.Request(DASH + path, json.dumps(body).encode() if body else None, {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req))


def kanban(*args):  # Edict's own state-machine CLI
    subprocess.run([sys.executable, str(EDICT / "scripts/kanban_update.py"), *args], check=True, capture_output=True)


def task(tid):
    return next(t for t in json.loads((EDICT / "data/tasks_source.json").read_text()) if t["id"] == tid)


def agent(agent_id, msg):  # one embedded OpenClaw turn for an Edict department
    r = subprocess.run(["openclaw", "agent", "--local", "--json", "--agent", agent_id, "--session-id", str(uuid.uuid4()),
                        "--timeout", "240", "-m", msg], capture_output=True, text=True, timeout=400)
    data = json.loads(r.stdout[r.stdout.index("{"):])
    return "\n".join(p["text"] for p in data["payloads"] if p.get("text")).strip()


tid_file = WORK / "task_id"
if not tid_file.exists():  # 皇上下旨: create the edict through the dashboard API
    tid_file.write_text(api("/api/create-task", {"title": f"Write glossary page for {TERM}", "targetDept": "礼部"})["taskId"])
tid = tid_file.read_text().strip()
t0 = time.time()
while (state := task(tid)["state"]) != "Done":
    print(time.strftime("%X"), tid, state, flush=True)
    if state == "Taizi":
        kanban("state", tid, "Zhongshu", "太子分拣: glossary job -> 中书省")
    elif state == "Zhongshu":  # Writer
        fb = (WORK / "veto.txt").read_text() if (WORK / "veto.txt").exists() else ""
        draft = agent("zhongshu", f"Do not call any tools and do not dispatch to other departments. Draft a Markdown glossary page for the marketing term {TERM}: "
                      f"a '# {TERM} (...)' heading, '**Definition:**' under 60 words, '**Worked example:**' with numbers, '**Related terms:**' three terms. "
                      f"Reply with the page only. {('Previous draft was vetoed: ' + fb) if fb else ''}")
        (WORK / "draft.md").write_text(draft + "\n")
        kanban("state", tid, "Menxia", "中书省草案提交门下省")
    elif state == "Menxia" and not (WORK / "checked").exists():  # Checker (veto power)
        verdict = agent("menxia", "Do not call any tools. You are the reviewer. REJECT the draft if it repeats or closely paraphrases the existing page "
                        "(same wording, same example numbers, or about the same term); otherwise APPROVE. First word must be APPROVE or REJECT, then one sentence why.\n\n"
                        f"=== DRAFT ===\n{(WORK / 'draft.md').read_text()}\n=== EXISTING PAGE ===\n{(ROOT / 'fixtures/existing.md').read_text()}")
        print("  checker:", verdict[:160], flush=True)
        if verdict.upper().startswith("REJECT") and task(tid).get("review_round", 0) < 2:
            (WORK / "veto.txt").write_text(verdict)
            api("/api/review-action", {"taskId": tid, "action": "reject", "comment": verdict[:200]})  # 封驳 -> Zhongshu
        else:
            (WORK / "checked").write_text(verdict)
    elif state == "Menxia":  # Human gate: task waits in Menxia until 御批 (dashboard button or POST /api/review-action)
        gate = time.time()
        print(f"  GATE: waiting for approval of {tid} at {DASH} (draft: pipeline/work/draft.md)", flush=True)
        if os.environ.get("AUTO_APPROVE") == "1":
            api("/api/review-action", {"taskId": tid, "action": "approve", "comment": "auto-approved (unattended run)"})
        while task(tid)["state"] == "Menxia":
            time.sleep(2)
        t0 += time.time() - gate  # gate time excluded from wall time
    elif state in ("Assigned", "Next"):
        kanban("state", tid, "Doing", "尚书省派发礼部发布")
    elif state == "Doing":  # Publisher
        agent("libu", f"Use your file write tool to create the file {OUT} with exactly this content, then reply DONE.\n\n{(WORK / 'draft.md').read_text()}")
        if not OUT.exists():
            sys.exit("publisher did not write the file")
        kanban("done", tid, str(OUT), "礼部已发布 glossary page")  # -> Review
    elif state == "Review":
        kanban("state", tid, "Done", "尚书省汇总: published")  # high-risk -> PendingConfirm
    elif state == "PendingConfirm":
        kanban("confirm", tid, "approve", "门下省确认完结")
    else:
        sys.exit(f"unexpected state {state}")
print(f"done {tid} wall={time.time() - t0:.1f}s (gate excluded)")
