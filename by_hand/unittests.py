"""Tests a unit. This is `by-hand test`.

Checks fail on the starting files, pass on our solution, pass on the answers the page shows (applied one at a
time), pass on solutions written another way, and give a useful message for likely mistakes.
Every test_*.py and *_test.go that comes with a unit is also run directly, and the Go solutions go through gofmt and go vet.
"""
import ast, contextlib, os, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from by_hand import cli as byhand

TMP = Path(tempfile.mkdtemp(prefix='by-hand-test-'))
os.environ.update(PYTHONDONTWRITEBYTECODE='1', GIT_AUTHOR_NAME='t', GIT_AUTHOR_EMAIL='t@t', GIT_COMMITTER_NAME='t', GIT_COMMITTER_EMAIL='t@t')
bad, count, files = [], 0, 0


def expect(ok, what, more=''):
    global count
    count += 1
    if not ok:
        bad.append(what)
        print('FAIL', what, '\n     ' + str(more).replace('\n', '\n     ') if more else '')


def lay(name, *sources):
    """A fresh folder in its own repository, with sources copied over each other."""
    d = TMP / name / 'unit'
    d.mkdir(parents=True)
    subprocess.run(['git', 'init', '-q', TMP / name], check=True)
    for s in sources:
        shutil.copytree(s, d, dirs_exist_ok=True, ignore=shutil.ignore_patterns('__pycache__'))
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
        if target == 'sketch' or lang in ('', 'text', 'bash', 'sh') and not (target or default).endswith(('.sh', '.bash')):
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
            # to the end of the line, or if that opens a block, to the line at the left edge that closes it
            end = r'(?!\w)(?:[^\n]*[^{(\n]|.*?^[})](?:[^\n]*[^{(\n])?)\n'
            for m in re.finditer(r'^(func(?: \([^)]*\))? \w+|(?:type|var|const) (?:\w+|\())' + end, code, re.S | re.M):
                pat = re.compile('^' + re.escape(m[1]) + end, re.S | re.M)
                old = pat.sub(lambda _: m[0], old) if pat.search(old) else old + '\n' + m[0]
            # the import list: whatever the code uses, of the usual packages and those that the file or the answer imports
            top = old[:old.find('\nfunc ')] + '\n' + code
            std = sorted({*'bufio bytes cmp errors fmt maps math os regexp slices sort strconv strings testing time unicode'.split(),
                          *re.findall(r'^(?:import )?\t?"([\w./-]+)"$', top, re.M)})
            used = [p for p in std if re.search(rf'(?<![\w."]){p.split("/")[-1]}\.[A-Z]', re.sub(r'"[^"\n]*"', '', old))]
            block = 'import (\n' + ''.join(f'\t"{p}"\n' for p in used) + ')\n'
            old, there = re.subn(r'^import (\([^)]*\)|"[\w./-]+")\n', block, old, count=1, flags=re.M)
            if used and not there:
                old = re.sub(r'^package \w+\n', lambda m: m[0] + '\n' + block, old, count=1, flags=re.M)
            path.write_text(old)
            continue
        if path.name.startswith('test_') and 'print(' in old and 'def ' not in code:
            path.write_text(old.replace('print(', code + '\nprint(', 1))
            continue
        for node in ast.parse(code).body:
            text = '\n'.join(code.split('\n')[(node.decorator_list[0].lineno if getattr(node, 'decorator_list', 0) else node.lineno) - 1:node.end_lineno])
            tree, lines = ast.parse(old).body, old.split('\n')
            ifs = [n for n in tree if isinstance(n, ast.If)]
            main = next((n for n in ifs if '__name__' in ast.unparse(n.test)), ifs[0] if ifs else None)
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
        need = {'code': {'file'}, 'compare': {'lang', 'mine', 'theirs'}}.get(meta['kind'], set()) - meta.keys()
        expect(not need, f'{name}: has the lines its kind needs', f'missing: {", ".join(sorted(need))}')
        if meta['kind'] == 'compare' and not need:
            theirs, taken = (unit / 'original' / meta['theirs']).read_text().split('\n'), [None]
            for k in re.findall(r'^=== note (.+?) *$', p.read_text(), re.M):  # not parts: that has the same words only once
                at = next((i for i, l in enumerate(theirs) if k in l), None)
                expect(at not in taken, f'{name}: note points at a real line that has no other note', k)
                taken.append(at)
        for text in parts.values():
            words = len(re.sub(r'```[\s\S]*?```', '', text).split())
            expect(words <= 280, f'{name}: short enough to read', f'{words} words')
            expect('\u2014' not in text, f'{name}: no em dashes')
    about = unit / 'unit.txt'
    if about.exists():  # one bad line here would stop the learner's whole page
        lines = [l for l in about.read_text().splitlines() if l]
        expect(all(': ' in l for l in lines) and {'title', 'tool', 'lang', 'time', 'about'} <= {l.split(': ')[0] for l in lines},
               f'{unit.name}: unit.txt has only "key: value" lines, with title, tool, lang, time and about', about.read_text())
    for f in (unit / 'original').glob('*'):
        if f.is_file():
            expect(re.search(r'commit [0-9a-f]{7}|copied \d{4}-\d\d-\d\d|by-hand example', f.read_text()[:400]), f'{unit.name}: {f.name} says where it came from')
    return [(p.stem, byhand.read_parts(p)) for p in steps]


def test_unit(unit):
    steps = shape(unit)
    test, n = unit / 'course-test', unit.name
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
        for before, _, _ in code[:[c[0] for c in code].index(s) + 1]:
            with contextlib.suppress(subprocess.CalledProcessError):  # the mistake may stop the script, and then the check has to say so
                do(unit, before, d)
        jobs.append((f'{unit.name}/{s}: mistake "{new.strip()[:50]}" says "{words}"', unit, s, d, False, words))
    with ThreadPoolExecutor(6) as pool:
        for (what, _, _, _, want, words), r in zip(jobs, pool.map(lambda j: byhand.run_checks(j[1], j[2], j[3]), jobs)):
            expect(r['ok'] is want and 'broke' not in r, what, byhand.plain(r))
            if words:
                first = next((i for i in r['items'] if not i['ok']), {'ok': False, 'label': ''})  # the only one shown in full
                expect(words in byhand.plain({'items': [first]}), what + ' (message)', byhand.plain(r))


def report():
    shutil.rmtree(TMP, ignore_errors=True)
    print(f'{files} Python and Go test files run on their own')
    print(f'{count - len(bad)} of {count} passed')
    return int(bool(bad))


def main(numbers):
    own = byhand.built(byhand.UNITS)
    if numbers:  # a unit named by its number may still be without a unit.txt
        own = sorted((p for p in byhand.UNITS.glob('[0-9]*-*') if p.is_dir() and p.name.split('-')[0] in numbers), key=lambda p: int(p.name.split('-')[0]))
    missing = set(numbers) - {u.name.split('-')[0] for u in own}
    if missing or not own:
        shutil.rmtree(TMP, ignore_errors=True)
        print(f"No unit {' or '.join(sorted(missing))} in {byhand.UNITS}." if missing else
              f'No finished unit in {byhand.UNITS}. A unit counts once it has a unit.txt. To test one without it, give its number.', file=sys.stderr)
        return 1
    for u in own:
        expect(not (byhand.EXAMPLE / u.name).exists(), f'{u.name}: has another name than the example, which has work of its own')
        test_unit(u)
        print(u.name, 'done', flush=True)
        if not (u / 'unit.txt').exists():
            print(f'{u.name} has no unit.txt yet, so the learner does not see it')
    return report()
