# (step, words the learner must see, file, text in the solution, what a learner may write instead)
MISTAKES = [
    (2, "Capital letters are still there", "slug.py", "title.lower()", "title"),
    (2, "The marks are still there", "slug.py", 'c if c.isalnum() else " "', "c"),
    (2, "Words that had a mark between them", "slug.py", 'else " "', 'else ""'),
    (2, "empty words", "slug.py", "clean.split()", 'clean.split(" ")'),
    (2, "one text, not a list", "slug.py", "clean.split()", "clean"),
    (3, "exactly as long as the limit", "slug.py", "> limit", ">= limit"),
    (3, "longer than the limit", "slug.py", "if len(longer) > limit:", "if False:"),
    (3, "rule 4", "slug.py", "name or word[:limit]", "name"),
    (3, "starts with a dash", "slug.py", 'name + "-" + word if name else word', 'name + "-" + word'),
    (4, "name of the program", "slug.py", "sys.argv[1:]", "sys.argv"),
    (4, "says how to use it", "slug.py", 'sys.exit("usage: python3 slug.py TITLE")', "sys.exit()"),
    (5, "They catch a version that drops a word that fits exactly", "test_slug.py", ', 7) == "one-two"', ', 8) == "one-two"'),
    (5, "They catch a version that leaves capital letters in", "test_slug.py", "Week THREE", "week three"),
]
