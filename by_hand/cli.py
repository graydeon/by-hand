"""by-hand: rebuild small pieces of agent-written code yourself.

For you:
  by-hand                 open the page where you left off (Ctrl-C here stops it)
  by-hand check           run the checks for the step you are on, in this terminal
  by-hand advisor         open Claude Code in the lesson's folder; it asks and hints, never writes
  by-hand record          what you finished alone, with a hint, or with the answer

For your coding agent, which builds the units:
  by-hand skill           print how to build a unit from a project
  by-hand skill install [FOLDER]
                          tell your agents about it; FOLDER is where an agent keeps its skills
  by-hand path            print where the units, the next unit and the example are
  by-hand test [N ...]    test unit N, finished or not, or all of your finished units

Everything is plain text in ~/.local/share/by-hand: units/ has the lessons, work/ has your code,
and work/progress.txt has one line per event.
Settings: BY_HAND_HOME (another folder for all of that), BY_HAND_EDITOR (such as "code"), BY_HAND_PORT (8497).
"""
import datetime as dt
import contextlib, html, json, os, re, shlex, shutil, signal, subprocess, sys, threading, urllib.parse, urllib.request, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXAMPLE = HERE / 'example'
DATA = Path(os.environ.get('BY_HAND_HOME') or
            Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share') / 'by-hand').expanduser().resolve()
UNITS, WORK = DATA / 'units', DATA / 'work'
PORT = int(os.environ.get('BY_HAND_PORT') or 8497)
HELP = ['question', 'hint', 'docs', 'answer']


# lessons: a file is "key: value" lines, a blank line, then text cut up by "=== name" lines

def read_parts(path):
    head, _, body = path.read_text().partition('\n\n')
    meta = dict(line.split(': ', 1) for line in head.splitlines())
    parts, name = {'body': []}, 'body'
    for line in body.splitlines():
        if line.startswith('=== '):
            name = line[4:].strip()
            parts[name] = []
        else:
            parts[name].append(line)
    return meta, {k: '\n'.join(v).strip('\n') for k, v in parts.items()}


def built(where):
    """The finished units in a folder, in order. unit.txt is written last, so one without it is still being built."""
    return sorted((p.parent for p in where.glob('[0-9]*-*/unit.txt')), key=lambda p: int(p.name.split('-')[0]))


def lessons():
    return UNITS if built(UNITS) else EXAMPLE


def home(unit):
    """Where a unit's lessons are."""
    return UNITS / unit if (UNITS / unit / 'unit.txt').exists() else EXAMPLE / unit


def units(also=None):
    """What the page lists. also: the unit somebody is in. It may be the example's, after an own unit has taken its place."""
    out, folders = [], built(lessons())
    if EXAMPLE / str(also) in built(EXAMPLE) and home(also) not in folders:
        folders.append(home(also))
    for folder in folders:
        # one bad line in one unit must not close the others: by-hand test complains about it
        meta = {**dict.fromkeys(('title', 'tool', 'lang', 'time', 'about'), '?'),
                **dict(l.split(': ', 1) for l in (folder / 'unit.txt').read_text().splitlines() if ': ' in l)}
        steps = sorted((p.stem for p in folder.glob('[0-9]*.md')), key=lambda s: int(s.split('-')[0]))
        out.append({'id': folder.name, 'steps': steps, **meta})
    return out


# progress: "2026-12-22 19:04 1-now/2-split passed"

def note(where, what):
    WORK.mkdir(parents=True, exist_ok=True)
    with open(WORK / 'progress.txt', 'a') as f:
        f.write(f'{dt.datetime.now():%Y-%m-%d %H:%M} {where} {what}\n')


def events():
    try:
        lines = (WORK / 'progress.txt').read_text().splitlines()
    except FileNotFoundError:
        return []
    return [(l[:16], *l[17:].rsplit(' ', 1)) for l in lines if l[17:].count(' ')]  # a unit's name may have a space in it


def progress():
    """{unit/step: {done, help, how}}. A restart clears done and help; how remembers the first finish."""
    state = {}
    for when, where, what in events():
        if what == 'restarted':
            for key, s in state.items():
                if key.startswith(where + '/'):
                    s.update(done=False, skipped=False, help=[], tries=0)
            continue
        s = state.setdefault(where, {'done': False, 'skipped': False, 'help': [], 'tries': 0, 'how': None, 'all': set()})
        if what in HELP or what in ('advisor', 'saw-agents-code'):
            s['help'].append(what)
            s['all'].add(what)
        elif what == 'failed':
            s['tries'] += 1
        elif what == 'skipped':
            s['skipped'] = True
        elif what in ('passed', 'wrote', 'finished'):
            s['done'] = True
            if not s['how']:
                got = s['all']
                s['how'] = (what if what != 'passed' else
                            'with the answer' if got & {'answer', 'saw-agents-code'} else
                            'with the advisor' if 'advisor' in got else
                            'with a hint' if got else 'alone')
                s['when'] = when
    return state


def here():
    """The step the learner is on: the last one opened, or the first."""
    all_steps = [f"{u['id']}/{s}" for u in units() for s in u['steps']]
    opened = [w for _, w, what in events() if what == 'opened' and w in all_steps]
    return opened[-1] if opened else all_steps[0]


# the learner's folder

def folder(unit):
    """The learner's folder for a unit, filled with the starting files the first time."""
    WORK.mkdir(parents=True, exist_ok=True)
    if not (WORK / '.git').exists() and shutil.which('git'):
        p = subprocess.run(['git', '-c', 'init.defaultBranch=main', 'init', '-q', WORK], capture_output=True)  # Git before 2.28 has no -b
        if p.returncode == 0:
            (WORK / '.git/info').mkdir(exist_ok=True)
            (WORK / '.git/info/exclude').write_text('before/\nlast-check.txt\nprogress.txt\nnotes.txt\n__pycache__/\n')
    mine = WORK / unit
    if not mine.exists():
        shutil.copytree(home(unit) / 'start', mine, ignore=shutil.ignore_patterns('.keep', '__pycache__'))
    return mine


def restart(unit):
    """Move everything written there into before/<time>/ and lay out the starting files again."""
    with LOCK:
        mine = folder(unit)
        keep = mine / 'before' / f'{dt.datetime.now():%Y-%m-%d-%H%M%S}'
        if keep.exists():  # a double click
            return keep
        keep.mkdir(parents=True)
        for p in list(mine.iterdir()):
            if p.name != 'before':
                shutil.move(p, keep / p.name)
        shutil.copytree(home(unit) / 'start', mine, dirs_exist_ok=True, ignore=shutil.ignore_patterns('.keep', '__pycache__'))
        note(unit, 'restarted')
        return keep


def notes(unit):
    """notes.txt: what was written on the page, one [heading] per box."""
    try:
        text = (WORK / unit / 'notes.txt').read_text()
    except FileNotFoundError:
        return {}
    out = {}
    for m in re.finditer(r'^\[([\w -]+)\]\n(.*?)(?=^\[[\w -]+\]\n|\Z)', text, re.S | re.M):
        out[m[1]] = m[2].strip('\n')
    return out


LOCK = threading.Lock()  # the page may save two boxes at once, and both are in one file


def write_note(unit, key, text):
    with LOCK:
        folder(unit)
        all_notes = notes(unit)
        # a line that looks like a heading would split the box in two
        all_notes[key] = re.sub(r'^(\[[\w -]+\])$', r' \1', text.replace('\r', ''), flags=re.M).strip('\n')
        new = WORK / 'notes.new'  # if the disk is full, this fails and the old file is still whole
        new.write_text(''.join(f'[{k}]\n{v}\n\n' for k, v in all_notes.items()))
        new.replace(WORK / unit / 'notes.txt')


RUNNING = set()  # process groups of checks


def stop_checks(groups):
    """End checks together with the learner's programs that they started."""
    for g in list(groups):
        with contextlib.suppress(OSError):  # nothing left to stop
            os.killpg(g, signal.SIGKILL)


def run_checks(unit, step, mine):
    """Run a step's checks in another process. unit and mine are folders."""
    p = subprocess.Popen([sys.executable, '-B', HERE / 'checklib.py', unit, step, mine], text=True, errors='replace',
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, start_new_session=True)
    RUNNING.add(p.pid)
    err = ''
    try:
        out, err = p.communicate(timeout=180)
        return json.loads(out.splitlines()[-1])
    except subprocess.TimeoutExpired:
        return {'ok': False, 'items': [{'ok': False, 'label': 'The checks took more than three minutes, so they were stopped.',
                                        'tip': 'Look for a loop that never ends, or for something very slow.'}]}
    except (ValueError, IndexError):
        return {'ok': False, 'broke': True, 'items': [{'ok': False, 'label': 'The checker itself broke. This is not your code.', 'error': err[-1500:]}]}
    finally:
        stop_checks([p.pid])
        RUNNING.discard(p.pid)
        p.wait()


def check(unit, step):
    """Check a copy of the learner's folder, and keep the result."""
    folder(unit)
    result = run_checks(home(unit), step, WORK / unit)
    note(f'{unit}/{step}', 'passed' if result['ok'] else 'failed')
    (WORK / unit / 'last-check.txt').write_text(f'{step}\n\n' + plain(result))
    return result


def plain(result):
    """The result as text. Only the first failure is shown in full: fix that one first."""
    out, failed = [], False
    for i in result['items']:
        out.append(('ok    ' if i['ok'] else 'FAIL  ') + i['label'])
        if not i['ok'] and not failed or i['ok'] and 'mine' in i:
            failed = failed or not i['ok']
            for key, name in (('got', 'got'), ('want', 'wanted'), ('mine', 'yours'), ('theirs', 'agents'),
                              ('printed', 'printed'), ('error', 'error'), ('tip', '->')):
                if i.get(key):
                    out.append(f'      {name:8}' + i[key].replace('\n', '\n' + ' ' * 14))
    return '\n'.join(out) + '\n'


# text to HTML: paragraphs, lists, fences, `code`, **bold**, [links](url)

WORDS = {'python': 'and as assert break class continue def elif else except finally for from global if import in is '
                   'lambda not or pass raise return try while with yield None True False',
         'go': 'break case const continue default defer else for func if import interface map package range return '
               'struct switch type var nil true false string int error bool byte',
         'js': 'async await break case catch class const continue default delete do else export extends finally for '
               'function if import in instanceof let new of return switch this throw try typeof var while yield null '
               'undefined true false'}
WORDS['javascript'] = WORDS['js']


def color(code, lang):
    if lang not in WORDS:
        return html.escape(code)
    mark = '#' if lang == 'python' else '//'
    token = re.compile(rf'''(?P<c>{mark}[^\n]*)|(?P<s>"""[\s\S]*?"""|f?r?"(?:\\.|[^"\\\n])*"|f?r?'(?:\\.|[^'\\\n])*'|`[^`]*`)'''
                       rf"|(?P<k>\b(?:{'|'.join(WORDS[lang].split())})\b)")
    out, at = [], 0
    for m in token.finditer(code):
        out += [html.escape(code[at:m.start()]), f'<i class={m.lastgroup}>{html.escape(m[0])}</i>']
        at = m.end()
    return ''.join(out) + html.escape(code[at:])


def inline(s):
    code = re.findall(r'`([^`]+)`', s := html.escape(s, quote=False))
    s = re.sub(r'`[^`]+`', '\0', s)  # out of the way, because ** and [ ] mean something else in code
    s = re.sub(r'\*\*([^*]+)\*\*', r'<b>\1</b>', s)
    s = re.sub(r'\[([^\]]+)\]\((https?://[^)\s]+)\)', r'<a href="\2" target=_blank rel=noreferrer>\1</a>', s)
    return re.sub('\0', lambda _: f'<code>{code.pop(0)}</code>', s)


def markup(text):
    out, lines = [], text.split('\n')
    while lines:
        line = lines.pop(0)
        if line.startswith('```'):
            lang, code = line[3:].split(' ')[0], []
            while lines and not lines[0].startswith('```'):
                code.append(lines.pop(0))
            lines[:1] = []
            out.append(f'<pre class="{lang}">{color(chr(10).join(code), lang)}</pre>')
        elif m := re.match(r'(- |\d+\. )', line):
            tag, items = 'ul' if m[1] == '- ' else 'ol', [line[m.end():]]
            while lines and lines[0].strip() and not lines[0].startswith('```'):
                nxt = lines.pop(0)
                n = re.match(r'(- |\d+\. )', nxt)
                if n:
                    items.append(nxt[n.end():])
                else:
                    items[-1] += ' ' + nxt.strip()
            start = f' start={int(m[1][:-2])}' if tag == 'ol' else ''  # a blank line or code between two items makes two lists
            out.append(f'<{tag}{start}>' + ''.join(f'<li>{inline(i)}</li>' for i in items) + f'</{tag}>')
        elif line.startswith('## '):
            out.append(f'<h2>{inline(line[3:])}</h2>')
        elif line.strip():
            para = [line]
            while lines and lines[0].strip() and not re.match(r'```|- |\d+\. |## ', lines[0]):
                para.append(lines.pop(0))
            out.append(f'<p>{inline(" ".join(para))}</p>')
    return '\n'.join(out)


# what the page asks for

def overview(also=None):
    state = progress()
    us = units(also)
    for u in us:
        u['steps'] = [{'id': s, 'title': read_parts(home(u['id']) / f'{s}.md')[0]['title'],
                       **{k: state.get(f"{u['id']}/{s}", {}).get(k) for k in ('done', 'skipped', 'how')}}
                      for s in u['steps']]
    return {'units': us, 'example': lessons() != UNITS, 'here': here(), 'work': str(WORK).replace(str(Path.home()), '~')}


def step_data(unit, step):
    mine = folder(unit)
    meta, parts = read_parts(home(unit) / f'{step}.md')
    s = progress().get(f'{unit}/{step}', {})
    written = notes(unit)
    seen = [h for h in HELP if h in s.get('help', []) and h in parts]
    left = [h for h in HELP if h in parts and h not in seen]
    data = {**meta, 'unit': unit, 'step': step, 'body': markup(parts['body']),
            'done': s.get('done', False), 'help': [[h, markup(parts[h])] for h in seen], 'next_help': left[:1],
            'text': written.get(step, ''), 'answer': written.get(f'{step} after', ''),
            'folder': str(mine).replace(str(Path.home()), '~')}
    if meta['kind'] == 'write' and data['done']:
        data['good'] = markup(parts['good'])
        data['ask'] = inline(parts.get('ask', ''))
    if meta['kind'] == 'compare':
        data.update(compare(unit, step, meta, parts, written))
    return data


def left_before(unit, step):
    """Code steps before this one that are not done and whose answer was not seen."""
    state, out = progress(), []
    for s in next(u for u in units(unit) if u['id'] == unit)['steps']:
        if s == step:
            return out
        st = state.get(f'{unit}/{s}', {'help': []})
        if read_parts(home(unit) / f'{s}.md')[0]['kind'] == 'code' and not st.get('done') and 'saw-agents-code' not in st['help']:
            out.append(s)


def compare(unit, step, meta, parts, written):
    if left_before(unit, step):
        return {'early': True}
    lang = meta['lang']
    theirs = (home(unit) / 'original' / meta['theirs']).read_text().rstrip('\n').split('\n')
    marks, out = {}, []
    for name, text in parts.items():
        if name.startswith('note '):
            find = name[5:]
            at = next((i for i, l in enumerate(theirs) if find in l and i not in marks), None)
            marks[at] = len(out) + 1
            out.append({'n': len(out) + 1, 'html': markup(text), 'choice': written.get(f'{step} note {len(out) + 1}', '')})
    base = folder(unit) if meta.get('mine_unit', unit) == unit else WORK / meta['mine_unit']
    path = base / meta['mine']
    code = path.read_text(errors='replace') if path.exists() else f'(no {meta["mine"]} yet)'
    colored = color('\n'.join(theirs), lang).split('\n')
    return {'mine_code': color(code, meta.get('mine_lang', lang)), 'notes': out,
            'theirs_code': [[marks.get(i), l] for i, l in enumerate(colored)]}


def open_editor(path):
    # BY_HAND_EDITOR must open its own window: there is no terminal behind the page
    for cmd in (shlex.split(os.environ.get('BY_HAND_EDITOR', '')), ['xdg-open'], ['open']):
        if cmd and shutil.which(cmd[0]):
            subprocess.Popen(cmd + [str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             stdin=subprocess.DEVNULL, start_new_session=True)
            return


class Page(BaseHTTPRequestHandler):
    def reply(self, data, kind='application/json', code=200):
        data = data if isinstance(data, bytes) else json.dumps(data).encode()
        self.send_response(code)
        self.send_header('Content-Type', kind + '; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(data)

    def local(self):
        # This server runs code, so only this machine's own page may talk to it.
        name = (self.headers.get('Host') or '').rsplit(':', 1)[0]
        if name in ('127.0.0.1', 'localhost'):
            return True
        self.reply({'error': 'local only'}, code=403)

    def where(self, q):
        u = next((u for u in units(q.get('unit')) if u['id'] == q.get('unit')), None)
        if not u or q.get('step') not in u['steps']:
            raise KeyError('no such step')
        return u['id'], q['step']

    def do_GET(self):
        if not self.local():
            return
        url = urllib.parse.urlsplit(self.path)
        q = dict(urllib.parse.parse_qsl(url.query))
        try:
            if url.path == '/':
                self.reply((HERE / 'page.html').read_bytes(), 'text/html')
            elif url.path == '/api/hello':
                self.reply({'by-hand': str(WORK)})
            elif url.path == '/api/all':
                self.reply(overview(q.get('also')))
            elif url.path == '/api/step':
                unit, step = self.where(q)
                if here() != f'{unit}/{step}' or not events():
                    note(f'{unit}/{step}', 'opened')
                self.reply(step_data(unit, step))
            else:
                self.reply({'error': 'not found'}, code=404)
        except KeyError as e:
            self.reply({'error': str(e)}, code=404)

    def do_POST(self):
        if not self.local():
            return
        if self.headers.get('X-By-Hand') != '1':  # another site's page cannot send this header
            return self.reply({'error': 'local only'}, code=403)
        q = json.loads(self.rfile.read(int(self.headers.get('Content-Length') or 0)) or b'{}')
        try:
            unit, step = self.where(q)
        except KeyError as e:
            return self.reply({'error': str(e)}, code=404)
        at, do = f'{unit}/{step}', self.path.removeprefix('/api/')
        meta, parts = read_parts(home(unit) / f'{step}.md')
        if do == 'check':
            return self.reply(check(unit, step))
        if do == 'help':
            left = step_data(unit, step)['next_help']
            if left:
                note(at, left[0])
        elif do == 'write':  # saved while typing; "final" shows the good version
            write_note(unit, step + (' after' if q.get('after') else ''), q['text'])
            if q.get('final') and not q.get('after'):
                note(at, 'wrote')
        elif do == 'choose':
            write_note(unit, f"{step} note {int(q['n'])}", q['choice'])
        elif do == 'finish':
            note(at, 'finished')
        elif do == 'skip':
            note(at, 'skipped')
        elif do == 'reveal' and meta['kind'] == 'compare':
            for s in left_before(unit, step):
                note(f'{unit}/{s}', 'saw-agents-code')
        elif do == 'restart':
            return self.reply({'kept': str(restart(unit)).replace(str(Path.home()), '~')})
        elif do == 'open':
            f = folder(unit) / meta.get('file', '')
            if meta.get('file') and not f.exists():
                f.parent.mkdir(parents=True, exist_ok=True)
                f.touch()
            open_editor(f)
        else:
            return self.reply({'error': 'not found'}, code=404)
        self.reply(step_data(unit, step))

    def log_message(self, *a):
        pass


def serve(browser):
    url = f'http://127.0.0.1:{PORT}/'
    try:
        server = ThreadingHTTPServer(('127.0.0.1', PORT), Page)
    except OSError:
        try:
            with urllib.request.urlopen(url + 'api/hello', timeout=3) as r:
                other = json.load(r).get('by-hand')
        except (OSError, ValueError, AttributeError):
            other = None
        if other != str(WORK):
            sys.exit(f"by-hand: port {PORT} is taken by {'by-hand for ' + other if other else 'something else'}. Try: BY_HAND_PORT={PORT + 1} by-hand")
        print(f'Already running: {url}')
        return browser and webbrowser.open(url)
    print(f'{url}\nCtrl-C to stop. Everything is saved as you go.')
    if browser:
        threading.Timer(0.3, webbrowser.open, [url]).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        stop_checks(RUNNING)
        print()


def next_unit():
    return max([int(p.name.split('-')[0]) for p in UNITS.glob('[0-9]*-*')], default=0) + 1


def paths():
    print(f'units     {UNITS}\nnew unit  {UNITS}/{next_unit()}-<short-name>\n'
          f'example   {EXAMPLE}\nchecklib  {HERE}/checklib.py')


def install_skill(folder):
    """Give agents a short skill that sends them to `by-hand skill`, so it never falls behind the program."""
    if folder:
        places = [Path(folder).expanduser()]
    else:
        home = Path.home()
        places = [home / to for to, there in (('.claude/skills', ['.claude']), ('.agents/skills', ['.agents', '.codex']))
                  if any((home / t).is_dir() for t in there)]
    if not places:
        sys.exit('by-hand: found no agent here. Name the folder where yours keeps skills: by-hand skill install FOLDER')
    head = (HERE / 'SKILL.md').read_text().split('\n---\n')[0]
    text = head + '\n---\n\nRun `by-hand skill` and follow what it prints.\n'
    left = []
    for place in places:
        skill = place / 'by-hand'
        file = skill / 'SKILL.md'
        if skill.is_symlink() or file.is_symlink() or file.exists() and 'Run `by-hand skill`' not in file.read_text():
            left.append(f'by-hand: {skill} is there already and is not from this command, so it was left alone.')
            continue
        skill.mkdir(parents=True, exist_ok=True)
        file.write_text(text)
        print(f'Installed {file}')
    if left:
        sys.exit('\n'.join(left))


def advisor():
    unit, step = here().split('/')
    meta, parts = read_parts(home(unit) / f'{step}.md')
    lesson = '\n\n'.join([f"Step: {meta['title']}", parts['body']] +
                         [f'({h} on the page) {parts[h]}' for h in ('question', 'hint', 'docs') if h in parts])
    note(f'{unit}/{step}', 'advisor')
    os.chdir(folder(unit))
    # Read-only tools, and no MCP servers, which could bring tools that write: it cannot write the solution into a file even if it wants to.
    os.execvp('claude', ['claude', '--tools', 'Read,Grep,Glob', '--strict-mcp-config',
                         '--append-system-prompt', (HERE / 'advisor.md').read_text() + '\n\n' + lesson])


def record():
    state = progress()
    for u in units():
        rows = [(s, state.get(f"{u['id']}/{s}", {})) for s in u['steps']]
        if not any(s.get('how') for _, s in rows):
            continue
        print(f"\n{u['title']}  ({u['tool']}, {u['lang']})")
        for s, st in rows:
            if st.get('how'):
                title = read_parts(home(u['id']) / f'{s}.md')[0]['title']
                print(f"  {st['when'][:10]}  {st['how']:17} {title}")
    hows = [state[at]['how'] for u in units() for s in u['steps'] if state.get(at := f"{u['id']}/{s}", {}).get('how')]
    print('\nCode steps: ' + ', '.join(f'{hows.count(h)} {h}' for h in
          ('alone', 'with a hint', 'with the advisor', 'with the answer')))


def main():
    a = sys.argv[1:]
    if a in ([], ['--no-browser']):
        serve(browser=not a)
    elif a == ['check']:
        unit, step = here().split('/')
        meta, _ = read_parts(home(unit) / f'{step}.md')
        if meta['kind'] != 'code':
            sys.exit(f"{meta['title']}: this step happens on the page, so there is nothing to check.")
        print(f"{meta['title']}\n")
        result = check(unit, step)
        print(plain(result))
        sys.exit(0 if result['ok'] else 1)
    elif a == ['advisor']:
        if not shutil.which('claude'):
            sys.exit('by-hand: Claude Code is not installed here. The course works without it.')
        advisor()
    elif a == ['skill']:
        print((HERE / 'SKILL.md').read_text().split('\n---\n', 1)[1].strip())
    elif a[:2] == ['skill', 'install'] and len(a) < 4 and not a[-1].startswith('-'):
        install_skill(a[2] if a[2:] else None)
    elif a == ['path']:
        paths()
    elif a[:1] == ['test'] and all(n.isdigit() for n in a[1:]):
        from by_hand import unittests
        sys.exit(unittests.main(a[1:]))
    elif a == ['record']:
        record()
    elif a in (['help'], ['-h'], ['--help']):
        print(__doc__.strip())
    else:
        sys.exit(__doc__.strip())


if __name__ == '__main__':
    main()
