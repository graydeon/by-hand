MISTAKES = [
    (1, "exactly as long as the limit", "main.go", "> limit", ">= limit"),
    (1, "rule about a first word", "main.go", "return word[:limit]", 'return ""'),
    (1, "write = to change", "main.go", 'longer = name + "-"', 'longer := name + "-"'),
    (2, "They catch a version that drops a word that fits exactly", "slug_test.go", '{"one two three", 7, "one-two"}', '{"one two three", 8, "one-two"}'),
]
