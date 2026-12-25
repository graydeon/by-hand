#!/usr/bin/env python3
"""Tests by-hand itself: the example units, the page's requests, and the commands. Needs Go."""
import contextlib, io, json, os, shutil, subprocess, sys, tempfile, threading, time, urllib.error, urllib.request
from pathlib import Path

DATA = Path(tempfile.mkdtemp(prefix='by-hand-data-'))
os.environ['BY_HAND_HOME'] = str(DATA)
sys.dont_write_bytecode = True
from by_hand import checklib, cli as byhand, unittests as t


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
    byhand.lessons = lambda: byhand.EXAMPLE
    us = byhand.units()
    unit, steps = us[0]['id'], us[0]['steps']
    at = lambda i: {'unit': unit, 'step': steps[i]}
    t.expect(ask('/api/all')['here'] == f'{unit}/{steps[0]}', 'program: starts at the first step')
    t.expect('good' not in ask(f'/api/step?unit={unit}&step={steps[0]}'), 'program: the good list is hidden until one is written')
    t.expect(ask('/api/write', {**at(0), 'text': 'read it\n[not a heading]\nprint it'}).get('good') is None, 'program: a draft does not show the good list')
    got = ask('/api/write', {**at(0), 'text': 'read it\n[1-plan]\nprint it', 'final': True})
    t.expect(got.get('good') and 'print it' in got['text'], 'program: a finished list shows the good one', got)
    ask('/api/write', {**at(0), 'text': 'the clock', 'after': True})
    got = ask(f'/api/step?unit={unit}&step={steps[0]}')
    t.expect(got['answer'] == 'the clock' and 'print it' in got['text'], 'program: both boxes come back', got)
    ask(f'/api/step?unit={unit}&step={steps[1]}')
    t.expect(ask('/api/all')['here'] == f'{unit}/{steps[1]}', 'program: opens where the learner left off')
    for i, name in enumerate(byhand.HELP):
        got = ask('/api/help', at(1))
        t.expect([h for h, _ in got['help']] == byhand.HELP[:i + 1], f'program: help shows {name} at press {i + 1}')
    code = work / unit / 'slug.py'
    t.expect(ask('/api/check', at(1))['ok'] is False, 'program: starting file fails')
    shutil.copy(byhand.EXAMPLE / unit / 'course-test/solution/slug.py', code)
    t.expect(ask('/api/check', at(1))['ok'], 'program: solution passes')
    ask('/api/check', at(2))
    s = {x['id']: x for x in ask('/api/all')['units'][0]['steps']}
    t.expect(s[steps[1]]['how'] == 'with the answer' and s[steps[2]]['how'] == 'alone', 'program: records who did it', s)
    ask('/api/skip', at(3))
    t.expect(ask('/api/all')['units'][0]['steps'][3]['skipped'], 'program: skip is remembered')
    before = code.read_text()
    kept = Path(ask('/api/restart', at(0))['kept'].replace('~', str(Path.home())))
    t.expect((kept / 'slug.py').read_text() == before and 'pass' in code.read_text(), 'program: restart keeps what was written')
    s = ask('/api/all')['units'][0]['steps']
    t.expect(not s[1]['done'] and s[1]['how'] == 'with the answer', 'program: restart clears the ticks and keeps the record')
    byhand.folder(unit)
    t.expect('pass' in code.read_text(), 'program: opening a unit again never overwrites')
    ask('/api/reveal', {'unit': unit, 'step': next(x for x in steps if 'compare' in x)})
    shutil.copy(byhand.EXAMPLE / unit / 'course-test/solution/slug.py', code)
    ask('/api/check', at(3))
    t.expect(ask('/api/all')['units'][0]['steps'][3]['how'] == 'with the answer', "program: seeing the agents' code first is recorded")
    t.expect(ask('/api/skip', at(1), {}) == 403, 'program: refuses requests from other pages')
    t.expect(ask('/api/all', None, {'Host': 'evil.example'}) == 403, 'program: refuses other host names')
    t.expect(ask('/api/step?unit=../x&step=y') == 404, 'program: refuses unknown units')
    byhand.open_editor, read, editor = lambda path: None, byhand.read_parts, byhand.open_editor
    byhand.read_parts = lambda path: (lambda meta, parts: ({**meta, 'file': 'src/new.py'}, parts))(*read(path))
    t.expect(isinstance(ask('/api/open', at(1)), dict) and (work / unit / 'src/new.py').exists(), 'program: opens a file in a folder that is not there yet')
    byhand.open_editor, byhand.read_parts = editor, read
    byhand.write_note(unit, 'kept', 'an hour ago')
    lost = 0
    for n in range(60):
        texts = {0: f'plan {n} ' + 'x' * 2000, 5: f'compare {n} ' + 'y' * 2000}
        both = [threading.Thread(target=ask, args=('/api/write', {**at(i), 'text': text})) for i, text in texts.items()]
        [x.start() for x in both]
        [x.join() for x in both]
        lost += any(byhand.notes(unit).get(steps[i]) != text for i, text in texts.items())
    t.expect(not lost and byhand.notes(unit).get('kept') == 'an hour ago', 'program: two boxes saved at once are both kept', lost)
    old, write = byhand.notes(unit), Path.write_text

    def full(path, text, *more, **kw):
        write(path, text[:100])
        raise OSError(28, 'No space left on device')
    Path.write_text = full
    try:
        byhand.write_note(unit, steps[0], 'one more line')
    except OSError:
        pass
    finally:
        Path.write_text = write
    t.expect(byhand.notes(unit) == old, 'program: a full disk does not take the notes that were there')
    twice = [ask('/api/restart', at(0)) for _ in range(3)]
    t.expect(all(isinstance(r, dict) for r in twice), 'program: Start over twice in a second', twice)
    for u in us:
        for st in u['steps']:
            got = ask(f"/api/step?unit={u['id']}&step={st}")
            t.expect(isinstance(got, dict) and got.get('body'), f"program: {u['id']}/{st} opens", got)
    t.expect('<i class=k>const</i>' in byhand.color('const a = 1', 'javascript'), 'program: JavaScript has colours')
    server.shutdown()


