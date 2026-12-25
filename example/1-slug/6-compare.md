title: Yours beside theirs
kind: compare
lang: python
mine: slug.py
theirs: names.py
time: 15 min
sofar: You have a working version with tests.

This is the agent's version. Read the note at each numbered line and decide whether you want that in yours. "Mine stays" is a real answer.

=== note text = unicodedata.normalize
**Only plain letters.** This turns `é` into `e`. It also throws away every letter that has no plain twin, so a title in Japanese becomes an empty name. Yours keeps all letters.

=== note text = re.sub(
**Your loop in one line.** `[^a-z0-9]+` means "one or more characters that are not a to z or 0 to 9". Each such run becomes one dash. Shorter than your loop, if you can read it.

=== note return text[:limit]
**Here is a mistake.** It cuts at the limit, then drops everything after the last dash, because that word may be half a word. But if the cut fell exactly at the end of a word, a whole word is lost. Your test for "one two three" with 7 would catch it. What would you ask an agent to change?
