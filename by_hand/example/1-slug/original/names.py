# by-hand example: written by a coding agent for this course.
import re
import unicodedata


def slug(title, limit=40):
    text = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    if len(text) <= limit:
        return text
    return text[:limit].rsplit("-", 1)[0]
