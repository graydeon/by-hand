from pathlib import Path

RIGHT = (Path(__file__).parent / "course-test/solution/main.go").read_text()


def step_1(t):
    t.go_build("main.go")
    tips = [(lambda g: g == "one", "one-two is exactly as long as the limit, so it fits."),
            (lambda g: g.startswith("-"), "It starts with a dash. The first word needs none in front."),
            (lambda g: g == "", "Nothing came back. Look at the rule about a first word that is too long.")]
    t.go_calls([(f'slug("{title}", {limit})', f'slug("{title}", {limit})', want, tips) for title, limit, want in
                (("one two three", 40, "one-two-three"), ("one two three", 9, "one-two"), ("one two three", 7, "one-two"),
                 ("extraordinary", 5, "extra"))], needs=[(r"func slug\(", "slug")])
    t.go_run(["One", "Two"], lambda o: o.strip() == "one-two", "one-two")


def step_2(t):
    t.go_tests("slug_test.go", RIGHT, [
        ("drops a word that fits exactly", RIGHT.replace("len(longer) > limit", "len(longer) >= limit")),
        ("gives nothing when the first word is too long", RIGHT.replace("return word[:limit]", 'return ""'))])
