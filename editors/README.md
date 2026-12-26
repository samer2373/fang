# Editor support

`fang lsp` is a language server: every editor that speaks the Language Server Protocol gets errors while you type, completion,
hover with signatures and comments, the arguments of the call you are writing, go to definition (also into the library), references, renaming
in all programs of the project that share the name, an outline and formatting. There is nothing to install besides `fang`.
A file that is only a part of a program is looked at together with the `main` that uses it.

**VS Code** (and Cursor, VSCodium): copy or link the folder into the editor's extensions, then restart it:

    ln -s "$PWD/editors/vscode" ~/.vscode/extensions/fang

It also colours the code and adds "Fang: Run this file" and "Fang: Test this file". If `fang` is not on your PATH, set `fang.path` in the settings.

**Neovim** (0.11 or newer), in `init.lua`:

    vim.filetype.add({ extension = { fang = "fang" } })
    vim.lsp.config("fang", { cmd = { "fang", "lsp" }, filetypes = { "fang" }, root_markers = { "fang.pkgs", ".git" } })
    vim.lsp.enable("fang")

**Helix**, in `languages.toml`:

    [language-server.fang]
    command = "fang"
    args = ["lsp"]

    [[language]]
    name = "fang"
    scope = "source.fang"
    file-types = ["fang"]
    comment-token = "//"
    indent = { tab-width = 4, unit = "    " }
    language-servers = ["fang"]

**Emacs** (with eglot): `(add-to-list 'eglot-server-programs '(prog-mode . ("fang" "lsp")))` for a mode of your own, or `C-u M-x eglot` and `fang lsp`.

**Without a server**: `fang check --json FILE` prints one JSON object per error with `at` as `file:line:column`, and `fang fmt FILE` formats in place.

The VS Code extension is tested against a stand-in for the editor and the server by `tests/lsp_test.py`; the settings for the other
editors follow their documentation and have not been tried here.
