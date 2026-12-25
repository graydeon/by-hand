title: Join them, but not too long
kind: code
file: slug.py
time: 35 min
sofar: words gives you a clean list.

Now `slug`. It gets a title and a limit, and gives back the name. The rules:

1. The words, joined with dashes.
2. Never longer than `limit` characters. The dashes count.
3. Whole words only. Stop at the first word that does not fit.
4. If even the first word is too long, cut that word at the limit.

```text
slug("one two three", 40)   ->  "one-two-three"
slug("one two three", 9)    ->  "one-two"
slug("one two three", 7)    ->  "one-two"
slug("extraordinary", 5)    ->  "extra"
slug("?!", 40)              ->  ""
```

The third line is the one to watch: `one-two` is exactly 7 long.

=== question
Before you add a word, how can you find out how long the name would be with it?

=== hint
Keep the name so far in a variable that starts empty. In the loop, make the longer name in a second variable, and look at its length. Only if it fits does it become the name so far. If not, leave the loop.

After the loop, rule 4 is the case where the name is still empty although there was a word.

=== docs
[break](https://docs.python.org/3/tutorial/controlflow.html#break-and-continue-statements), and [slices of text](https://docs.python.org/3/tutorial/introduction.html#text) for rule 4

=== answer
```python
def slug(title, limit=40):
    """A file name for a title: whole words, at most limit characters."""
    name = ""
    for word in words(title):
        longer = name + "-" + word if name else word
        if len(longer) > limit:
            return name or word[:limit]
        name = longer
    return name
```

`name or word[:limit]` gives the name so far, or the cut word if there is no name yet.
