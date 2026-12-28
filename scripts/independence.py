"""Compare isolated installs. Run from either CI suite, without the application SDKs."""
from pathlib import Path
import subprocess
import sys
import tempfile

CHECK = """
import ast, importlib, importlib.metadata as md, sys
from pathlib import Path
package = sys.argv[1]
assert importlib.util.find_spec(sys.argv[2]) is None
root = Path(importlib.import_module(package).__file__).parent
for f in root.rglob('*.py'):
    for node in ast.walk(ast.parse(f.read_text())):
        if isinstance(node, ast.ImportFrom) and not node.level:
            assert node.module.split('.')[0] in sys.stdlib_module_names | {package}, f
        if isinstance(node, ast.Import):
            for x in node.names:
                assert x.name.split('.')[0] in sys.stdlib_module_names | {package}, f
assert all('extra ==' in dep for dep in md.requires(package) or [])
assert not any(f.suffix in {'.json', '.jsonl', '.csv'} or 'examples' in f.parts
               for f in root.rglob('*'))
"""
PRODUCE = """
import json, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from entry_app import capture
from routing_optimizer import digest, nominate, rank
from routing_optimizer.nomination import attempt_cost
from runpy import run_path
from copy import deepcopy
base = capture()
for style in ('direct', 'metered'):
    for rename in (False, True):
        data = deepcopy(base)
        scope = data['scope']
        if style == 'metered':
            scope['stages']['audit'] = dict(kind='tool')
            for row in data['selection'] + data['holdout']:
                for a in row['attempts']:
                    if a['kind'] == 'model':
                        amount = a.pop('usd')
                        a.update(input_tokens=1000, output_tokens=0,
                                 input_per_million=1000*amount, output_per_million=0)
                row['attempts'].append(dict(stage='audit', kind='tool', ms=None, deployment=None,
                    status='ok', usd=0, id='audit.'+row['case']+'.'+row['plan']))
        if rename:
            # A deployment, its stage and its binding have independent identities.
            scope['application'] = 'system-2'
            scope['source'] = 'telemetry-2'
            scope['entry']['source'] = 'gate-2'
            def change(x):
                if isinstance(x, dict):
                    return {change(k):change(v) for k,v in x.items()}
                if isinstance(x, list):
                    return list(map(change,x))
                return {'summary':'g7','breakdown':'g8','draft':'slot7','bigram@1':'blue@6',
                        'unigram@1':'green@8','sql':'lookup7','review':'slot8'}.get(x,x)
            data = change(data)
            s = data['scope']
            s['stages']['compose'] = s['stages'].pop('slot7')
            for r in data['selection'] + data['holdout']:
                for a in r['attempts']:
                    if a['stage'] == 'slot7':
                        a['stage'] = 'compose'
        data['frozen'] = digest(rank(data['scope'], data['selection']))
        packet = nominate(data)
        Path(style + str(rename)).write_text(json.dumps(packet))
otel = run_path(str(Path(sys.argv[1]).parent / 'examples/integrations/otel.py'))
from test_otel import sample
app, row, payload, mapping, spans = sample()
project = otel['project'](payload, mapping)
Path('summary').write_text(json.dumps(otel['snapshot'](project, source='trace', revision='r1',
                                                      as_of=app.s['as_of'])))
"""
CONSUME = """
import json
from pathlib import Path
from routing_decider import assess_plan
from routing_decider._contract import validate
from routing_decider.studio import Workspace, report
from routing_decider.investment import needed
w = Workspace('check')
summary = w.action(dict(op='preview', text=Path('summary').read_text()))
assert 'token' not in summary
out = []
for style in ('direct', 'metered'):
    for rename in (False, True):
        p = validate(json.loads(Path(style + str(rename)).read_text()))
        x = dict.fromkeys(needed(p), 0)
        x.update(source='test',as_of='2026-12-27',hours=80,rate=60,volume=100000,months=24,
                 start=1,support=800,current=True,confirmed=True)
        result = assess_plan(p, x)
        doc = json.dumps(report(p,x))
        assert 'attempts": [' not in doc and 'selection0' not in doc and 'private' not in doc
        r = p['result']
        assert r['status'] == 'qualified' and result['comparisons']
        grades = sorted((a['case'],a['plan'],a['score'],a['accepted']) for a in p['evidence']['holdout'])
        out.append([r['ordered'],r['fixed'],r['candidate'],grades,round(r['experiment']['total_usd'],8),
                    result['status'],result['comparisons']['current']['net']])
assert all(row == out[0] for row in out)
print('Independent application matrix passed')
"""

if __name__ == "__main__":
    opt, dec = [str(Path(x).absolute()) for x in sys.argv[1:]]
    with tempfile.TemporaryDirectory() as root:
        def run(py, program, *args):
            subprocess.run([py, "-I", "-c", "import importlib.util\n" + program, *args],
                           cwd=root, check=True)
        run(opt, CHECK, "routing_optimizer", "routing_decider")
        run(dec, CHECK, "routing_decider", "routing_optimizer")
        run(opt, PRODUCE, str(Path(__file__).resolve().parents[1] / "tests"))
        run(dec, CONSUME)
