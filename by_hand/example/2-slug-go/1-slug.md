title: Functions say their types
kind: code
file: main.go
time: 40 min

You know this problem from the unit before, so all that is new is the language. `words` is written for you in `main.go`. Read it beside yours:

- After each name comes its type. After the brackets comes the type of what is returned.
- `[]string` is a list of text. Go calls it a slice.
- `:=` makes a new variable, and `=` changes one that exists.
- A block starts with `{` and ends with `}`. There is no colon.

Now write `slug`, with the same rules as before: words joined with dashes, at most `limit` characters, whole words only, and a first word that is too long gets cut.

A loop over a slice looks like this. `range` gives the position and the item, and `_` throws the position away:

```go sketch
for _, word := range words(title) {
```

Try it with `go run . One Two Three`.

=== question
In Python, `name or word[:limit]` chose between two texts. Go has nothing like it. What do you write instead?

=== hint
Build `longer` first: start with `longer := word`, and if `name` is not empty, change it to `name + "-" + word`. If `len(longer) > limit`, there are two cases: `name` is empty, or it is not.

=== docs
[For and range](https://go.dev/tour/moretypes/16), [if](https://go.dev/tour/flowcontrol/5)

=== answer
```go
func slug(title string, limit int) string {
	name := ""
	for _, word := range words(title) {
		longer := word
		if name != "" {
			longer = name + "-" + word
		}
		if len(longer) > limit {
			if name == "" {
				return word[:limit]
			}
			return name
		}
		name = longer
	}
	return name
}
```

`len` counts bytes in Go, and `é` is two of them. For names in plain letters that makes no difference.
