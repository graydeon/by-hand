title: Cut the title into words
kind: code
file: slug.py
time: 25 min
sofar: You have a list of steps.

`slug.py` is waiting in your folder with empty functions. Fill in `words`. It gets a title and gives back a list of words in small letters:

```text
"Notes: Week 3 (draft)"   ->  ["notes", "week", "3", "draft"]
"  two   spaces "         ->  ["two", "spaces"]
```

Letters and digits belong to a word. Anything else separates words.

Two things that help:

- You can walk through text one character at a time: `for c in title:`
- `"7".isalnum()` is `True`, and `"!".isalnum()` is `False`.

To see what you get, add a line at the bottom for now, and run `python3 slug.py`:

```python sketch
print(words("Notes: Week 3 (draft)"))
```

=== question
`split()` cuts text at spaces. What could you do to the other marks first, so that `split()` can do the cutting?

=== hint
Build a new text. For each character of the title, add the character itself if it is a letter or a digit, and a space if not. Then split the new text.

=== docs
[str.isalnum](https://docs.python.org/3/library/stdtypes.html#str.isalnum), [str.split](https://docs.python.org/3/library/stdtypes.html#str.split)

=== answer
```python
def words(title):
    """The words of a title, in small letters."""
    clean = ""
    for c in title.lower():
        clean += c if c.isalnum() else " "
    return clean.split()
```

`split()` with nothing in the brackets treats any run of spaces as one cut, so no empty words come out.
