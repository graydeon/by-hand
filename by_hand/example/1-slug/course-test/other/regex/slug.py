import re
import sys


def words(title):
    return re.findall(r"[^\W_]+", title.lower())


def slug(title, limit=40):
    parts = words(title)
    if parts and len(parts[0]) > limit:
        return parts[0][:limit]
    while len("-".join(parts)) > limit:
        parts.pop()
    return "-".join(parts)


if __name__ == "__main__":
    title = " ".join(sys.argv[1:])
    if not title:
        print("usage: python3 slug.py TITLE", file=sys.stderr)
        sys.exit(2)
    print(slug(title))
