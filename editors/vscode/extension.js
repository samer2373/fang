// Speaks with `fang lsp`, and runs programs and tests in a terminal. No packages: the protocol is a few lines.
const vscode = require('vscode');
const { spawn } = require('child_process');
const path = require('path');
const fs = require('fs');
const fang = () => find(vscode.workspace.getConfiguration('fang').get('path') || 'fang', process.platform, process.env, fs.existsSync);
// Windows looks for a program in the current folder first, and that is the project: a `fang.exe` in there is not the one to start.
function find(name, system, env, exists) {
  if (system !== 'win32' || /[\\/:]/.test(name)) return name;
  const list = env[Object.keys(env).find(k => k.toLowerCase() === 'path')] || '';
  for (const d of list.split(';')) {
    if (!path.win32.isAbsolute(d)) continue;
    for (const end of ['', '.exe']) { const p = path.win32.join(d, name + end); if (p.toLowerCase().endsWith('.exe') && exists(p)) return p; }
  }
  return 'C:\\not in PATH\\' + name;
}

// The other end of `fang lsp`: numbered questions, and what it says by itself.
class Server {
  constructor(program, cwd, said, gone) {
    this.n = 0; this.open = new Map(); this.got = Buffer.alloc(0); this.said = said; this.over = false;
    this.p = spawn(program, ['lsp'], { cwd, stdio: ['pipe', 'pipe', 'ignore'] });
    const end = e => { if (this.over) return; this.over = true; for (const f of this.open.values()) f(null); this.open.clear(); gone(e); };
    this.p.on('error', end); this.p.on('exit', () => end(null)); this.p.stdin.on('error', () => {});
    this.p.stdout.on('data', d => {
      this.got = Buffer.concat([this.got, d]);
      for (;;) {
        const h = this.got.indexOf('\r\n\r\n'); if (h < 0) return;
        const n = +/content-length: *(\d+)/i.exec(this.got.toString('latin1', 0, h))[1];
        if (this.got.length < h + 4 + n) return;
        const m = JSON.parse(this.got.toString('utf8', h + 4, h + 4 + n)); this.got = this.got.subarray(h + 4 + n);
        const f = this.open.get(m.id);
        if (f) { this.open.delete(m.id); f(m); } else if (m.method) this.said(m.method, m.params);
      }
    });
  }
  send(m) { if (this.over) return; const b = Buffer.from(JSON.stringify({ jsonrpc: '2.0', ...m })); this.p.stdin.write(`Content-Length: ${b.length}\r\n\r\n`); this.p.stdin.write(b); }
  tell(method, params) { this.send({ method, params }); }
  ask(method, params) { return new Promise(yes => { if (this.over) return yes(null); const id = ++this.n; this.open.set(id, yes); this.send({ id, method, params }); }); }
  stop() { this.over = true; this.p.kill(); }
}
const range = r => new vscode.Range(r.start.line, r.start.character, r.end.line, r.end.character);
const place = p => new vscode.Location(vscode.Uri.parse(p.uri), range(p.range));

