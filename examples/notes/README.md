# Notes

![Notes](../../docs/images/notes.png)

A desktop app in one file: a list with search and two orders, an editor, pinned notes, a question before deleting, a dark mode.
Everything is kept in one file that survives a crash in the middle of writing ([std/store](../../docs/LANGUAGE.md)).

```
fang run examples/notes/main.fang            # keeps its notes in the folder for such things, or in the file you name
fang build --release examples/notes/main.fang -o notes
fang build --release --target windows-x64 examples/notes/main.fang -o notes.exe
fang test examples/notes/main.fang           # presses its buttons without a window
```

The page is one function, `page`: it says what is there, and gets as an answer what was done ([std/ui](../../docs/LANGUAGE.md#stdui)). While nobody
touches it, it uses no processor time.
