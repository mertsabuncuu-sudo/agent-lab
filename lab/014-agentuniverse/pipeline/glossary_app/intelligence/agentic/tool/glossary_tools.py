import difflib
from pathlib import Path

from agentuniverse.agent.action.tool.tool import Tool


class CheckerTool(Tool):
    threshold: float = 0.6
    fixtures_dir: str = '../../fixtures'

    def execute(self, draft: str):
        scores = {p.name: difflib.SequenceMatcher(None, draft, p.read_text()).ratio()
                  for p in Path(self.fixtures_dir).glob('*.md')}
        worst = max(scores.values(), default=0.0)
        return {'ok': worst < self.threshold, 'scores': scores}


class PublisherTool(Tool):
    def execute(self, draft: str, path: str):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(draft)
        return path
