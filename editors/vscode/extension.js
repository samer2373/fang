// Runs the fang program: `check --json` on open and save, `fmt` to format, and run/test in a terminal.
const vscode = require('vscode');
const { execFile } = require('child_process');
const fs = require('fs'), os = require('os'), path = require('path');
const fang = () => vscode.workspace.getConfiguration('fang').get('path') || 'fang';

// One line of `fang check --json`: {"code","at":"file:line:column","message","fix"}
function parse(line, cwd) {
  let e; try { e = JSON.parse(line); } catch { return null; }
  const m = /^(.*):(\d+):(\d+)$/.exec(e.at || '');
  if (!m) return null;
  return { file: path.resolve(cwd, m[1]), line: Math.max(0, m[2] - 1), column: Math.max(0, m[3] - 1), code: e.code, text: e.message + (e.fix ? '\n' + e.fix : '') };
}
function activate(context) {
  const problems = vscode.languages.createDiagnosticCollection('fang');
  const byDoc = new Map();
  function check(doc) {
    if (doc.languageId !== 'fang' || doc.uri.scheme !== 'file' || !vscode.workspace.isTrusted) return;
    const cwd = path.dirname(doc.fileName);
    execFile(fang(), ['check', '--json', doc.fileName], { cwd, timeout: 20000, maxBuffer: 1 << 24 }, (err, out) => {
      if (err && err.code === 'ENOENT') { vscode.window.showErrorMessage('Cannot find the `fang` program. Set "fang.path" in the settings.'); return; }
      for (const f of byDoc.get(doc.fileName) || []) problems.delete(vscode.Uri.file(f));
      const found = new Map();
      for (const l of out.split('\n')) {
        const p = parse(l, cwd); if (!p) continue;
        const at = new vscode.Position(p.line, p.column);
        const word = p.file === doc.fileName && p.line < doc.lineCount ? doc.getWordRangeAtPosition(at) : null;
        const d = new vscode.Diagnostic(word || new vscode.Range(at, at.translate(0, 1)), p.text, vscode.DiagnosticSeverity.Error);
        d.source = 'fang'; d.code = p.code;
        found.set(p.file, [...(found.get(p.file) || []), d]);
      }
      byDoc.set(doc.fileName, [...found.keys()]);
      for (const [f, ds] of found) problems.set(vscode.Uri.file(f), ds);
    });
  }
  const inTerminal = cmd => () => {
    const doc = vscode.window.activeTextEditor && vscode.window.activeTextEditor.document; if (!doc) return;
    doc.save().then(() => { const t = vscode.window.createTerminal({ name: 'fang ' + cmd, cwd: path.dirname(doc.fileName), shellPath: fang(), shellArgs: [cmd, doc.fileName] }); t.show(); });
  };
  context.subscriptions.push(problems,
    vscode.workspace.onDidOpenTextDocument(check), vscode.workspace.onDidSaveTextDocument(check),
    vscode.commands.registerCommand('fang.run', inTerminal('run')), vscode.commands.registerCommand('fang.test', inTerminal('test')),
    vscode.languages.registerDocumentFormattingEditProvider('fang', { provideDocumentFormattingEdits: doc => new Promise((yes, no) => {
      const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'fang-fmt-')), f = path.join(dir, 'a.fang');
      fs.writeFileSync(f, doc.getText());
      execFile(fang(), ['fmt', f], { timeout: 20000 }, err => {
        const text = fs.readFileSync(f, 'utf8'); fs.rmSync(dir, { recursive: true });
        if (err) no(err); else yes([vscode.TextEdit.replace(new vscode.Range(doc.positionAt(0), doc.positionAt(doc.getText().length)), text)]);
      });
    }) }));
  vscode.workspace.textDocuments.forEach(check);
}
module.exports = { activate, deactivate() {}, parse };
