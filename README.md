# by-hand

Your coding agents write your code. by-hand turns pieces of it into a course, so that you can rebuild them by hand and still read, judge and write that code yourself.

Your agent picks a small piece it wrote in your own project, and builds lessons and checks around it. Then you write that piece in your own editor. The checks run your code and say in plain words what is wrong. When you are stuck there are four steps of help, and an advisor that can read your files but has no tool to edit them. At the end you see your version beside the one in your project, and decide which parts you want.

## Quickstart

You need Linux, macOS or WSL, Python 3.10 or newer, Git, and a coding agent that can run commands. Install it with [uv](https://docs.astral.sh/uv/) or [pipx](https://pipx.pypa.io/):

```bash
uv tool install git+https://github.com/graydeon/by-hand
by-hand skill install
```

The second command tells your agents how to use it. Then open your agent in one of your projects, and say:

> Build me a by-hand unit from this project.

It suggests three pieces and builds a unit from the one you pick. That takes it a while. You can also name one: "a by-hand unit about how it retries".

When it is done, run this yourself:

```bash
by-hand
```

Your browser opens the first step at `http://127.0.0.1:8497/`. Ctrl-C in the terminal stops it, and your work is saved as you go. Until you have a unit of your own, it shows a short example, one unit in Python and the same thing in Go.

## Commands

For you:

```bash
by-hand              # open the page where you left off
by-hand check        # run the checks in the terminal
by-hand advisor      # ask the advisor about the step you are on
by-hand record       # what you finished alone, with a hint, or with the answer
```

For your agent:

```bash
by-hand skill        # print how to build a unit
by-hand path         # where the units, the next unit and the example are
by-hand test 3       # test unit 3, or all of your finished units without a number
```

`by-hand skill install` looks for Claude Code (`~/.claude`) and for agents that share `~/.agents` or have `~/.codex`. For another agent, name the folder where it keeps skills: `by-hand skill install FOLDER`. For one without skills, tell it to run `by-hand skill` and follow what it prints. What gets installed only points to that command, so the instructions always match the version you have.

To update, run `uv tool upgrade by-hand`. Your units and your code are kept somewhere else, so an update or uninstall does not touch them.

## Where things are

Everything of yours is plain text in `~/.local/share/by-hand/`:

| Where | What |
|---|---|
| `units/<unit>/` | Lessons, checks, and the piece of your project they are about. |
| `work/<unit>/` | Your code. `work/` is one Git repository for all units. "Start over" moves old files to `before/`. |
| `work/<unit>/notes.txt` | What you wrote on the page. |
| `work/progress.txt` | One line per event. Everything the page shows is worked out from it. |

| Setting | What |
|---|---|
| `BY_HAND_HOME` | Another folder for all of that. |
| `BY_HAND_EDITOR` | Command for the Open button, such as `code`. It must open its own window. Default: what your desktop opens the file with. |
| `BY_HAND_PORT` | Port of the page. Default: 8497. |

by-hand sends nothing anywhere. Your agent and the advisor send what they read to the service you use them with, as always. The checks run your code as you, with no sandbox. The page listens on this machine only.

## The advisor

`by-hand advisor` starts [Claude Code](https://code.claude.com/docs) in your folder for the unit, with the current step and the rules in `by_hand/advisor.md`: one question at a time, never the solution. It is started with only the Read, Grep and Glob tools and without MCP servers, so it cannot edit your files or run commands. It is optional.

## Languages

Checks for Python and Go come with explanations of common errors, and units in Go need Go 1.22 or newer. Every other language works through its own command, such as `node`, and the agent writes the explanations for it.

## Units

A unit is a folder of plain text and one Python file, and you can write or change one yourself. `by-hand skill` describes the format, and `by_hand/example/1-slug` uses all of it.

`by-hand test` holds a unit to this: the starting files must fail, all solutions and the answers on the page must pass, and each likely mistake must get a message that helps. It also runs the test files that come with the unit, and `gofmt` and `go vet` on Go solutions.

## Working on by-hand

It is standard library Python, with no dependencies.

```bash
git clone https://github.com/graydeon/by-hand.git
cd by-hand
python3 -m by_hand   # run it from the checkout
./test.py            # test everything; needs Go
```

CI installs the package and tests it on Python 3.10 with Go 1.22, and on Python 3.14 with Go 1.27.

## License

MIT, see [LICENSE](LICENSE).
