#!/usr/bin/env python3
"""Tests the units and the program.

./test_course.py       the example, all of your own units, and the program
./test_course.py 3     only your own unit 3

For every unit: checks fail on the starting files, pass on our solution, pass on the answers the page shows
(applied one at a time), pass on solutions written another way, and give a useful message for likely mistakes.
Every test_*.py and *_test.go that comes with a unit is also run directly, and the Go solutions go through gofmt and go vet.
Then the program itself: the page's requests, saving, restarting, progress.
"""
import ast, json, os, re, shutil, subprocess, sys, tempfile, threading, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path

HOME = Path(__file__).resolve().parent
TMP = Path(tempfile.mkdtemp(prefix='by-hand-test-'))
os.environ['BY_HAND_WORK'] = str(TMP / 'work')
os.environ.update(GIT_AUTHOR_NAME='t', GIT_AUTHOR_EMAIL='t@t', GIT_COMMITTER_NAME='t', GIT_COMMITTER_EMAIL='t@t')
sys.dont_write_bytecode = True
loader = SourceFileLoader('byhand', str(HOME / 'by-hand'))
byhand = module_from_spec(spec_from_loader('byhand', loader))
loader.exec_module(byhand)
bad, count, files = [], 0, 0


def expect(ok, what, more=''):
    global count
    count += 1
    if not ok:
        bad.append(what)
        print('FAIL', what, '\n     ' + str(more).replace('\n', '\n     ') if more else '')