function activate(context) {
  const problems = vscode.languages.createDiagnosticCollection('fang');
  let server = null, falls = 0;
  const ours = d => d.languageId === 'fang' && d.uri.scheme === 'file';
  const id = d => ({ uri: d.uri.toString() });
  const opened = d => { if (server && ours(d)) server.tell('textDocument/didOpen', { textDocument: { ...id(d), languageId: 'fang', version: d.version, text: d.getText() } }); };
  function start() {
    if (server || !vscode.workspace.isTrusted) return;
    const first = vscode.workspace.workspaceFolders && vscode.workspace.workspaceFolders[0];
    const now = server = new Server(fang(), first && first.uri.scheme === 'file' ? first.uri.fsPath : undefined, (method, p) => {
      if (method !== 'textDocument/publishDiagnostics') return;
      problems.set(vscode.Uri.parse(p.uri), p.diagnostics.map(d => {
        const x = new vscode.Diagnostic(range(d.range), d.message, d.severity === 2 ? vscode.DiagnosticSeverity.Warning : vscode.DiagnosticSeverity.Error);
        x.source = 'fang'; x.code = d.code; return x;
      }));
    }, e => {
      if (server !== now) return;
      server = null;
      if (e && e.code === 'ENOENT') vscode.window.showErrorMessage('Cannot find the `fang` program. Set "fang.path" in the settings.');
      else if (falls++ < 5) start();
    });
    server.ask('initialize', { processId: process.pid, rootUri: null, capabilities: {} });
    server.tell('initialized', {});
    vscode.workspace.textDocuments.forEach(opened);
  }
  async function ask(what, doc, at, more) {
    if (!server || !ours(doc)) return null;
    const m = await server.ask('textDocument/' + what, { textDocument: id(doc), ...(at ? { position: { line: at.line, character: at.character } } : {}), ...more });
    if (m && m.error) throw new Error(m.error.message);
    return m && m.result;
  }
  const inTerminal = cmd => () => {
    const doc = vscode.window.activeTextEditor && vscode.window.activeTextEditor.document; if (!doc) return;
    doc.save().then(() => { const t = vscode.window.createTerminal({ name: 'fang ' + cmd, cwd: path.dirname(doc.fileName), shellPath: fang(), shellArgs: [cmd, doc.fileName] }); t.show(); });
  };
  const L = vscode.languages, W = vscode.workspace;
  context.subscriptions.push(problems, { dispose: () => server && server.stop() },
    W.onDidOpenTextDocument(opened),
    W.onDidCloseTextDocument(d => { if (server && ours(d)) server.tell('textDocument/didClose', { textDocument: id(d) }); }),
    W.onDidSaveTextDocument(d => { if (server && ours(d)) server.tell('textDocument/didSave', { textDocument: id(d) }); }),
    W.onDidChangeTextDocument(e => {
      if (!server || !ours(e.document) || !e.contentChanges.length) return;
      server.tell('textDocument/didChange', { textDocument: { ...id(e.document), version: e.document.version }, contentChanges: e.contentChanges.map(c => ({ range: { start: { line: c.range.start.line, character: c.range.start.character }, end: { line: c.range.end.line, character: c.range.end.character } }, text: c.text })) });
    }),
    W.onDidChangeConfiguration(e => { if (e.affectsConfiguration('fang.path')) { const was = server; server = null; if (was) was.stop(); falls = 0; start(); } }),
    W.onDidGrantWorkspaceTrust(start),
    vscode.commands.registerCommand('fang.run', inTerminal('run')), vscode.commands.registerCommand('fang.test', inTerminal('test')),
    L.registerHoverProvider('fang', { provideHover: async (d, p) => { const r = await ask('hover', d, p); return r && new vscode.Hover(new vscode.MarkdownString(r.contents.value)); } }),
    L.registerDefinitionProvider('fang', { provideDefinition: async (d, p) => { const r = await ask('definition', d, p); return r && place(r); } }),
    L.registerReferenceProvider('fang', { provideReferences: async (d, p) => (await ask('references', d, p) || []).map(place) }),
    L.registerDocumentHighlightProvider('fang', { provideDocumentHighlights: async (d, p) => (await ask('documentHighlight', d, p) || []).map(x => new vscode.DocumentHighlight(range(x.range))) }),
    L.registerRenameProvider('fang', { provideRenameEdits: async (d, p, newName) => {
      const r = await ask('rename', d, p, { newName }); if (!r) return null;
      const e = new vscode.WorkspaceEdit();
      for (const [u, list] of Object.entries(r.changes)) for (const c of list) e.replace(vscode.Uri.parse(u), range(c.range), c.newText);
      return e;
    } }),
    L.registerDocumentSymbolProvider('fang', { provideDocumentSymbols: async d => (await ask('documentSymbol', d) || []).map(s => new vscode.DocumentSymbol(s.name, '', s.kind - 1, range(s.range), range(s.selectionRange))) }),
    L.registerDocumentFormattingEditProvider('fang', { provideDocumentFormattingEdits: async d => (await ask('formatting', d) || []).map(c => vscode.TextEdit.replace(range(c.range), c.newText)) }),
    L.registerCompletionItemProvider('fang', { provideCompletionItems: async (d, p) => (await ask('completion', d, p) || []).map(c => {
      const i = new vscode.CompletionItem(c.label, c.kind - 1); i.detail = c.detail; i.documentation = c.documentation; return i;
    }) }, '.', '"', '/'),
    L.registerSignatureHelpProvider('fang', { provideSignatureHelp: async (d, p) => {
      const r = await ask('signatureHelp', d, p); if (!r) return null;
      const h = new vscode.SignatureHelp(); h.activeSignature = 0; h.activeParameter = r.activeParameter;
      h.signatures = r.signatures.map(s => { const x = new vscode.SignatureInformation(s.label, s.documentation); x.parameters = s.parameters.map(q => new vscode.ParameterInformation(q.label)); return x; });
      return h;
    } }, '(', ','));
  start();
}
module.exports = { activate, deactivate() {}, Server, find };
