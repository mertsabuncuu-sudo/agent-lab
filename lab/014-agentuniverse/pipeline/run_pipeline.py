"""Glossary pipeline on agentUniverse: writer agent -> checker tool -> human gate -> publisher tool."""
import os, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.chdir(ROOT)

from agentuniverse.base.agentuniverse import AgentUniverse
from agentuniverse.agent.agent_manager import AgentManager
from agentuniverse.agent.action.tool.tool_manager import ToolManager

AgentUniverse().start(config_path=str(ROOT / 'pipeline/glossary_app/config/config.toml'), core_mode=True)


def human_gate(draft: str) -> bool:
    """Pause point: a person approves the draft. AUTO_APPROVE=1 for unattended runs."""
    print('----- DRAFT FOR APPROVAL -----\n' + draft + '\n------------------------------')
    if os.environ.get('AUTO_APPROVE') == '1':
        print('[gate] auto-approved')
        return True
    return input('Publish? [y/N] ').strip().lower() == 'y'


def main(term='ROAS', max_attempts=3):
    t0 = time.time()
    writer = AgentManager().get_instance_obj('writer_agent')
    checker = ToolManager().get_instance_obj('checker_tool')
    for attempt in range(1, max_attempts + 1):
        draft = writer.run(input=term).get_data('output')                    # step 1
        verdict = checker.run(draft=draft)                                   # step 2
        print(f'[checker] attempt {attempt}: {verdict}')
        if verdict['ok']:
            break
    else:
        sys.exit('checker rejected every draft')
    t_gate = time.time()
    if not human_gate(draft):                                                # step 3
        sys.exit('not approved')
    gate_s = time.time() - t_gate
    path = ToolManager().get_instance_obj('publisher_tool').run(draft=draft, path=f'out/{term.lower()}.md')  # step 4
    print(f'[done] wrote {path}; wall time excl. gate: {time.time() - t0 - gate_s:.2f}s')


if __name__ == '__main__':
    main(*sys.argv[1:2])