def run(unit, step, folder):
    p = subprocess.run([sys.executable, HOME / 'checklib.py', unit, step, folder], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    try:
        return json.loads(p.stdout.splitlines()[-1])
    except (ValueError, IndexError):
        return {'ok': None, 'items': [{'ok': False, 'label': 'CHECKER CRASHED', 'error': p.stdout + p.stderr}]}


def lay(name, *sources):
    """A fresh folder in its own repository, with sources copied over each other."""
    d = TMP / name / 'unit'
    d.mkdir(parents=True)
    subprocess.run(['git', 'init', '-q', '-b', 'main', TMP / name], check=True)
    for s in sources:
        shutil.copytree(s, d, dirs_exist_ok=True)
    return d


def own_tests(unit, name, folder, passes):
    """Run the test files that lie in folder directly, the way a learner would in a terminal."""
    global files
    env = {**os.environ, 'GOTOOLCHAIN': 'local', 'GOFLAGS': '-mod=mod', 'GOPROXY': 'off', 'GOWORK': 'off'}
    ran = lambda *cmd: subprocess.run(cmd, cwd=folder, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    for f in sorted(folder.glob('test_*.py')):
        p, files = ran(sys.executable, f.name), files + 1
        expect((p.returncode == 0) is passes, f'{unit.name}: {name}/{f.name} {"passes" if passes else "fails"} by itself', p.stdout + p.stderr)
    for f in sorted(folder.glob('*_test.go')):
        p, files = ran('go', 'test', '-count=1', '.'), files + 1
        expect((p.returncode == 0) is passes, f'{unit.name}: {name}/{f.name} {"passes" if passes else "fails"} by itself', p.stdout + p.stderr)
        p = ran('go', 'vet', '.')
        expect(p.returncode == 0, f'{unit.name}: {name}: go vet', p.stderr)
        p = ran('gofmt', '-l', '.')
        expect(p.returncode == 0 and not p.stdout, f'{unit.name}: {name}: gofmt', p.stdout + p.stderr)


def do(unit, step, folder):
    script = unit / f"course-test/do-{step.split('-')[0]}.sh"
    if script.exists():
        subprocess.run(['sh', '-e', script], cwd=folder, check=True, capture_output=True)


def apply(answer, folder, default):
    """Put an answer from the page into the learner's files the way they would."""
    for info, code in re.findall(r'^```(.*)\n([\s\S]*?)^```', answer, re.M):
        lang, _, target = info.partition(' ')
        if lang in ('', 'text', 'bash', 'sh') or target == 'sketch':
            continue
        path = folder / (target or default)
        if lang not in ('python', 'go'):  # other languages show the whole file
            path.write_text(code)
            continue
        if lang == 'go' and code.startswith('package') or not path.exists():
            path.write_text(code)
            continue
        old = path.read_text()
        if lang == 'go':
            for m in re.finditer(r'^(func(?: \([^)]*\))? (\w+)|type (\w+)).*?^}\n', code, re.S | re.M):
                pat = re.compile(rf'^{re.escape(m[1])}\b.*?^}}\n', re.S | re.M)
                old = pat.sub(lambda _: m[0], old) if pat.search(old) else old + '\n' + m[0]
            # the import list: whatever the code uses
            top = old[:old.find('\nfunc ')]
            std = sorted({'errors', 'fmt', 'os', 'strings', 'strconv', 'time', 'sort', 'testing', *re.findall(r'^(?:import )?\t?"([\w./-]+)"$', top, re.M)})
            used = [p for p in std if re.search(rf'(?<![\w."]){p.split("/")[-1]}\.[A-Z]', re.sub(r'"[^"\n]*"', '', old))]
            old = re.sub(r'^import (\([^)]*\)|"[\w./-]+")\n', 'import (\n' + ''.join(f'\t"{p}"\n' for p in used) + ')\n', old, count=1, flags=re.M)
            path.write_text(old)
            continue
        if path.name.startswith('test_') and 'print(' in old and 'def ' not in code:
            path.write_text(old.replace('print(', code + '\nprint(', 1))
            continue
        for node in ast.parse(code).body:
            text = '\n'.join(code.split('\n')[(node.decorator_list[0].lineno if getattr(node, 'decorator_list', 0) else node.lineno) - 1:node.end_lineno])
            tree, lines = ast.parse(old).body, old.split('\n')
            main = next((n for n in tree if isinstance(n, ast.If)), None)
            twin = main if isinstance(node, ast.If) else next(
                (n for n in tree if type(n) is type(node) and getattr(n, 'name', 0) == getattr(node, 'name', 1)), None)
            if twin:
                lines[twin.lineno - 1:twin.end_lineno] = text.split('\n')
            elif isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                at = main.lineno - 1 if main else len(lines)
                lines[at:at] = text.split('\n') + ['', '']
            elif isinstance(node, ast.If):
                lines += ['', ''] + text.split('\n')
            else:  # imports under the docstring, constants under those
                at = tree[0].end_lineno if tree and isinstance(tree[0], ast.Expr) else 0
                if isinstance(node, ast.Assign):
                    at = max([at] + [n.end_lineno for n in tree if isinstance(n, (ast.Assign, ast.Import, ast.ImportFrom))])
                lines[at:at] = text.split('\n')
            old = '\n'.join(lines) + '\n'
        path.write_text(old)


def shape(unit):
    """The lesson text holds together."""
    steps = sorted(unit.glob('[0-9]*.md'), key=lambda p: int(p.name.split('-')[0]))
    expect([int(p.name.split('-')[0]) for p in steps] == list(range(1, len(steps) + 1)), f'{unit.name}: steps are numbered 1 to n')
    checks = (unit / 'checks.py').read_text()
    for p in steps:
        meta, parts = byhand.read_parts(p)
        name, n = f'{unit.name}/{p.stem}', p.stem.split('-')[0]
        expect({'title', 'kind', 'time'} <= meta.keys(), f'{name}: has a title, kind and time')
        if meta['kind'] == 'code':
            expect(list(parts) == ['body', *byhand.HELP], f'{name}: has all four kinds of help, in order', list(parts))
            expect(f'def step_{n}(' in checks, f'{name}: has checks')
        if meta['kind'] == 'write':
            expect('good' in parts and 'ask' in parts, f'{name}: has a good version and a question')
        if meta['kind'] == 'compare':
            theirs = (unit / 'original' / meta['theirs']).read_text()
            for k in parts:
                if k.startswith('note '):
                    expect(k[5:] in theirs, f'{name}: note points at a real line', k)
        for text in parts.values():
            words = len(re.sub(r'```[\s\S]*?```', '', text).split())
            expect(words <= 280, f'{name}: short enough to read', f'{words} words')
            expect('\u2014' not in text, f'{name}: no em dashes')
    for f in (unit / 'original').glob('*'):
        if f.is_file():
            expect(re.search(r'commit [0-9a-f]{7}|copied \d{4}-\d\d-\d\d|by-hand example', f.read_text()[:400]), f'{unit.name}: {f.name} says where it came from')
    return [(p.stem, byhand.read_parts(p)) for p in steps]


def test_unit(unit):
    steps = shape(unit)
    test, n = unit / 'course-test', unit.name.split('-')[0]
    code = [(s, m, p) for s, (m, p) in steps if m['kind'] == 'code']
    jobs = []
    # 1. the starting files fail every step, and say something
    start = lay(f'{n}-start', unit / 'start')
    own_tests(unit, 'start', start, False)
    for s, m, _ in code:
        jobs.append((f'{unit.name}/{s}: starting files fail', unit, s, start, False, None))
    # 2. solutions, ours and others
    for name, src in [('solution', test / 'solution')] + [(p.name, p) for p in sorted((test / 'other').glob('*'))]:
        d = lay(f'{n}-{name}', unit / 'start', src)
        own_tests(unit, name, d, True)
        for s, m, _ in code:
            do(unit, s, d)
            snap = TMP / f'{n}-{name}-{s}'
            shutil.copytree(d.parent, snap)
            jobs.append((f'{unit.name}/{s}: {name} passes', unit, s, snap / 'unit', True, None))
    # 3. the answers on the page, one step after another
    d = lay(f'{n}-answers', unit / 'start')
    for s, m, p in code:
        try:
            apply(p['answer'], d, m.get('file', ''))
            do(unit, s, d)
        except (SyntaxError, subprocess.CalledProcessError) as e:
            expect(False, f'{unit.name}/{s}: answer can be applied', e)
        snap = TMP / f'{n}-answers-{s}'
        shutil.copytree(d.parent, snap)
        jobs.append((f'{unit.name}/{s}: the answer on the page passes', unit, s, snap / 'unit', True, None))
    # 4. likely mistakes are caught, with words that help
    space = {}
    exec((test / 'mistakes.py').read_text(), space)
    for i, (step, words, file, old, new, *every) in enumerate(space['MISTAKES']):
        s = next(s for s, _, _ in code if s.startswith(f'{step}-'))
        d = lay(f'{n}-mistake-{i}', unit / 'start', test / 'solution')
        text = (d / file).read_text()
        expect(old in text, f'{unit.name} mistake {i}: the text to replace exists', old)
        (d / file).write_text(text.replace(old, new, -1 if every else 1))
        jobs.append((f'{unit.name}/{s}: mistake "{new.strip()[:50]}" says "{words}"', unit, s, d, False, words))
    with ThreadPoolExecutor(6) as pool:
        for (what, _, _, _, want, words), r in zip(jobs, pool.map(lambda j: run(j[1], j[2], j[3]), jobs)):
            said = json.dumps(r['items'], ensure_ascii=False, indent=1)
            expect(r['ok'] is want and 'CHECKER CRASHED' not in said, what, byhand.plain(r))
            if words:
                expect(words in byhand.plain(r), what + ' (message)', byhand.plain(r))


def test_program():
    server = byhand.ThreadingHTTPServer(('127.0.0.1', 0), byhand.Page)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f'http://127.0.0.1:{server.server_port}'

    def ask(path, body=None, headers={'X-By-Hand': '1'}):
        r = urllib.request.Request(url + path, None if body is None else json.dumps(body).encode(), headers)
        try:
            with urllib.request.urlopen(r) as f:
                return json.load(f)
        except urllib.error.HTTPError as e:
            return e.code
    work, us = byhand.WORK, None
    byhand.lessons = lambda: HOME / 'example'
    us = byhand.units()
    unit, steps = us[0]['id'], us[0]['steps']
    at = lambda i: {'unit': unit, 'step': steps[i]}
    expect(ask('/api/all')['here'] == f'{unit}/{steps[0]}', 'program: starts at the first step')
    expect('good' not in ask(f'/api/step?unit={unit}&step={steps[0]}'), 'program: the good list is hidden until one is written')
    expect(ask('/api/write', {**at(0), 'text': 'read it\n[not a heading]\nprint it'}).get('good') is None, 'program: a draft does not show the good list')
    got = ask('/api/write', {**at(0), 'text': 'read it\n[1-plan]\nprint it', 'final': True})
    expect(got.get('good') and 'print it' in got['text'], 'program: a finished list shows the good one', got)
    ask('/api/write', {**at(0), 'text': 'the clock', 'after': True})
    got = ask(f'/api/step?unit={unit}&step={steps[0]}')
    expect(got['answer'] == 'the clock' and 'print it' in got['text'], 'program: both boxes come back', got)
    ask(f'/api/step?unit={unit}&step={steps[1]}')
    expect(ask('/api/all')['here'] == f'{unit}/{steps[1]}', 'program: opens where the learner left off')
    for i, name in enumerate(byhand.HELP):
        got = ask('/api/help', at(1))
        expect([h for h, _ in got['help']] == byhand.HELP[:i + 1], f'program: help shows {name} at press {i + 1}')
    code = work / unit / 'slug.py'
    expect(ask('/api/check', at(1))['ok'] is False, 'program: starting file fails')
    shutil.copy(HOME / 'example' / unit / 'course-test/solution/slug.py', code)
    expect(ask('/api/check', at(1))['ok'], 'program: solution passes')
    ask('/api/check', at(2))
    s = {x['id']: x for x in ask('/api/all')['units'][0]['steps']}
    expect(s[steps[1]]['how'] == 'with the answer' and s[steps[2]]['how'] == 'alone', 'program: records who did it', s)
    ask('/api/skip', at(3))
    expect(ask('/api/all')['units'][0]['steps'][3]['skipped'], 'program: skip is remembered')
    before = code.read_text()
    kept = Path(ask('/api/restart', at(0))['kept'].replace('~', str(Path.home())))
    expect((kept / 'slug.py').read_text() == before and 'pass' in code.read_text(), 'program: restart keeps what was written')
    s = ask('/api/all')['units'][0]['steps']
    expect(not s[1]['done'] and s[1]['how'] == 'with the answer', 'program: restart clears the ticks and keeps the record')
    byhand.folder(unit)
    expect('pass' in code.read_text(), 'program: opening a unit again never overwrites')
    ask('/api/reveal', {'unit': unit, 'step': next(x for x in steps if 'compare' in x)})
    shutil.copy(HOME / 'example' / unit / 'course-test/solution/slug.py', code)
    ask('/api/check', at(3))
    expect(ask('/api/all')['units'][0]['steps'][3]['how'] == 'with the answer', "program: seeing the agents' code first is recorded")
    expect(ask('/api/skip', at(1), {}) == 403, 'program: refuses requests from other pages')
    expect(ask('/api/all', None, {'Host': 'evil.example'}) == 403, 'program: refuses other host names')
    expect(ask('/api/step?unit=../x&step=y') == 404, 'program: refuses unknown units')
    for u in us:
        for st in u['steps']:
            got = ask(f"/api/step?unit={u['id']}&step={st}")
            expect(isinstance(got, dict) and got.get('body'), f"program: {u['id']}/{st} opens", got)
    server.shutdown()


if __name__ == '__main__':
    want = sys.argv[1:]
    own = [u for u in byhand.built(byhand.UNITS) if not want or u.name.split('-')[0] in want]
    if want and not own:
        sys.exit(f"No finished unit {' or '.join(want)} in {byhand.UNITS}. A unit counts once it has a unit.txt.")
    for u in ([] if want else byhand.built(HOME / 'example')) + own:
        test_unit(u)
        print(u.name, 'done', flush=True)
    if not want:
        test_program()
    shutil.rmtree(TMP, ignore_errors=True)
    print(f'{files} test files run directly')
    print(f'{count - len(bad)} of {count} passed')
    sys.exit(bool(bad))
