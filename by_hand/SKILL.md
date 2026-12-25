---
name: by-hand
description: Build a hands-on course unit from a project, so that its owner can rewrite a small piece of agent-written code by hand, with lessons, automated checks and a comparison at the end. Use when somebody wants to learn, understand or practise the code their agents wrote, or asks for a by-hand unit or course.
---

# How to build a unit

You are building a unit of "Build It By Hand". The learner uses coding agents, and wants to be able to write, read and judge this kind of code without one. They will rebuild a small piece of their own project, by hand, in steps, with checks that say what is wrong. Then they compare their version with the one in the project.

## Where things are

Run `by-hand path`. It prints:

- **units**: the folder with the learner's units. It is outside the project, so your client may ask before you write there.
- **new unit**: the folder to make for this one, with a short name of your choice at the end.
- **example**: a folder with two finished units. Paths such as `1-slug` below are in it.
- **checklib**: the file with everything a check can use.

**The project** is the one you were given, or the one you were started in. If that is neither, ask which.

## Rules

- Only read the project. Do not change anything in it, and do not run it if that could touch real data, accounts or the network.
- Write only inside the new unit's folder. The program, `checklib.py` and the example stay as they are.
- You build the course, and the learner takes it. Do not write in their `work` folder, and do not run `by-hand check`, which counts as their try. `by-hand record` shows how far they are.
- Never copy secrets, names, addresses, messages or other real data into the unit. Make up sample data.
- Do not show the learner the code you picked or the solution, in this conversation or in a summary at the end. They are about to write it themselves. Say what it does, not how.

## 1. Choose

Read enough of the project to know what it does. Look for a piece that:

- somebody who uses the project would recognize, because they see its result
- is 10 to 60 lines in the project, and makes sense without the rest
- can be written with the standard library alone, and gives the same answer every time once clocks, files and network are passed in as plain values
- has a decision in it: a rule, an edge case, a calculation. Not configuration, glue, layout or a call to a library

Prefer code an agent wrote, if the history shows it. A bug or an odd choice in the original is a gift: it makes the best note at the end.

If the learner did not name a piece, offer three, one line each: what it does, the language, how long the unit would take. Also ask how well they know the language. Ask this once, in one message, and wait. If nobody can answer, take the first and assume they know the basics of the language.

## 2. Plan the steps

Read `1-slug` in the example folder completely, every file, and the top of `checklib.py`. `2-slug-go` shows Go. Then plan 4 to 8 steps of 10 to 60 minutes:

1. `kind: write`: from the request to a list of steps, in plain words. Start from what the user of the project sees.
2. Several `kind: code`: one function or one idea each. Every step ends with something that runs.
3. A `kind: code` step where the learner writes tests, checked against broken versions.
4. `kind: compare`: their version beside the project's, with 2 to 4 notes.

Use the language of the project. If the logic is what matters and the learner knows another language better, offer that.

## 3. Write the lessons

- Second person, plain words, short sentences. At most 280 words in each part. No em dashes, no praise, no jokes at the learner's expense.
- Give the rules completely, with examples of input and output. The checks may only test what the lesson says.
- Teach a new piece of syntax with a tiny example about something else. Never show the line they have to write, except in `answer`.
- The help goes from little to much: `question` makes them look at the right place, `hint` describes the way in words, `docs` links the official documentation, `answer` has the code and a sentence on why.
- `sofar:` says in one line what they have at that point.

### The format

A unit is a folder:

| File | What |
|---|---|
| `1-plan.md`, `2-name.md`, ... | Steps, numbered from 1. |
| `start/` | What the learner starts with. Empty functions or sample data. If there is nothing, put an empty `.keep` in it. The check of every code step must fail on these files, and so must a Python or Go test file when it is run by itself. |
| `checks.py` | `def step_2(t):` checks step 2. One for each `kind: code`. |
| `original/` | The project's code for this piece. Cut whole parts that are not needed, and change nothing else. An extra inside a function stays, and a note can say what it is. If the project has a licence notice for this code, keep it. A comment at the top says where it is from: `From my-app/src/when.js at commit 1a2b3c4`, or `copied 2026-01-31` if the project has no commits. |
| `course-test/solution/` | Files that pass every step. |
| `course-test/other/<name>/` | At least one more correct solution, written differently. |
| `course-test/mistakes.py` | A list called `MISTAKES`: likely mistakes, and the words the learner should get for each. Section 5 has the form. |
| `course-test/do-N.sh` | Only if needed: shell commands to run before the check of step N, such as a commit. |
| `unit.txt` | Write this last, when everything else passes the test in section 5. The unit appears on the learner's page once it is there. All five of these lines: `title:`, `tool:` (the project's name), `lang:` (as people write it, `Python`), `time:` (such as `2 hours, in 6 steps`), `about:`. |

A step is `key: value` lines, a blank line, the text, then parts that start with `===`:

- All steps: `title`, `kind`, `time`. Code steps: `file`, the file they write in. Compare steps: `lang` (`python`, `go` and `js` get colours, and others are shown plain), `mine` (their file), `theirs` (a file in `original/`).
- `kind: code` has `=== question`, `=== hint`, `=== docs`, `=== answer`, in that order.
- `kind: write` has `=== good`, a good answer, and `=== ask`, one question about the difference.
- `kind: compare` has `=== note TEXT` parts. TEXT is copied from a line in `original/`, and the note appears at the first line that contains it.

