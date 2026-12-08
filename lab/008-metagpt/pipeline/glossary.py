"""Glossary pipeline on MetaGPT 0.8.2: Writer -> Checker -> human gate -> Publisher.

Run:      python pipeline/glossary.py ROAS
Resume:   python pipeline/glossary.py ROAS --resume
Config:   METAGPT_PROJECT_ROOT=<this folder> so config/config2.yaml is read.
"""
import asyncio, difflib, os, sys, time
from pathlib import Path

from metagpt.actions import Action, UserRequirement
from metagpt.const import SERDESER_PATH
from metagpt.provider.human_provider import HumanProvider
from metagpt.roles import Role
from metagpt.schema import Message
from metagpt.team import Team
from metagpt.utils.common import any_to_str

ROOT = Path(__file__).resolve().parent.parent
EXISTING = (ROOT / "fixtures" / "existing.md").read_text()
MAX_SIMILARITY = float(os.getenv("MAX_SIMILARITY", "0.5"))


class WriteEntry(Action):
    async def run(self, history):
        term = next(m.content for m in history if m.cause_by == any_to_str(UserRequirement))
        rejections = [m.content for m in history if m.cause_by == any_to_str(DraftRejected)]
        hint = f"\nYour previous draft was rejected: {rejections[-1]}. Write it differently." if rejections else ""
        return await self._aask(
            f"Write a Markdown glossary page for the marketing term {term}. Format:\n"
            f"# {term} (full name)\n\n**Definition:** under 60 words.\n\n"
            "**Worked example:** one example with real numbers.\n\n**Related terms:** exactly three terms.\n"
            f"Do not copy this existing page:\n{EXISTING}{hint}\nReturn only the page."
        )


class DraftRejected(Action):
    pass


class CheckEntry(Action):  # no model call: plain similarity against the existing pages
    async def run(self, history):
        draft = [m for m in history if m.cause_by == any_to_str(WriteEntry)][-1].content
        await asyncio.sleep(float(os.getenv("CHECK_DELAY", "0")))  # test hook for kill-during-check
        ratio = difflib.SequenceMatcher(None, draft, EXISTING).ratio()
        if ratio > MAX_SIMILARITY:
            return Message(content=f"similarity {ratio:.2f} > {MAX_SIMILARITY}", cause_by=DraftRejected)
        return Message(content=draft, cause_by=CheckEntry)


class HumanApprove(Action):  # runs on HumanProvider: _aask() is input()
    async def run(self, history):
        draft = [m for m in history if m.cause_by == any_to_str(CheckEntry)][-1].content
        answer = await self._aask(f"\n----- DRAFT -----\n{draft}\n-----------------\nType 'approve' to publish: ")
        if answer.strip().lower() != "approve":
            return Message(content=f"human said: {answer}", cause_by=DraftRejected)
        return Message(content=draft, cause_by=HumanApprove)


class Publish(Action):
    async def run(self, history):
        draft = [m for m in history if m.cause_by == any_to_str(HumanApprove)][-1].content
        out = ROOT / "out" / "roas.md"
        out.parent.mkdir(exist_ok=True)
        out.write_text(draft.strip() + "\n")
        return f"published {out.name}"


def role(name, action, watch, **kw):
    r = Role(name=name, profile=name, **kw)
    r.set_actions([action])
    r._watch(watch)
    return r


async def main(term, resume):
    stg = SERDESER_PATH / "team"
    if resume:
        team = Team.deserialize(stg)
        idea = team.idea  # same as metagpt CLI --recover-path
        for a in team.env.get_role("Approver").actions:  # deserialize drops is_human on actions
            a.llm = HumanProvider(None)
    else:
        team = Team()
        team.hire([
            role("Writer", WriteEntry, [UserRequirement, DraftRejected]),
            role("Checker", CheckEntry, [WriteEntry]),
            role("Approver", HumanApprove, [CheckEntry], is_human=True),
            role("Publisher", Publish, [HumanApprove]),
        ])
        idea = term
    t0 = time.time()
    await team.run(n_round=10, idea=idea)
    cm = team.cost_manager
    print(f"wall={time.time() - t0:.1f}s prompt_tokens={cm.total_prompt_tokens} "
          f"completion_tokens={cm.total_completion_tokens}")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1], "--resume" in sys.argv))
