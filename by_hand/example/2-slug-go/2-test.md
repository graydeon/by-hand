title: Tests in Go
kind: code
file: slug_test.go
time: 20 min
sofar: slug works in Go.

Go has no `assert`. A test is a function that calls `t.Errorf` when something is wrong. Make a file `slug_test.go`:

```go sketch
package main

import "testing"

func TestSlug(t *testing.T) {
	if got := slug("one two three", 40); got != "one-two-three" {
		t.Errorf("got %q", got)
	}
}
```

Run it with `go test`. Then add cases until these would be caught: a version that drops a word that fits exactly, and one that gives nothing when the first word is too long.

=== question
Which two of your Python tests caught these?

=== hint
Copy the `if` with its three lines, and change the title, the limit and the answer.

=== docs
[Package testing](https://pkg.go.dev/testing)

=== answer
```go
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
```

This is how Go programmers usually write it: a table of cases and one loop. Three separate `if`s are fine too.
