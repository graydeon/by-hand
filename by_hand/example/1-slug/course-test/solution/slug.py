"""A file name from a title.

python3 slug.py Notes: Week 3 draft
"""
import sys


def words(title):
    """The words of a title, in small letters."""
    clean = ""
    for c in title.lower():
        clean += c if c.isalnum() else " "
    return clean.split()


def slug(title, limit=40):
    """A file name for a title: whole words, at most limit characters."""
    name = ""
    for word in words(title):
        longer = name + "-" + word if name else word
        if len(longer) > limit:
            return name or word[:limit]
        name = longer
    return name


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage: python3 slug.py TITLE")
    print(slug(" ".join(sys.argv[1:])))
