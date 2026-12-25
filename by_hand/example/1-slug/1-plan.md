title: From a request to a list of steps
kind: write
time: 10 min

A coding agent wrote a note-taking tool. When you give it a title, it makes up the name of the file. You are going to write that part yourself.

The request: **"Name the file after the title."**

```text
Notes: Week 3 (draft)     ->  notes-week-3-draft
```

A file name should not have spaces or odd marks in it, and it should not be endlessly long.

A request says what you want to see. Code needs the small jobs in between. Start at the end and walk backwards: what do I need in my hand to print that? Where does that come from?

Write the steps in plain words, one per line, in the order the program will do them. Not code yet. This list is for you: nothing marks it.

=== good
1. Take the title.
2. Make every letter small.
3. Cut it into words, wherever there is something that is not a letter or a digit.
4. Join the words with dashes, and stop before it gets too long.
5. Print it.

The program will have one function for steps 2 and 3, and one for step 4. A step is the right size when you can say what goes in and what comes out.

=== ask
Which of these did your list not have?
