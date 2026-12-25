title: Tests that catch a mistake
kind: code
file: test_slug.py
time: 20 min
sofar: slug.py works from the terminal.

An agent that changes `slug.py` next month will not know rule 3. A test will.

`test_slug.py` has one line that starts with `assert`. It says what should be true, and stops with an error if it is not. Run it: `python3 test_slug.py`.

That one test passes on many broken versions. Add more until each of these would be caught:

- one that cuts in the middle of a word
- one that drops a word that fits exactly
- one that gives nothing when the first word is too long
- one that leaves capital letters in

The check runs your tests on broken versions like those. A good example is one that a careless program gets wrong.

=== question
Take "one two three". Which limit would show the difference between "at most" and "less than"?

=== hint
Each new line has the shape of the one that is there, with a small limit such as 5, 7 or 9. Work out the answer by hand from the rules, not by running your code.

=== docs
[assert](https://docs.python.org/3/reference/simple_stmts.html#the-assert-statement)

=== answer
```python
assert slug("one two three", 9) == "one-two"
assert slug("one two three", 7) == "one-two"
assert slug("extraordinary", 5) == "extra"
assert slug("Week THREE") == "week-three"
```
