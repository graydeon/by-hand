# by-hand

Your coding agents write your code. by-hand turns pieces of it into a course, so that you can rebuild them by hand and still read, judge and write that code yourself.

You point it at your own project. Your agent picks a small piece it wrote, and builds lessons and checks around it. Then you write that piece in your own editor. The checks run your code and say in plain words what is wrong. When you are stuck there are four steps of help, and an advisor that can read your files but has no tool to edit them. At the end you see your version beside the one in your project, and decide which parts you want.

## Quickstart

You need Linux, macOS or WSL, Python 3.10 or newer, Git, and a coding agent. [Claude Code](https://code.claude.com/docs) works as is, and `BY_HAND_AGENT` sets another one. There are no packages to install.

```bash
git clone https://github.com/graydeon/by-hand.git
cd by-hand
./by-hand new ~/path/to/your-project
```

Your agent reads the project, suggests three pieces, and builds a unit from the one you pick. That takes it a while. You can also say what you want: `./by-hand new ~/path/to/your-project "how it retries"`.

Then start:

```bash
./by-hand
```

Your browser opens the first step at `http://127.0.0.1:8497/`. Ctrl-C in the terminal stops it, and your work is saved as you go. To look around before you build anything, run `./by-hand` right away: it shows a short example, one unit in Python and the same thing in Go.

```bash
./by-hand check      # run the checks in the terminal
./by-hand advisor    # ask the advisor about the step you are on
./by-hand record     # what you finished alone, with a hint, or with the answer
```

| Setting | What |
|---|---|
| `BY_HAND_AGENT` | Command that starts the agent for `new`. The request is added as its last argument. Default: `claude`. |
| `BY_HAND_EDITOR` | Command for the Open button, such as `code`. It must open its own window. Default: what your desktop opens the file with. |
| `BY_HAND_WORK` | Folder for your code. Default: `work/` in this one. |
| `BY_HAND_UNITS` | Folder for your units. Default: `units/` in this one. |
| `BY_HAND_PORT` | Port of the page. Default: 8497. |

## The skill

`skills/by-hand/SKILL.md` teaches an agent how to choose a piece of code, cut it into steps, and write lessons and checks that hold up. `by-hand new` uses it. Install it to ask for a unit from inside any project:

```bash
ln -s "$PWD/skills/by-hand" ~/.claude/skills/by-hand
```

Then tell Claude Code "build me a by-hand unit from this project". For an agent that reads skills from another folder, link it there. For one that has no skills, tell it to read the file.

## Your code stays yours

`units/` holds excerpts of your project and `work/` holds what you write. This repository ignores both, so they are not committed when you change by-hand itself. by-hand sends nothing anywhere. Your agent and the advisor send what they read to the service you use them with, as always.

The checks run your code as you, with no sandbox. The page listens on this machine only.

## The advisor

`by-hand advisor` starts Claude Code in your folder for the unit, with the current step and the rules in `advisor.md`: one question at a time, never the solution. It is started with only the Read, Grep and Glob tools and without MCP servers, so it cannot edit your files or run commands. It is optional.

## Languages

Checks for Python and Go come with explanations of common errors, and units in Go need Go 1.22 or newer. Every other language works through its own command, such as `node`, and the agent writes the explanations for it.

## Write or change a unit yourself

A unit is a folder of plain text and one Python file. This makes a small one:

```bash
mkdir -p units/1-name/start units/1-name/original units/1-name/course-test/solution

cat > units/1-name/unit.txt <<'END'
title: Names for web addresses
tool: my-site/slug.py
lang: Python
time: 30 min, in 1 step
about: Turn a title into something that fits in a URL.
END

cat > units/1-name/1-slug.md <<'END'
title: Lower case and dashes
kind: code
file: slug.py
time: 30 min

Make `slug.py` with a function `slug`. It gets a title and returns it in lower case, with dashes for spaces:

`slug("Hello Big World")` gives `"hello-big-world"`.

=== question
What should two spaces in a row become?

=== hint
`split()` with nothing in the brackets treats any run of spaces as one cut.

=== docs
[str.join](https://docs.python.org/3/library/stdtypes.html#str.join)

=== answer
```python
def slug(title):
    return "-".join(title.lower().split())
```
END

cat > units/1-name/checks.py <<'END'
def step_1(t):
    t.load("slug.py")
    tips = [(lambda got: "--" in got, "Two spaces became two dashes.")]
    t.call("slug", "Hello Big World", want="hello-big-world", tips=tips)
    t.call("slug", "two  spaces", want="two-spaces", tips=tips)
END

cat > units/1-name/course-test/solution/slug.py <<'END'
def slug(title):
    return "-".join(title.lower().split())
END

cat > units/1-name/course-test/mistakes.py <<'END'
# (step, words the learner must see, file, text in the solution, what a learner may write instead)
MISTAKES = [
    (1, "Two spaces became two dashes", "slug.py", ".split()", '.split(" ")'),
]
END

./test_course.py 1
```

The unit shows up on the page by itself. `skills/by-hand/SKILL.md` describes every part of the format, and `example/1-slug` uses all of them.

## Where things are

| Where | What |
|---|---|
| `units/<unit>/` | Your units: lessons, checks, and the piece of your project they are about. |
| `work/<unit>/` | Your code, in a Git repository of its own. "Start over" moves old files to `before/`. |
| `work/<unit>/notes.txt` | What you wrote on the page. |
| `work/progress.txt` | One line per event. Everything the page shows is worked out from it. |
| `example/` | The example, shown until you have a unit of your own. |
| `skills/by-hand/` | The skill for building units. |
| `by-hand`, `page.html` | The program and its page. |
| `checklib.py` | Runs a step's checks on a copy of your folder. |

## Tests

```bash
./test_course.py      # the example, your units, and the program; needs Go
./test_course.py 3    # only your unit 3
```

For every unit, the starting files must fail, all solutions and the answers on the page must pass, and each likely mistake must get a message that helps. The tests also run the test files that come with a unit, and `gofmt` and `go vet` on Go solutions. CI runs all of it on Python 3.10 with Go 1.22, and on Python 3.14 with Go 1.27.

## License

MIT, see [LICENSE](LICENSE).
