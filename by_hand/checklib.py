#!/usr/bin/env python3
"""Runs one step's checks on a copy of the learner's folder. Prints one line of JSON.

checklib.py UNIT_FOLDER STEP LEARNER_FOLDER

A unit's checks.py has one function per step: def step_3(t). It uses:
  t.load('now.py')                      import the learner's file
  t.call('split_line', 'a b', want=..)  call a function in it and compare
  t.raises('parse_time', '25:00', ..)   it must raise ValueError
  t.run(['now.py', 'schedule'], ..)     run the program and look at what it prints
  t.learner_tests(..), t.tests(..)      tests the learner writes in Python
  t.go_build, go_calls, go_run, go_tests  the same for Go
  t.command(['node', 'now.js'], ..)     run any command, for every other language
  t.committed(file), t.changed(file)    look at the learner's commits
  t.item(ok, label, got=, want=, tip=)  anything else
Tips are (test, message) pairs: the first test that is true of the result picks the message.
"""
import ast, contextlib, copy, importlib.util, io, json, math, os, pprint, re, shutil, signal, subprocess, sys, tempfile, time, traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

LIMIT = 5  # seconds one piece of the learner's code may take
MOST = 10_000_000  # bytes a program may print
LATE = {'error': f'Still running after {LIMIT} seconds, or printing without end, so it was stopped.',
        'tip': 'Look for a loop that never ends. A `while` loop needs something inside it that changes.'}


class Stop(Exception):
    """No point checking further."""


class TooLong(BaseException):  # so that the learner's own "except Exception" cannot swallow it
    pass


def show(v):
    if isinstance(v, str):
        return repr(v)
    s = pprint.pformat(v, width=76, sort_dicts=False)
    return s if len(s) < 1500 else s[:1500] + ' ...'


def same(a, b):
    """Equal, treating lists and tuples alike and forgiving float rounding."""
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, float) and isinstance(b, (int, float)) or isinstance(b, float) and isinstance(a, int):
        return math.isclose(a, b, rel_tol=1e-10, abs_tol=1e-12) or a != a and b != b
    return a == b


def capture(cmd, timeout, **more):
    """subprocess.run for the learner's programs. One that prints without end would fill the memory, so that counts as too long."""
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        p, end = subprocess.Popen(cmd, stdout=out, stderr=err, stdin=subprocess.DEVNULL, **more), time.monotonic() + timeout
        texts = lambda: [(f.seek(0), f.read(MOST).decode(errors='replace').replace('\r\n', '\n').replace('\r', '\n'))[1] for f in (out, err)]
        while True:
            try:
                p.wait(0.1)
                return subprocess.CompletedProcess(cmd, p.returncode, *texts())
            except subprocess.TimeoutExpired:
                if time.monotonic() > end or os.fstat(out.fileno()).st_size + os.fstat(err.fileno()).st_size > MOST:
                    p.kill()
                    p.wait()
                    raise subprocess.TimeoutExpired(cmd, timeout, *texts()) from None


@contextlib.contextmanager
def limit(t, seconds=LIMIT):
    def stop(*_):
        signal.signal(signal.SIGALRM, give_up)
        raise TooLong

    def give_up(*_):  # an "except:" with nothing after it swallowed the first one
        t.item(False, 'Your code never finishes', **LATE)
        t.finish()
    signal.signal(signal.SIGALRM, stop)
    signal.setitimer(signal.ITIMER_REAL, seconds, 1)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)


def copies(args):
    try:
        return copy.deepcopy(args)
    except Exception:  # some things cannot be copied, such as an open file
        return args


