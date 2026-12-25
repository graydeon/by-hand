title: Make it a program
kind: code
file: slug.py
time: 20 min
sofar: Both functions work.

So far only Python can use your functions. Make this work in a terminal:

```bash
python3 slug.py Notes: Week 3 draft
```

It should print `notes-week-3-draft`, and nothing else.

What someone types after the file name arrives in a list, `sys.argv`. The first item is the name of the program itself.

If there is no title, end with a message that says how to use it. `sys.exit("some text")` prints the text as an error and tells the terminal that it went wrong.

Put all this at the bottom, under `if __name__ == "__main__":`, in place of `pass`. That part runs when you start the file, and not when another file imports it.

=== question
Print `sys.argv` for the command above. Which part of that list is the title, and how do you turn it into one text?

=== hint
`sys.argv[1:]` is everything but the first item. `" ".join(...)` makes one text of a list.

=== docs
[sys.argv](https://docs.python.org/3/library/sys.html#sys.argv), [sys.exit](https://docs.python.org/3/library/sys.html#sys.exit)

=== answer
```python
if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage: python3 slug.py TITLE")
    print(slug(" ".join(sys.argv[1:])))
```
