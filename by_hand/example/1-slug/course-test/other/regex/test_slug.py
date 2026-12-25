"""Tests for slug.py. Run: python3 test_slug.py"""
from slug import slug

assert slug("one two three") == "one-two-three"
assert slug("one two three", 9) == "one-two"
assert slug("one two three", 7) == "one-two"
assert slug("extraordinary", 5) == "extra"
assert slug("Week THREE") == "week-three"

print("all good")