def test_checklib():
    """The parts of checklib.py that the example units do not reach."""
    for a, b, want in ((1572863, 1572864, False), (1767225601.0, 1767225600, False), (4e-7, 0, False), (3, 3.0, True), (0.1 + 0.2, 0.3, True),
                       (0.1 + 0.2 - 0.3, 0, True), (float('inf'), float('inf'), True), (float('nan'), float('nan'), True), ([1, (2,)], (1, [2]), True)):
        t.expect(checklib.same(a, b) is want, f'checklib: same({a}, {b}) is {want}')


def checked(code, step, file='slug.py', unit=byhand.EXAMPLE / '1-slug'):
    """The result of one step's checks for this text in the learner's file."""
    mine = Path(tempfile.mkdtemp(dir=DATA)) / 'mine'
    shutil.copytree(byhand.EXAMPLE / '1-slug/course-test/solution', mine)
    (mine / file).write_text(code)
    began = time.monotonic()
    r = byhand.run_checks(unit, step, mine)
    return r, r['items'][-1], time.monotonic() - began


def test_odd_code():
    """Learner's code that used to be reported as a broken checker."""
    right = (byhand.EXAMPLE / '1-slug/course-test/solution/slug.py').read_text()
    r = checked(right + 'import atexit\natexit.register(print, "bye")\n', '2-words')[0]
    t.expect(r['ok'], 'odd code: something printed at the very end', r)
    mine = Path(tempfile.mkdtemp(dir=DATA)) / 'mine'
    shutil.copytree(byhand.EXAMPLE / '1-slug/course-test/solution', mine)
    (mine / '.#slug.py').symlink_to('me@here.1234')  # Emacs makes these
    r = byhand.run_checks(byhand.EXAMPLE / '1-slug', '2-words', mine)
    t.expect(r['ok'], "odd code: an editor's lock file", r)
    unit = small_unit('changes', 'ROWS = [3, 1, 2]\ndef step_1(t):\n    t.load("slug.py")\n    t.call("same", ROWS, want=ROWS)\n    t.call("first", ROWS, want=3)\n')
    r = checked('def same(rows):\n    rows.insert(0, 9)\n    return rows\ndef first(rows): return rows[0]\n', '1-x', unit=unit)[0]
    t.expect([i['ok'] for i in r['items']] == [False, True], 'odd code: a function that changes its arguments', r)
    unit = small_unit('raises', 'def step_1(t):\n    t.run(["slug.py", "a"], lambda o: o.split("-")[3] == "x", "x", tips=[(lambda o: "a" in o, "THE TIP")])\n')
    r, last, _ = checked(right, '1-x', unit=unit)
    t.expect(last.get('tip') == 'THE TIP', 'odd code: output that the check cannot take apart', r)


