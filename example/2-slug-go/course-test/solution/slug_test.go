package main

import "testing"

func TestSlug(t *testing.T) {
	cases := []struct {
		title string
		limit int
		want  string
	}{
		{"one two three", 40, "one-two-three"},
		{"one two three", 7, "one-two"},
		{"extraordinary", 5, "extra"},
	}
	for _, c := range cases {
		if got := slug(c.title, c.limit); got != c.want {
			t.Errorf("slug(%q, %d) = %q, want %q", c.title, c.limit, got, c.want)
		}
	}
}
