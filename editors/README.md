# Editor support

**VS Code** (and Cursor, VSCodium): copy or link the folder into the editor's extensions, then restart it:

    ln -s "$PWD/editors/vscode" ~/.vscode/extensions/fang

It colours the code, shows errors when you open or save a file, formats, and adds "Fang: Run this file" and
"Fang: Test this file". If `fang` is not on your PATH, set `fang.path` in the settings.

**Other editors**: `fang check --json FILE` prints one JSON object per error with `at` as `file:line:column`,
and `fang fmt FILE` formats in place.