def test_old_git():
    """Git 2.25 is what Ubuntu 20.04 has. It does not know git init -b."""
    old = DATA / 'old-git'
    old.mkdir()
    (old / 'git').write_text(f'#!/bin/sh\nfor a; do [ "$a" = -b ] && exit 129; done\nexec {shutil.which("git")} "$@"\n')
    (old / 'git').chmod(0o755)
    p = subprocess.run([sys.executable, '-c', 'from by_hand import cli, unittests; cli.folder("1-slug"); unittests.lay("x"); print((cli.WORK / ".git/HEAD").exists())'],
                       env={**os.environ, 'PATH': f'{old}:{os.environ["PATH"]}', 'BY_HAND_HOME': str(DATA / 'old'), 'PYTHONPATH': str(byhand.HERE.parent)}, capture_output=True, text=True)
    t.expect(p.stdout == 'True\n', 'old git: a unit opens', p.stdout + p.stderr)


def test_text():
    """Lessons on the page say what the file says."""
    for text, want in (('`a ** 2` and `b ** 2`', '<p><code>a ** 2</code> and <code>b ** 2</code></p>'),
                       ('**Bold with `code`** and [`x`](https://x.y)', '<p><b>Bold with <code>code</code></b> and <a href="https://x.y" target=_blank rel=noreferrer><code>x</code></a></p>'),
                       ('1. One\n\n2. Two\n3. Three', '<ol start=1><li>One</li></ol>\n<ol start=2><li>Two</li><li>Three</li></ol>')):
        t.expect(byhand.markup(text) == want, f'text: {text!r}', byhand.markup(text))
    text = 'return f"{folder}/{name}"'
    byhand.read_parts, real = lambda path: ({'kind': 'code'}, {'body': f'`{text}`'}), byhand.read_parts
    t.expect(f'<code>{text}</code>' in byhand.step_data('1-slug', '2-words')['body'], 'text: braces in code')
    byhand.read_parts = real


def test_record():
    byhand.note('1-two words/2-words', 'passed')
    t.expect(byhand.progress().get('1-two words/2-words', {}).get('done'), 'record: a unit with a space in its name', byhand.events())