The page understands paragraphs, `- ` and `1. ` lists, `## ` headings, `code`, **bold**, links and code fences. No tables, no nested lists.

A test puts the answers into the learner's files one after another, so the fences in `=== answer` matter:

- `python` and `go`: whole functions or whole blocks. They replace the ones with the same name, and new ones are added. In Go, the usual one-word packages such as `strings` and `slices` are imported by themselves. If the answer needs another one, put `import "path/filepath"` at its top.
- Any other language: the whole file each time, as it is after that step. What later steps add is still empty in it.
- Asserts at the left edge of a Python test: only the new lines. They go in above the first `print(` in the file, so end the test file in `start/` with `print("all good")`.
- For another file than the step's, name it: ` ```python test_when.py `.
- A fence in the answer that is not meant for a file is marked `sketch`: ` ```python sketch `.

## 4. Write the checks

- Python: `t.load`, `t.call`, `t.raises`, `t.run`, `t.learner_tests`. Go: `t.go_build`, `t.go_calls`, `t.go_run`, `t.go_tests`. Read the ones you use in `checklib.py`, not only the list at the top.
- A whole Python `checks.py`. Functions go by name, as text, and the arguments follow. Without a tip, common mistakes such as a missing `return` get a message by themselves. `t.raises` takes only `ValueError`, so have the lesson ask for that one.

```python
from pathlib import Path

RIGHT = (Path(__file__).parent / "course-test/solution/sizes.py").read_text()


def step_2(t):
    t.load("sizes.py")
    t.call("parse", "2 kb", want=2048, tips=[(lambda got: got == 2, "How many bytes are in a kb?")])
    t.raises("parse", "kb")


def step_3(t):
    # pairs in a list: what is wrong with the version, and its whole source
    # replace a text long enough to hit only the line you mean: "int(" alone would also break "print("
    t.learner_tests("test_sizes.py", "sizes.py", RIGHT, [("does not round down", RIGHT.replace("return int(", "return ("))])
```

- The learner's test file is run as `python3 test_sizes.py`, without pytest, so use plain `assert` lines. A `def test_...` that nothing calls tests nothing.
- Every other language: `t.command`. To check a function, add a small script with `files=` that calls it and prints the result, and compare what it printed. For tests the learner writes, run their test file against broken versions of the solution: it must pass on the right one and fail on each broken one. One item per case, so that the learner sees which one failed.
- For example, in JavaScript. The script keeps the learner's own `console.log` lines out of the result, and `inspect` shows `NaN` and `undefined` as they are, where JSON would turn them into something else:

```python
RIGHT = (Path(__file__).parent / "course-test/solution/sizes.js").read_text()
CALL = """const log = console.log;
console.log = () => {};
const got = require("./sizes.js").%s;
log(require("node:util").inspect(got));
"""


def case(t, call, want, tips=()):
    t.command(["node", "zz.js"], lambda out: out.strip() == want, want, label=call, files={"zz.js": CALL % call}, tips=tips)


def step_2(t):
    t.need("sizes.js")
    case(t, 'parse("1.5 mb")', "1572864", [(lambda out: "undefined" in out, "It gave nothing back. Use return.")])


def step_3(t):
    t.need("test_sizes.js")
    always = lambda out: True
    # files= replaces the learner's file for every later command too, so their own version goes first
    if not (t.command(["node", "test_sizes.js"], always, None, label="They pass on your sizes.js")
            and t.command(["node", "test_sizes.js"], always, None, label="They pass on a version that is right", files={"sizes.js": RIGHT})):
        return  # tests that always fail would seem to catch everything
    t.command(["node", "test_sizes.js"], always, None, label="They catch a version that does not round down", code=1,
              files={"sizes.js": RIGHT.replace("Math.floor", "")}, tips=[(always, "Which size is not a whole number of bytes?")])
```

- In `t.command`, `code=1` means that the command has to fail, with any exit code. Tips see what it printed and its errors. It is stopped after a minute, and then the checks of that step end.
- The learner sees the tip of the first item that fails, and only the names of later ones. So put simple cases first, and put each tip on the case where that mistake shows first.
- Accept every solution that follows the rules in the lesson. Do not check style, names inside functions or the exact wording of messages, unless the lesson asked for it.
- The tips are the best part. For every mistake a learner is likely to make, find the wrong result it gives, and say what to look at. Never put the solution in a tip.
- No network, no installing, no real time.

## 5. Test

Run `by-hand test N` with the number of the unit, until everything passes. It works without `unit.txt`. It tries the starting files, the solutions, the answers on the page and every mistake. A mistake is five things: the step, words from the tip, the file, text in the solution, and what the learner might write instead. For example:

```python
MISTAKES = [
    (2, "How many bytes", "sizes.py", "* 1024", ""),
    (3, "does not round down", "test_sizes.py", 'assert parse("1.7 b") == 1', ""),
]
```

The change is made in the finished solution, which has the code of the later steps in it too. The words have to be in the first item that fails. Have at least two for every code step. If a check is wrong, fix the check. Do not remove a mistake to make the test pass.

Then read every step once more as the learner, from the first line. Is each word they need explained before they need it? Could they finish step 2 with only what steps 1 and 2 say?

## 6. Finish

Write `unit.txt`, and run `by-hand test N` once more, which now checks that file too. Then tell the learner, in a few lines: the title, what they will write, the number of steps and hours, and that they open it by running `by-hand` in a terminal. Say what you could not test. Do not describe the solution.
