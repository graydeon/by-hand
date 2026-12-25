from pathlib import Path

RIGHT = (Path(__file__).parent / "course-test/solution/slug.py").read_text()


def step_2(t):
    t.load("slug.py")
    tips = [(lambda g: isinstance(g, str), "This is one text, not a list of words."),
            (lambda g: "" in g, "There are empty words in the list. split() with nothing in the brackets skips them."),
            (lambda g: any(w != w.lower() for w in g), "Capital letters are still there. lower() gives back a new text with small ones."),
            (lambda g: any(not w.isalnum() for w in g), "The marks are still there. Only letters and digits belong to a word."),
            (lambda g: "weekend" in g or "onetwo" in g, "Words that had a mark between them are now one word. Put a space where the mark was.")]
    t.call("words", "one two", want=["one", "two"], tips=tips)
    t.call("words", "Notes: Week 3 (draft)", want=["notes", "week", "3", "draft"], tips=tips)
    t.call("words", "week-end", want=["week", "end"], tips=tips)
    t.call("words", "  two   spaces ", want=["two", "spaces"], tips=tips)
    t.call("words", "?!", want=[], tips=tips)


def step_3(t):
    t.load("slug.py")

    def tips(limit, want):
        return [(lambda g: g.startswith("-"), "It starts with a dash. The first word needs none in front."),
                (lambda g: len(g) > limit, f"That is {limit + 1} characters or more, longer than the limit."),
                (lambda g: g == "" and want, "Nothing came back. If this is a single long word, see rule 4."),
                (lambda g: g == "one" and limit == 7, "one-two is exactly as long as the limit, so it fits."),
                (lambda g: want.startswith("one") and not set(g.split("-")) <= {"one", "two", "three"}, "A word was cut in two. Whole words only.")]
    for title, limit, want in (("one two three", 40, "one-two-three"), ("one two three", 9, "one-two"), ("one two three", 7, "one-two"),
                               ("extraordinary", 5, "extra"), ("a much longer b", 6, "a-much"), ("?!", 40, "")):
        t.call("slug", title, limit, want=want, tips=tips(limit, want))


def step_4(t):
    t.run(["slug.py", "Notes:", "Week", "3", "draft"], lambda o: o.strip() == "notes-week-3-draft", "notes-week-3-draft",
          tips=[(lambda o: "slug-py" in o, "The name of the program is in there too. It is the first item of sys.argv."),
                (lambda o: o.strip() == "notes", "Only the first word arrived. Join all of them.")])
    code, out, err = t.program(["slug.py"])
    t.item(code and (out + err).strip() and "Traceback" not in err, "python3 slug.py, without a title, says how to use it",
           got=(out + err).strip()[-300:] or "(nothing)", tip="End with sys.exit and a text that says how to use it.")


def step_5(t):
    def but(old, new):
        assert old in RIGHT, old
        return RIGHT.replace(old, new)
    t.learner_tests("test_slug.py", "slug.py", RIGHT, [
        ("cuts in the middle of a word", but("return name or word[:limit]", "return longer[:limit]")),
        ("drops a word that fits exactly", but("len(longer) > limit", "len(longer) >= limit")),
        ("gives nothing when the first word is too long", but("name or word[:limit]", "name")),
        ("leaves capital letters in", but("title.lower()", "title"))])
    t.tests("test_slug.py")