def test_author():
    """by-hand test finds what is wrong with a unit, and only that."""
    def tested(name, *changes, more=()):
        """What fails in a copy of 1-slug with these changes: (file, old, new)."""
        unit = DATA / 'author' / name
        shutil.copytree(byhand.EXAMPLE / '1-slug', unit)
        for file, text in more:
            (unit / file).parent.mkdir(exist_ok=True)
            (unit / file).write_text(text)
        for file, old, new in changes:
            text = (unit / file).read_text()
            assert old in text, old
            (unit / file).write_text(text.replace(old, new, 1))
        bad, count, t.bad = t.bad, t.count, []
        with contextlib.redirect_stdout(io.StringIO()):
            t.test_unit(unit)
        t.bad, t.count, found = bad, count, t.bad
        return found
    def applied(answer, file, start):
        (DATA / file).write_text(start)
        t.apply(answer, DATA, file)
        return (DATA / file).read_text()
    for lang in ('sh', 'bash', 'shell'):
        t.expect(applied(f'```{lang}\necho hi\n```\n', 'a.sh', 'true\n') == 'echo hi\n', f'author: an answer in {lang}')
    go = 'package main\n\nimport "fmt"\n\nfunc double(n int) int { return 0 }\n\nfunc main() {\n\tfmt.Println(double(2))\n}\n'
    got = applied('```go\nvar two = 2\n\nconst (\n\tthree = 3\n)\n\ntype pair struct {\n\ta, b int\n}\n\nfunc double(n int) int { return two * n }\n\nfunc long(\n\tn int,\n) int {\n\treturn n\n}\n```\n', 'a.go', go)
    want = go.replace('return 0', 'return two * n').replace('import "fmt"', 'import (\n\t"fmt"\n)') + '\nvar two = 2\n\nconst (\n\tthree = 3\n)\n\ntype pair struct {\n\ta, b int\n}\n\nfunc long(\n\tn int,\n) int {\n\treturn n\n}\n'
    t.expect(got == want, 'author: everything in a Go answer arrives', got)
    got = applied('```go\nimport "path/filepath"\n\nfunc last(p string) string { return slices.Max([]string{filepath.Base(p)}) }\n```\n', 'b.go', 'package main\n\nfunc main() {}\n')
    t.expect(got.startswith('package main\n\nimport (\n\t"path/filepath"\n\t"slices"\n)\n\nfunc main'), 'author: a Go answer that needs more packages', got)
    top = 'import sys\n\nif sys.version_info < (3, 8):\n    sys.exit("too old")\n'
    got = applied('```python\nif __name__ == "__main__":\n    print(1)\n```\n', 'a.py', top + '\nif __name__ == "__main__":\n    pass\n')
    t.expect(got.startswith(top) and 'print(1)' in got and 'pass' not in got, 'author: an if above the main one stays', got)
    found = tested('1-lang', ('6-compare.md', 'lang: python\n', ''))
    t.expect(len(found) == 1 and '6-compare' in found[0], 'author: a compare step without lang', found)
    for n, line in enumerate(('return text[:limit]', 'return text[:')):
        found = tested(f'1-notes{n}', ('6-compare.md', '=== note text = re.sub(', f'=== note {line}\nOne.\n\n=== note text = re.sub('))
        t.expect(len(found) == 1 and 'note' in found[0], 'author: two notes on one line', found)
    found = tested('1-data', ('start/test_slug.py', 'assert ', 'open("data/a.txt")\nassert '), ('course-test/solution/test_slug.py', 'assert ', 'open("data/a.txt")\nassert '),
                   more=[('start/data/a.txt', 'a')])
    t.expect(not found, 'author: tests that read sample data from a folder', found)
    found = tested('1-words', more=[('course-test/mistakes.py', 'MISTAKES = [(2, "week-end", "slug.py", "clean.split()", "clean")]')])
    t.expect(len(found) == 1 and '(message)' in found[0], 'author: words that are only in the name of a later item', found)
    found = tested('2-commit', ('checks.py', 'def step_4(t):\n', 'def step_4(t):\n    t.committed("slug.py")\n'),
                   more=[('course-test/do-4.sh', 'git add slug.py\ngit commit -qm x\n')])
    t.expect(not found, 'author: mistakes in a step that needs a commit', found)


def test_first_unit():
    """Somebody is in the example when the first unit of their own appears."""
    p = subprocess.run([sys.executable, '-c', """
import shutil
from by_hand import cli
at = {'unit': '1-slug', 'step': '6-compare'}
cli.write_note('1-slug', '1-plan', 'mine')
shutil.copytree(cli.EXAMPLE / '2-slug-go', cli.UNITS / '1-own')
print(cli.Page.where(None, at), [u['id'] for u in cli.units()], [u['id'] for u in cli.overview('1-slug')['units']], cli.step_data(**at)['early'], cli.units('../x') == cli.units())
"""], env={**os.environ, 'BY_HAND_HOME': str(DATA / 'first'), 'PYTHONPATH': str(byhand.HERE.parent)}, capture_output=True, text=True)
    t.expect(p.stdout == "('1-slug', '6-compare') ['1-own'] ['1-own', '1-slug'] True True\n", 'first unit: the example still answers', p.stdout + p.stderr)


