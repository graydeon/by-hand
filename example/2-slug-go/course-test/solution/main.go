package main

import (
	"fmt"
	"os"
	"strings"
	"unicode"
)

// words cuts a title into words, in small letters.
func words(title string) []string {
	return strings.FieldsFunc(strings.ToLower(title), func(c rune) bool {
		return !unicode.IsLetter(c) && !unicode.IsDigit(c)
	})
}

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

func main() {
	fmt.Println(slug(strings.Join(os.Args[1:], " "), 40))
}
