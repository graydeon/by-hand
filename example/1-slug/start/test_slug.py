"""Tests for slug.py. Run: python3 test_slug.py"""
from slug import slug

assert slug("one two three") == "one-two-three"

print("all good")