BROWSER = next(filter(None, map(shutil.which, ('chromium', 'google-chrome', 'chromium-browser'))), None)


def in_browser(name, script, setup=lambda: None):
    """Run a script in the page in a real browser, with a store of its own. The script calls say(...) at the end."""
    said, came = [], threading.Event()

    class Page(byhand.Page):
        def do_GET(self):
            if self.path != '/':
                return super().do_GET()
            tools = '''<script>
const until = async f => { for (let i = 0; i < 200; i++) { const r = f(); if (r) return r; await new Promise(r => setTimeout(r, 50)) } throw Error('waited too long for ' + f) }
const say = x => fetch('/said', {method: 'POST', body: JSON.stringify(x)}), press = s => $(s).click(), title = s => until(() => $('h1')?.textContent == s)
const type = (s, text) => { $(s).value = text; $(s).dispatchEvent(new Event('input', {bubbles: true})) }
'''
            self.reply((byhand.HERE / 'page.html').read_bytes() + f'{tools};(async () => {{ {script} }})().catch(e => say(String(e)))</script>'.encode(), 'text/html')

        def do_POST(self):
            if self.path != '/said':
                return super().do_POST()
            said.append(json.loads(self.rfile.read(int(self.headers['Content-Length']))))
            self.reply({})
            came.set()
    names = 'UNITS', 'WORK', 'lessons'
    old, new = [getattr(byhand, n) for n in names], DATA / f'browser-{name}'
    byhand.UNITS, byhand.WORK, byhand.lessons = new / 'units', new / 'work', lambda: byhand.UNITS if byhand.built(byhand.UNITS) else byhand.EXAMPLE
    server = byhand.ThreadingHTTPServer(('127.0.0.1', 0), Page)
    server.handle_error = lambda *_: None  # the full disk below is on purpose
    threading.Thread(target=server.serve_forever, daemon=True).start()
    setup()
    p = subprocess.Popen([BROWSER, '--headless', '--no-sandbox', '--disable-gpu', f'--user-data-dir={new}/profile', f'http://127.0.0.1:{server.server_port}/'],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    came.wait(40)
    byhand.stop_checks([p.pid])
    p.wait()
    server.shutdown()
    for n, v in zip(names, old):
        setattr(byhand, n, v)
    return said[0] if said else 'nothing came back', new


def test_page():
    if not BROWSER:
        return print('no Chromium or Chrome here, so the page itself is not tested')
    Go = "press('[data-go=\"%d\"]'); await title('%s');"
    own = lambda: shutil.copytree(byhand.EXAMPLE / '2-slug-go', byhand.UNITS / '1-own')
    plan = byhand.read_parts(byhand.EXAMPLE / '1-slug/1-plan.md')[0]['title']
    # the first save makes the learner's own unit appear
    write = byhand.write_note

    def write_and_build(*a):
        write(*a)
        if not byhand.built(byhand.UNITS):
            own()
    byhand.write_note = write_and_build
    got, store = in_browser('example', f"""await title({plan!r}); type('#text', 'first'); await until(() => now.text == 'first')
        type('#text', 'first and more'); await until(() => now.text == 'first and more'); press('[data-go="1"]'); await until(() => now.step != '1-plan' && $('#check'))
        press('#home'); await title('Build it by hand'); say([$('#lost').hidden, all.units.map(u => u.id)])""")
    byhand.write_note = write
    t.expect(got == [True, ['1-own']] and 'first and more' in (store / 'work/1-slug/notes.txt').read_text(), 'page: the example goes on when an own unit appears', got)

    def refuse(*a):
        raise OSError(28, 'No space left on device')
    byhand.write_note = refuse
    got, _ = in_browser('full', f"await title({plan!r}); type('#text', 'x'); await until(() => !$('#lost').hidden); say([now.text, $('#text').value])")
    byhand.write_note = write
    t.expect(got == ['', 'x'], 'page: says so when nothing was saved', got)


    # a slow check, and somebody who goes on to the next step meanwhile
    run, titles = byhand.run_checks, [byhand.read_parts(byhand.EXAMPLE / f'1-slug/{s}.md')[0]['title'] for s in ('2-words', '3-slug')]

    def slow(*a):
        threading.Event().wait(1)
        return {'ok': True, 'items': [{'ok': True, 'label': 'fine'}]}
    byhand.run_checks = slow
    got, _ = in_browser('slow', f"""await title({plan!r}); press('[data-go="1"]'); await title({titles[0]!r}); press('#check'); press('[data-go="2"]'); await title({titles[1]!r})
        await until(() => $('[data-go="1"].done')); const there = [$('#result').textContent, $('#next').textContent]
        press('#check'); await until(() => $('#result').textContent); say([...there, $('#next').textContent])""")
    byhand.run_checks = run
    t.expect(got == ['', 'Skip', 'Next'], 'page: a result stays with its own step', got)


def small_unit(name, checks):
    """A unit that is only a checks.py."""
    unit = DATA / name
    unit.mkdir()
    (unit / 'checks.py').write_text(checks)
    return unit


def test_loops():
    """Code that never ends is stopped, says so, and leaves nothing running."""
    right = (byhand.EXAMPLE / '1-slug/course-test/solution/slug.py').read_text()
    loop = lambda body: right.replace('clean = ""\n', f'clean = ""\n    while True:\n        {body}\n', 1)
    r, last, took = checked(loop('print("here", clean)'), '2-words')
    t.expect(not r['ok'] and 'loop that never ends' in last.get('tip', '') and took < 20 and len(json.dumps(r)) < 9000, 'loops: a loop that prints', (took, str(r)[:500]))
    r, last, took = checked(loop('try: int(title)\n        except: pass'), '2-words')
    t.expect(not r['ok'] and 'loop that never ends' in last.get('tip', '') and took < 20, 'loops: a loop with a bare except', (took, r))
    unit = small_unit('loops', f'''import sys
def step_1(t):
    for c in "abcd":
        t.command([{shutil.which("sh")!r}, "-c", sys.executable + " slug.py {DATA.name}; true"], lambda o: o.strip() == c, c, label=c)
''')
    r, last, took = checked('while True: print("here" * 99)', '1-x', unit=unit)
    t.expect(not r['ok'] and 'loop that never ends' in last.get('tip', '') and took < 30 and len(r['items']) == 1, 'loops: a command that prints without end', (took, str(r)[:500]))
    r, last, took = checked('while True: pass  # quiet', '1-x', unit=unit)
    t.expect(not r['ok'] and 'loop that never ends' in last.get('tip', '') and took < 70, 'loops: a command that never ends', (took, r))
    left = subprocess.run(['ps', '-eo', 'pid,args'], capture_output=True, text=True).stdout
    t.expect(DATA.name not in left, 'loops: nothing is left running', left)


def test_commands():
    env = {**os.environ, 'HOME': str(DATA / 'home'), 'PYTHONPATH': str(byhand.HERE.parent)}
    skills = DATA / 'home/.claude/skills'

    def cli(*args):
        p = subprocess.run([sys.executable, '-m', 'by_hand', *args], env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL)
        return p.returncode, p.stdout + p.stderr
    skills.parent.mkdir(parents=True)
    t.expect(str(byhand.UNITS / '1-') in cli('path')[1], 'commands: path names the first unit')
    t.expect(cli('test')[0] == 1 and cli('test', '1')[0] == 1, 'commands: test fails when there is no unit')
    t.expect(cli('skill')[1].startswith('# How to build a unit'), 'commands: skill prints the instructions')
    t.expect(cli('skill', 'install')[0] == 0, 'commands: skill install')
    file = skills / 'by-hand/SKILL.md'
    text = file.read_text()
    t.expect(text.startswith('---\nname: by-hand\n') and text.endswith('Run `by-hand skill` and follow what it prints.\n'), 'commands: the installed skill', text)
    t.expect(not (DATA / 'home/.agents').exists(), 'commands: skill install leaves out agents that are not here')
    t.expect(cli('skill', 'install')[0] == 0, 'commands: skill install can run again')
    file.write_text('somebody else wrote this')
    (DATA / 'home/.agents').mkdir()
    t.expect(cli('skill', 'install')[0] == 1 and file.read_text() == 'somebody else wrote this', 'commands: skill install leaves other skills alone')
    t.expect((DATA / 'home/.agents/skills/by-hand/SKILL.md').exists(), 'commands: skill install goes on to the next agent')
    t.expect(cli('skill', 'install', '--help')[0] == 1 and not Path('--help').exists(), 'commands: skill install --help installs nothing')
    env['BY_HAND_PORT'] = ''
    t.expect(cli('path')[0] == 0, 'commands: an empty BY_HAND_PORT')
    server = byhand.ThreadingHTTPServer(('127.0.0.1', 0), byhand.Page)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    env['BY_HAND_PORT'] = str(server.server_port)
    t.expect(cli('--no-browser')[0] == 0, 'commands: a second start finds the first')
    env['BY_HAND_HOME'] = str(DATA / 'second')
    code, out = cli('--no-browser')
    t.expect(code == 1 and str(byhand.WORK) in out, 'commands: a second folder does not open the first', out)
    env['BY_HAND_HOME'] = str(DATA)
    server.shutdown()
    t.expect(cli('skill', 'install', str(DATA / 'other'))[0] == 0 and (DATA / 'other/by-hand/SKILL.md').exists(), 'commands: skill install into a folder')
    shutil.copytree(byhand.EXAMPLE / '1-slug', byhand.UNITS / '3-slug')
    code, out = cli('test', '3')
    t.expect(code == 0 and '3-slug done' in out, 'commands: test runs one unit', out)
    t.expect(cli('test', '3', '4')[0] == 1, 'commands: test names a unit that is missing')
    about = byhand.UNITS / '3-slug/unit.txt'
    text = about.read_text()
    about.write_text(text.replace('tool: ', 'tool:'))
    code, out = cli('test', '3')
    t.expect(code == 1 and 'unit.txt' in out, 'commands: test finds a mistake in unit.txt', out)
    about.write_text('title: A\nabout: Two\nlines\n')
    t.expect(cli('record')[0] == 0, 'commands: a mistake in unit.txt does not stop the program', cli('record')[1])
    about.unlink()
    code, out = cli('test', '3')
    t.expect(code == 0 and '3-slug done' in out and 'no unit.txt yet' in out, 'commands: test runs a unit that has no unit.txt yet', out)
    t.expect(cli('test')[0] == 1, 'commands: test without a number leaves out unfinished units')
    byhand.note('1-slug/2-words', 'passed')
    byhand.note('3-slug/2-words', 'passed')
    t.expect('Code steps: 1 alone' in cli('record')[1], 'commands: record adds up only what it lists', cli('record')[1])
    t.expect(str(byhand.UNITS / '4-') in cli('path')[1], 'commands: path counts on')
    shutil.copytree(byhand.EXAMPLE / '1-slug', byhand.UNITS / '1-slug')
    code, out = cli('test', '1')
    t.expect(code == 1 and 'another name than the example' in out, 'commands: test refuses the name of the example', out)
    shutil.rmtree(byhand.UNITS / '1-slug')
    t.expect(cli('nonsense')[0] == 1 and cli('--help')[0] == 0, 'commands: help')


if __name__ == '__main__':
    for u in byhand.built(byhand.EXAMPLE):
        t.test_unit(u)
        print(u.name, 'done', flush=True)
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
    failed = t.report()
    shutil.rmtree(DATA, ignore_errors=True)
    sys.exit(failed)