class Checks:
    def __init__(self, unit, mine):
        self.unit, self.real, self.items, self.module = Path(unit), Path(mine), [], None
        self.tmp = Path(tempfile.mkdtemp(prefix='by-hand-'))
        self.dir = self.tmp / 'work'
        shutil.copytree(self.real, self.dir, ignore_dangling_symlinks=True, ignore=shutil.ignore_patterns('before', '__pycache__', 'last-check.txt'))
        os.chdir(self.dir)
        sys.path.insert(0, str(self.dir))
        sys.dont_write_bytecode = True
        sys.argv = ['the checks']  # so that the learner's file does not see ours

    def item(self, ok, label, **more):
        for k, v in more.items():
            if v is not None and not isinstance(v, str):
                more[k] = v = show(v)
            if v and len(v) > 3000:
                more[k] = v[:3000] + ' ...'
        self.items.append({'ok': bool(ok), 'label': label, **{k: v for k, v in more.items() if v}})
        return ok

    def stop(self, label, **more):
        self.item(False, label, **more)
        raise Stop

    def finish(self):
        """Print the result as the last line and end here, whatever the learner's code still has running or planned."""
        os.chdir('/')
        shutil.rmtree(self.tmp, ignore_errors=True)
        sys.stdout.flush()
        print('\n' + json.dumps({'ok': bool(self.items) and all(i['ok'] for i in self.items), 'items': self.items}), file=sys.__stdout__, flush=True)
        os._exit(0)

    def need(self, file):
        path = self.dir / file
        if not path.exists():
            self.stop(f'{file} is not there yet', tip=f'Make a file called {file} in this unit\'s folder. '
                      'If you did, check the spelling and that it is saved.')
        return path

    # errors, said in terms of the learner's file and line

    def explain(self, e, file=None):
        if isinstance(e, TooLong):
            return dict(LATE)
        if isinstance(e, SyntaxError) and e.filename and str(self.dir) in str(e.filename):
            return {'error': f'{Path(e.filename).name} line {e.lineno}: {(e.text or "").strip()}\n{type(e).__name__}: {e.msg}',
                    'tip': 'Python could not read the file. The mistake is on that line or the one just above it.'}
        frames = [f for f in traceback.extract_tb(e.__traceback__) if str(self.dir) in f.filename]
        text = f'{type(e).__name__}: {e}' if not isinstance(e, SystemExit) else f'sys.exit({e.code!r}) was called here'
        if frames:
            f = frames[-1]
            text = f'{Path(f.filename).name} line {f.lineno}: {f.line}\n{text}'
        return {'error': text, 'tip': self.common(e)}

    def common(self, e):
        s = str(e)
        if isinstance(e, UnboundLocalError):
            return 'That variable is first given a value further down, or only inside a loop or an if that did not run. Give it a starting value above the loop.'
        if isinstance(e, NameError):
            return 'Python does not know that name here. Check the spelling, or whether it was only made inside another function.'
        if isinstance(e, IndexError):
            return 'You asked for an item that is not in the list. Print the list just before this line to see what it really holds.'
        if isinstance(e, KeyError):
            return 'That key is not in the dictionary. Print the dictionary just before this line.'
        if isinstance(e, EOFError):
            return 'The program waited for someone to type. The checks cannot type, so take the value as an argument instead.'
        if isinstance(e, TypeError) and "'NoneType' object is not subscriptable" in s:
            return 'The thing before the [ ] is None here, and None has no parts. Check for None first, and only then look inside.'
        if isinstance(e, TypeError) and 'not subscriptable' in s:
            return f"You used [ ] on something that is not a list: it is {s.split(chr(39))[1]}. Print it just before this line."
        if isinstance(e, TypeError) and 'positional argument' in s:
            return 'The number of things passed in does not match the def line.'
        if isinstance(e, TypeError) and 'NoneType' in s:
            return 'Something here is None. Print the names on this line just before it, to see which one, and then find out where it became None.'
        if isinstance(e, TypeError) and "'<" in s or isinstance(e, TypeError) and 'unsupported operand' in s:
            return 'The two sides are different types, such as text and a number.'
        if isinstance(e, FileNotFoundError):
            return 'There is no file at that path.'
        return None

    # Python

    def load(self, file, name=None):
        path = self.need(file)
        out = io.StringIO()
        try:
            spec = importlib.util.spec_from_file_location(name or path.stem, path)
            self.module = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = self.module
            with contextlib.redirect_stdout(out), limit(self):
                spec.loader.exec_module(self.module)
        except (Exception, SystemExit, TooLong) as e:
            why = self.explain(e, file)
            if isinstance(e, SystemExit) or 'sys.argv' in why['error']:
                why['tip'] = ('This ran as soon as the file was opened. Put the part that starts the program under '
                              "`if __name__ == '__main__':` so the functions can be used on their own.")
            self.stop(f'{file} does not run yet', printed=out.getvalue(), **why)
        return self.module

    def fn(self, name):
        f = getattr(self.module, name, None)
        if not callable(f):
            close = [n for n in vars(self.module) if n.lower().replace('_', '') == name.lower().replace('_', '')]
            self.stop(f'There is no function called {name} yet',
                      tip=f'Yours is called {close[0]}. The checks look for {name}.' if close else
                          f'The checks look for `def {name}(...)` at the left edge of the file, not inside another function.')
        return f

    def do(self, f, args):
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out), limit(self):
                return f(*args), out.getvalue(), None
        except (Exception, SystemExit, TooLong) as e:
            return None, out.getvalue(), e

    def call(self, name, *args, want=None, label=None, shown=None, tips=(), ok=None):
        """ok(got) may replace the comparison with want. The function gets copies of the arguments, so that one that
        changes them cannot spoil the next check. If that change is the point: t.do(t.fn(name), [rows]), then look at rows."""
        f = self.fn(name)
        label = label or f"{name}({shown or ', '.join(show(a) for a in args)})"
        got, printed, e = self.do(f, copies(args))
        if e:
            why = self.explain(e)
            for test, tip in tips:
                # a tip about results may be true of anything, an error too: only tips about this error count
                if self.true(test, e) and not self.true(test, Exception()):
                    why['tip'] = tip
                    break
            self.item(False, label, want=show(want), printed=printed, **why)
            if isinstance(e, TooLong):
                raise Stop  # the other cases would take as long, and all of them together too long
            return False
        good = self.true(ok, got) if ok else same(got, want)
        tip = None
        if not good:
            for test, text in tips:
                with contextlib.suppress(Exception):
                    if test(got):
                        tip = text
                        break
            if not tip and got is None and printed:
                tip = 'It printed something but gave nothing back. Use return.'
            elif not tip and got is None:
                tip = 'It gave back None. Either it reached the end without a return, or a return ran too early.'
            elif not tip and type(got) is not type(want) and show(got).strip("'") == show(want).strip("'"):
                tip = f'The value looks right but it is {type(got).__name__}, not {type(want).__name__}.'
        return self.item(good, label, got=show(got), want=show(want), printed=printed, tip=tip)

    def raises(self, name, *args, label=None, says=None):
        f = self.fn(name)
        label = label or f"{name}({', '.join(show(a) for a in args)}) raises ValueError"
        got, printed, e = self.do(f, copies(args))
        if isinstance(e, ValueError):
            if says and not says(str(e)):
                return self.item(False, label, got=f'ValueError: {e}', tip='It raised, but the message should say what to do instead.')
            return self.item(True, label, got=f'ValueError: {e}')
        if isinstance(e, TooLong):
            self.stop(label, want='a ValueError', printed=printed, **LATE)
        if e:
            why = self.explain(e)
            if isinstance(e, SystemExit):
                why['tip'] = 'This function ends the whole program. Raise ValueError instead, and let the caller decide what to do.'
            elif type(e) is Exception:
                why['tip'] = 'Raising is right. Say which kind of problem it is: ValueError, for a value that makes no sense.'
            elif 'must derive from BaseException' in str(e):
                why['tip'] = 'You can only raise an error, not plain text. Put the text inside one: raise ValueError("...").'
            else:
                why['tip'] = f'It did stop, but with {type(e).__name__} by accident. Look for the bad input first and raise ValueError yourself.'
            return self.item(False, label, want='a ValueError', **why)
        tip = ('It printed a message and carried on. raise stops the function and hands the problem to whoever called it.' if printed
               else 'It gave back an answer for something that is not valid.' if got is not None
               else 'It gave back None, so the caller cannot tell what went wrong. Use raise ValueError("...").')
        return self.item(False, label, got=show(got), want='a ValueError', printed=printed, tip=tip)

    def program(self, args, cwd=None):
        """Run the learner's program. Returns (exit code or None if it never ended, output, errors)."""
        env = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONIOENCODING': 'utf-8'}
        try:
            p = capture([sys.executable, *map(str, args)], LIMIT, cwd=cwd or self.dir, env=env)
            return p.returncode, p.stdout, p.stderr
        except subprocess.TimeoutExpired as e:
            return None, e.stdout, ''

    def trace(self, err):
        """The end of a traceback: the learner's last line and the error."""
        lines = [l for l in err.strip().splitlines() if '^^' not in l and '~~' not in l]
        mine = [i for i, l in enumerate(lines) if l.strip().startswith('File ') and str(self.dir) in l]
        if 'Traceback' in err or 'Error' in err:
            if mine:
                m = re.search(r'File "(.+?)", line (\d+)', lines[mine[-1]])
                code = lines[mine[-1] + 1].strip() if mine[-1] + 1 < len(lines) else ''
                return f'{Path(m[1]).name} line {m[2]}: {code}\n{lines[-1]}'
        return err.strip()[-600:]

    def run(self, args, ok, want, label=None, tips=(), cwd=None, code=0):
        """Run the learner's program; ok(output) says whether what it printed is right."""
        self.need(args[0])
        label = label or 'python3 ' + ' '.join(map(str, args))
        rc, out, err = self.program(args, cwd)
        if rc is None:
            self.stop(label, printed=out[-600:], **LATE)
        if 'Traceback' in err or 'SyntaxError' in err or 'IndentationError' in err:
            last = err.strip().splitlines()[-1]
            kind = getattr(__builtins__, last.split(':')[0], Exception) if not isinstance(__builtins__, dict) else __builtins__.get(last.split(':')[0], Exception)
            tip = None
            for test, text in tips:
                with contextlib.suppress(Exception):
                    if test(err):
                        tip = text
                        break
            with contextlib.suppress(Exception):
                tip = tip or self.common(kind(last.partition(': ')[2]))
            return self.item(False, label, got=out.strip() or None, want=want, error=self.trace(err), tip=tip)
        good = self.true(ok, out) and (code is None or bool(rc) == bool(code))
        tip = None
        if not good:
            for test, text in tips:
                with contextlib.suppress(Exception):
                    if test(out):
                        tip = text
                        break
            if not tip and not out.strip() and not err.strip():
                tip = ('It ran and printed nothing. Functions do nothing until something calls them: '
                       "check that the bottom of the file calls yours, and that it prints.")
        return self.item(good, label, got=out.strip() or '(nothing)', want=want, error=err.strip()[-600:] or None, tip=tip)

    def command(self, args, ok, want, label=None, tips=(), code=0, files=()):
        """Run any command in the copy of the learner's folder, for languages without checks of their own.
        ok(output) looks at what it printed. files: {name: text} to add first, such as a script that calls a function.
        Tips see the output and the errors. code=None accepts any exit code."""
        label = label or ' '.join(map(str, args))
        if not shutil.which(args[0]):
            self.stop(f'{args[0]} is not installed, or this terminal cannot find it')
        for name, text in dict(files).items():
            (self.dir / name).write_text(text)
        try:
            p = capture([*map(str, args)], 60, cwd=self.dir)
        except subprocess.TimeoutExpired as e:
            self.stop(label, printed=e.stdout[-600:], error=LATE['error'].replace(f'{LIMIT} seconds', 'a minute'), tip=LATE['tip'])
        good = self.true(ok, p.stdout) and (code is None or bool(p.returncode) == bool(code))
        tip = None if good else next((text for test, text in tips if self.true(test, p.stdout + p.stderr)), None)
        errors = p.stderr.replace(str(self.dir) + '/', '').strip()[-900:]
        return self.item(good, label, got=p.stdout.strip()[-900:] or '(nothing)', want=want, error=None if good else errors, tip=tip)

    # Go. Everything is offline and uses only the standard library.

    def go_env(self):
        return {**os.environ, 'GOFLAGS': '-mod=mod', 'GOPROXY': 'off', 'GOTOOLCHAIN': 'local', 'GOWORK': 'off', 'CGO_ENABLED': '0'}

    def go_tool(self, args, cwd=None):
        if not shutil.which('go'):
            self.stop('Go is not installed, or this terminal cannot find it', tip='Try `go version` in a terminal.')
        try:
            return subprocess.run(['go', *args], cwd=cwd or self.dir, env=self.go_env(), text=True, errors='replace',
                                  capture_output=True, timeout=120, stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            self.stop('go ' + args[0] + ' took more than two minutes', tip='Try again. The first build is the slow one.')

    GO = [
          (r'mismatched types int and (untyped )?string', 'One side is a number and the other is text. If the number comes from range: the first thing range gives is the position. The item is the second: for _, line := range ...'),
          (r'\bsorted\(|\bsort\(|= sort\.', 'sort.Ints(numbers) puts the slice in order. It gives nothing back, so it stands on a line by itself.'),
          (r'cannot use (\w+) \(variable of type int\) as string', r'\1 is a number here. If it comes from range: the first thing range gives is the position, and the item is the second. for _, x := range ...'),
          (r'(\[\]\w+) \(type\) is not an expression', r'\1 is only a type. For an empty slice, write var rows \1.'),
          (r'\bassert\b', 'Go has no assert. Write an if for what would be wrong, and call t.Errorf inside it.'),
          (r'(?s)found.*untyped nil', 'nil cannot stand for text or a Row. Start with an empty one: "" or Row{}, and let the bool say that nothing was found.'),
          (r'unknown field (\w+) in struct literal.*does have (\w+)', r'The struct says \2 and this line says \1. They have to match, capital letters and all.'),
          (r'slice can only be compared to nil', 'Go does not compare slices with == or !=. slices.Equal(a, b) does, from the package slices.'),
          (r'non-constant format string', 'Printf and Errorf want the text first, with %s where the value goes: fmt.Errorf("no column %s", name).'),
          (r'append\(.* is not used', 'append gives back the longer slice, and here nobody keeps it. Store it: rows = append(rows, ...).'),
          (r'declared and not used: (\w+)', r'Go refuses a variable nobody uses. Use \1, or write _ in its place if you do not need it. If \1 already exists outside these { }, := made a second one here: write = to change the first.'),
          (r'(\w+) declared and not used$', r'Go refuses a variable nobody uses. Use \1, or write _ in its place if you do not need it. If \1 already exists outside these { }, := made a second one here: write = to change the first.'),
          (r'"([\w/]+)" imported and not used', r'Go refuses an import nobody uses. Use \1 or delete that import line.'),
          (r'undefined: (\w+)\.([a-z])(\w*)|name ([a-z]\w*) not exported by package (\w+)', 'What you use from a package starts with a capital letter, like strings.SplitN or fmt.Println.'),
          (r'undefined: (\w+)\.(\w+)', r'The package \1 has no \2. go doc \1 lists what it has.'),
          (r'undefined: (fmt|os|strings|strconv|errors|bufio|time|sort|slices)\b', r'Add "\1" to the import list at the top.'),
          (r'non-declaration statement outside function body', 'Outside a function, a line has to start with func, type, var, const or import. A struct starts with type: type Row struct {'),
          (r'\bif not\b', 'Go writes "not" as !, right in front: !ok. For empty text, compare: line == "".'),
          (r':= in composite literal', 'Go has no try. A function that can fail gives back an err, and the next line looks at it.'),
          (r'undefined: None', "Go's word for nothing is nil. It works for errors and slices, not for text, numbers or a Row."),
          (r'undefined: (True|False)', 'true and false have a small letter in Go.'),
          (r'undefined: (print|str|int|len)\b', r'\1 works differently in Go. Look at the examples in the lesson.'),
          (r'\.(append|len|split) undefined', 'Go writes these the other way round: append(rows, row), len(text), strings.Split(text, " ").'),
          (r'use of untyped nil', 'nil alone has no type, so Go cannot tell what this variable will hold. Say it: var best []string, or use a bool beside it.'),
          (r'cannot use nil as (\S+) value', r'nil only works for errors, slices and maps. A \1 always has a value: "" for text, 0 for a number, Row{} for a Row.'),
          (r'too many arguments in conversion to (\w+)', r'\1 is a struct, and it is filled with curly brackets: \1{Day: ..., Time: ...}.'),
          (r'unexpected (?:name )?and\b', 'Go writes "and" as &&.'),
          (r'unexpected (?:name )?or\b', 'Go writes "or" as ||.'),
          (r'unexpected (?:name )?not\b|undefined: not\b', 'Go writes "not" as !, right in front: !ok.'),
          (r'(?s)(?=.*\b(?:if|else|for)\b.*:\n).*unexpected :', 'No colon in Go. The line ends with { and the block ends with }.'),
          (r'unexpected name elif|elif', 'Go writes elif as else if, on the same line as the }: } else if x {'),
          (r'unexpected keyword else', 'else goes on the same line as the } before it: } else {'),
          (r'U\+0023', 'Comments start with // in Go.'),
          (r'(?s)""".*string', 'Text over several lines goes between backticks in Go: `like this`.'),
          (r'\btry\b', 'Go has no try. A function that can fail gives back an err, and the next line looks at it.'),
          (r'unexpected :, expected|unexpected :', 'There is a colon here that Go does not want. A block starts with {. In a struct type, it is Day string.'),
          (r'(?s)return.*\[\]\W.*unexpected comma', 'An empty slice is nil in Go, and so is no error: return nil, nil.'),
          (r'undefined: (\w+)', r'Go does not know the name \1. Check the spelling and the capital letters: Row and row are two names.'),
          (r'missing return', 'A function that promises a value must return one on every path, also after the loop ends.'),
          (r'non-name .* on left side of :=|no new variables on left side of :=', ':= makes a new variable. To change one that exists, use = .'),
          (r'cannot use .* \(.*type (\S+).*\) as (\S+) value', r'The type here is \1, and what is needed is \2.'),
          (r'assignment mismatch: (\d+) variables? but .* returns (\d+)', r'Count both sides: what comes back is \2, and there are names for \1.'),
          (r"unexpected newline, expected|unexpected semicolon or newline", 'Go wants the opening { on the same line as the func, if or for.'),
          (r'mismatched types (\S+) and (\S+)', r'One side is \1 and the other is \2. Go never converts for you.'),
          (r'not enough arguments in call|too many arguments in call', 'The number of things passed in does not match the func line.'),
          (r'too many return values|not enough return values', 'The return line and the func line disagree about how many values come back.'),
          (r"invalid character U\+0027|more than one character in rune literal", "Text goes in double quotes in Go. Single quotes are for one character.")]

    def go_error(self, err):
        lines = [l for l in err.splitlines() if re.match(r'^(\./|vet: )?[\w.-]+\.go:\d+', l.strip())]
        lines.sort(key=lambda l: 'imported and not used' in l or 'declared and not used' in l and ':= range' not in l)  # often only a result of the real mistake
        first = lines[0].strip().removeprefix('vet: ').removeprefix('./') if lines else err.strip()[:600]
        m = re.match(r'([\w.-]+\.go):(\d+)(?::\d+)?: (.*)', first)
        if m:
            src = self.dir / m[1]
            code = src.read_text().splitlines()[int(m[2]) - 1].strip() if src.exists() and int(m[2]) <= len(src.read_text().splitlines()) else ''
            first = f'{m[1]} line {m[2]}: {code}\n{m[3]}'
        tip = next((re.search(p, first).expand(t) for p, t in self.GO if re.search(p, first)), None)
        if m := re.search(r'undefined: (\w+)$', first):
            plain = lambda s: s.replace('_', '').lower()
            for w in re.findall(r'^(?:func|type) (\w+)', '\n'.join(f.read_text() for f in self.dir.glob('*.go')), re.M):
                if plain(w) == plain(m[1]):
                    tip = f'You called it {w}. The name has to match exactly, capital letters and all.'
        # a func line written the Python way upsets other lines first, so look for that before anything else
        for f in self.dir.glob('*.go'):
            for n, line in enumerate(f.read_text().splitlines() if lines else [], 1):
                if m := re.match(r'func \w+\((string|int|\[\]\w+) (\w+)', line):
                    return {'error': f'{f.name} line {n}: {line}', 'tip': f'The name comes first and its type after it: {m[2]} {m[1]}.'}
                if m := re.match(r'func \w+\((?:.* )?(\w+)\)', line):
                    if len(line.split('(')[1].split(')')[0].split(',')[-1].split()) == 1:
                        return {'error': f'{f.name} line {n}: {line}', 'tip': f'What type is {m[1]}? In a func line, each name needs its type after it.'}
        if len(lines) > 1:
            first += f'\n(and {len(lines) - 1} more; fix this one first)'
        return {'error': first, 'tip': tip}

    def go_build(self, *files):
        """Compile the learner's folder. Stops the checks if it does not compile."""
        for f in files:
            self.need(f)
        p = self.go_tool(['build', '-o', str(self.tmp / 'prog'), '.'])
        if p.returncode:
            self.stop('It does not compile yet', **self.go_error(p.stderr))
        self.item(True, 'It compiles')

    def go_run(self, args, ok, want, label=None, tips=(), code=0, cwd=None):
        label = label or 'go run . ' + ' '.join(args)
        try:
            p = capture([self.tmp / 'prog', *args], LIMIT, cwd=cwd or self.dir)
        except subprocess.TimeoutExpired as e:
            self.stop(label.strip(), printed=e.stdout[-600:], error=LATE['error'], tip='Look for a loop that never ends.')
        if 'panic:' in p.stderr:
            head = re.search(r'panic: (.*)', p.stderr)[1]
            at = next((m for m in re.finditer(r'/([\w.-]+\.go):(\d+)', p.stderr) if (self.dir / m[1]).exists()), None)
            err = head
            if at:
                err = f'{at[1]} line {at[2]}: {(self.dir / at[1]).read_text().splitlines()[int(at[2]) - 1].strip()}\n{head}'
            tip = 'You asked for an item past the end of the slice. Check its len first.' if 'out of range' in head else None
            for test, text in tips:
                with contextlib.suppress(Exception):
                    if test(p.stdout + p.stderr):
                        tip = text
                        break
            return self.item(False, label.strip(), want=want, got=p.stdout.strip() or None, error=err, tip=tip)
        good = self.true(ok, p.stdout) and (code is None or bool(p.returncode) == bool(code))
        tip = None
        if not good:
            for test, text in tips:
                with contextlib.suppress(Exception):
                    if test(p.stdout + p.stderr):
                        tip = text
                        break
            if not tip and not p.stdout.strip() and p.stderr.strip() and re.search(r'^\s*print(ln)?\(', '\n'.join(f.read_text() for f in self.dir.glob('*.go')), re.M):
                tip = 'print and println on their own write to the error output. Use fmt.Println.'
            if not tip and p.stdout.strip() == '' and p.stderr.strip() == '':
                tip = 'It ran and printed nothing. main is the only function Go starts by itself.'
        return self.item(good, label.strip(), got=p.stdout.strip() or '(nothing)', want=want, error=p.stderr.strip()[-600:] or None, tip=tip)

    def go_calls(self, calls, needs=(), imports=()):
        """calls: (label, Go expression giving a string, wanted string, tips). Run from a test file added to the copy."""
        src = '\n'.join(p.read_text() for p in self.dir.glob('*.go') if not p.name.endswith('_test.go'))
        for sig, name in needs:
            if not re.search(sig, src):
                p = self.go_tool(['build', '-o', str(self.tmp / 'prog'), '.'])
                if p.returncode and list(self.dir.glob('*.go')):
                    self.stop('It does not compile yet', **self.go_error(p.stderr))
                plain = lambda s: s.replace('_', '').lower()
                if name.endswith(' field in Row') and re.search(rf'\b{name.split()[0].lower()}\b', src):
                    self.stop(f'There is no {name} yet', tip=f'The field has to be called {name.split()[0]}, with a capital letter.')
                near = next((w for w in re.findall(r'^(?:func|type) (\w+)', src, re.M) if plain(w) == plain(name.split()[-1 if 'type' not in name else 1])), None)
                if near:
                    self.stop(f'There is no {name} yet', tip=f'You called it {near}. The name has to match exactly, capital letters and all.')
                self.stop(f'There is no {name} yet', tip=f'The checks look for `{name}`.')
        for p in self.dir.glob('*_test.go'):
            p.unlink()
        body = ''.join(f'\tfunc() {{ defer func() {{ if e := recover(); e != nil {{ zzFmt.Printf("\\x01{i}\\x02PANIC %v\\x03", e) }} }}(); '
                       f'zzFmt.Printf("\\x01{i}\\x02%s\\x03", {expr}) }}()\n' for i, (_, expr, _, _) in enumerate(calls))
        (self.dir / 'zz_check_test.go').write_text(
            'package main\nimport (\n\tzzFmt "fmt"\n\t"testing"\n' + ''.join(f'\t"{i}"\n' for i in imports) +
            ')\nfunc TestZZ(t *testing.T) {\n' + body + '}\n')
        p = self.go_tool(['test', '-vet=off', '-count=1', '-timeout', '10s', '-run', 'TestZZ', '-v', '.'])
        found = dict(re.findall(r'\x01(\d+)\x02(.*?)\x03', p.stdout, re.S))
        if not found:
            text = p.stderr + p.stdout
            if 'test timed out' in text:
                self.stop('Your code never finishes', tip='Look for a loop that never ends.')
            why = self.go_error(text)
            if 'zz_check_test.go' in why['error']:
                why['error'] = re.sub(r'zz_check_test\.go line \d+: .*\n', '', why['error'])
                why['tip'] = why['tip'] or 'The func line does not match what the lesson asks for. Compare the types and their order.'
                if 'mismatch' in why['error'] or 'cannot use' in why['error'] or 'arguments' in why['error']:
                    why['tip'] = 'The func line does not match what the lesson asks for. Compare the types and their order.'
            self.stop('It does not fit the checks yet', **why)
        for i, (label, _, want, tips) in enumerate(calls):
            got = found.get(str(i), '(not reached)')
            tip = None
            if got != want:
                tip = next((text for test, text in tips if self.true(test, got)), None)
                if not tip and 'out of range' in got:
                    tip = 'You asked for an item past the end of the slice. Check its len first.'
            self.item(got == want, label, got=got, want=want, tip=tip)

    @staticmethod
    def true(test, got):
        with contextlib.suppress(Exception):
            return test(got)
        return False

    # tests the learner writes: they must pass on a right version and fail on each wrong one

    def learner_tests(self, test_file, module, right, wrong):
        """right: source text. wrong: [(what is wrong with it, source text)]. The source replaces `module`."""
        assert not isinstance(wrong, dict), 'learner_tests: wrong is a list of (what is wrong, source) pairs, not a dictionary'
        path = self.need(test_file)
        try:
            compile(path.read_text(), str(path), 'exec')
        except SyntaxError as e:
            self.stop(f'{test_file} does not run yet', **self.explain(e))

        def attempt(source):
            d = Path(tempfile.mkdtemp(dir=self.tmp))
            shutil.copytree(self.dir, d, dirs_exist_ok=True)
            (d / module).write_text(source)
            return self.program([test_file], d), d

        (rc, out, err), d = attempt(right)
        if rc != 0:
            text = (self.trace(err) if err else out[-600:]).replace(str(d) + '/', '')
            m = re.search(rf'{re.escape(test_file)}", line (\d+)', err)
            if m:
                line = path.read_text().splitlines()[int(m[1]) - 1].strip()
                text = f'{test_file} line {m[1]}: {line}\n{err.strip().splitlines()[-1]}'
            self.stop('Your tests fail on a version that works', error=text,
                      tip='Your test uses a name it does not have. Add it to the import line at the top of the test.' if 'NameError' in err else
                          'This line breaks even with a version that works. It gives back None, or refuses, where your line expects something else.' if 'AssertionError' not in err else
                          'When there is nothing, the answer is None, and None is not equal to False.' if 'False' in text else
                          'That line expects something the rules do not say. Work it out by hand from the rules: what should the answer be?')
        self.item(True, 'Your tests pass on a version that works')
        results = [attempt(source)[0][0] != 0 for _, source, *_ in wrong]
        for (what, _, *more), caught in zip(wrong, results):
            tip = more[0] if more else 'This broken version passed all your tests. Add an assert that it would get wrong.'
            if not any(results) and re.search(r'^\s*assert ', path.read_text(), re.M) and not re.search(r'^\s*def ', path.read_text(), re.M):
                tip = 'All of the broken versions passed your tests. The examples you chose are ones that even a careless program gets right. Look for the awkward ones in the rules.'
            elif not any(results):
                tip = ('None of the broken versions was caught, so maybe nothing is being tested. Does every test line start with assert? '
                       'If your tests are inside a function, does something call it?')
            self.item(caught, f'They catch a version that {what}', tip=None if caught else tip)

    def tests(self, file, needs=True):
        """The learner's own tests, run on their own code."""
        if not needs and not (self.dir / file).exists():
            return
        self.need(file)
        rc, out, err = self.program([file])
        self.item(rc == 0, f'python3 {file}', error=None if rc == 0 else self.trace(err) or f'Still running after {LIMIT} seconds.',
                  tip='Your test and your code disagree. If you changed that rule on purpose, change the test to say the new one. '
                      'If not, the code is wrong.' if 'AssertionError' in err else None)

    def go_tests(self, test_file, right, wrong):
        """Like learner_tests: right and wrong are whole main.go texts."""
        text = self.need(test_file).read_text()
        if not re.search(r'^func Test[A-Z_]\w*\(\w+ \*testing\.T\)', text, re.M):
            self.stop(f'{test_file} has no test in it yet', tip='Go only runs functions that look like func TestOnNow(t *testing.T), with a capital letter after Test.')

        def attempt(i, source):
            d = self.tmp / f'try{i}'
            d.mkdir()
            for f in ('go.mod', test_file):
                shutil.copy(self.dir / f, d)
            (d / 'main.go').write_text(source)
            return self.go_tool(['test', '-count=1', '-timeout', '10s', '.'], d)
        first = attempt(0, right)
        if first.returncode:
            out = first.stdout + first.stderr
            if '--- FAIL' in out:
                lines = [l.strip() for l in out.splitlines() if re.match(r'\s+[\w.]+_test\.go:\d+:', l)]
                self.stop('Your tests fail on a version that works', error='\n'.join(lines[:4]) or out[:600],
                          tip='Work that line out by hand from the rules: what should the answer be?')
            self.stop('Your tests do not compile yet', **self.go_error(out))
        self.item(True, 'Your tests pass on a version that works')
        with ThreadPoolExecutor(4) as pool:
            results = [p.returncode != 0 for p in pool.map(lambda a: attempt(*a), [(i, s) for i, (_, s) in enumerate(wrong, 1)])]
        for (what, _), caught in zip(wrong, results):
            self.item(caught, f'They catch a version that {what}',
                      tip=None if caught else 'This broken version passed all your tests. Add a case that it would get wrong.' if any(results) else
                      'None of the broken versions was caught. Does your test call t.Error or t.Errorf when something is wrong?')

    # Git, in the learner's real folder, only reading

    def committed(self, file):
        """Is file in a commit, and is the file on disk the same? Returns the commits, newest first."""
        done = [l for l in self.git('log', '--format=%h %s', '--', file).splitlines() if l]
        if self.item(done, f'{file} is in a commit', got=done[0] if done else None,
                     tip="Nothing is committed yet. git add chooses the files, git commit takes the snapshot. Run both in this unit's folder."):
            self.item(not self.git('status', '--porcelain', '--', file), f'{file} on disk is the same as in the last commit',
                      tip=f'{file} has changed since the snapshot. git diff shows how. Undo the change, or commit again to keep it.')
        return done

    def changed(self, file):
        """There is a commit with a working version and then one whose code is different, not only its comments."""
        done = self.committed(file)
        if not done:
            return
        if not self.item(len(done) > 1, 'Your change is its own commit', got='\n'.join(done[:4]),
                         tip=f'There is one commit for {file} so far. Make a change, then commit it with a message that says what is different. If your change is already in there, make one more small one.'):
            return

        def code(at):
            text = self.git('show', f'{at.split()[0]}:./{file}')
            if file.endswith('.py'):
                with contextlib.suppress(SyntaxError):
                    return ast.dump(ast.parse(text))
            if file.endswith('.go'):
                text = subprocess.run(['gofmt'], input=text, capture_output=True, text=True).stdout or text
            return re.sub(r'//.*|\s+', '', text)
        self.item(code(done[0]) != code(done[-1]), 'The program does something new',
                  tip='Only comments or spacing differ from your first commit. Change what the program does.')

    def git(self, *args):
        p = subprocess.run(['git', *args], cwd=self.real, capture_output=True, text=True)
        return p.stdout.strip() if p.returncode == 0 else ''


def main(unit, step, mine):
    sys.path.insert(0, unit)
    spec = importlib.util.spec_from_file_location('course_checks', Path(unit) / 'checks.py')
    checks = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(checks)
    sys.path.remove(unit)
    t = Checks(unit, mine)
    try:
        getattr(checks, 'step_' + step.split('-')[0])(t)
    except Stop:
        pass
    except BaseException:
        shutil.rmtree(t.tmp, ignore_errors=True)
        raise
    t.finish()


if __name__ == '__main__':
    main(*sys.argv[1:4])
