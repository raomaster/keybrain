// Unit tests for the plugin's helpers. Run: node --test setup/obsidian-plugin/test
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const Module = require('node:module');

// A minimal stand-in for the `obsidian` package, which exists only inside the app.
const stub = {
  Plugin: class {}, Modal: class {}, Notice: class {}, SuggestModal: class {},
  PluginSettingTab: class {}, Setting: class {}, Platform: { isDesktopApp: true },
  normalizePath: (p) => p.replace(/\\/g, '/').replace(/\/+/g, '/').replace(/^\/|\/$/g, ''),
  getLanguage: () => stub.lang,
  lang: 'en',
};
const load = Module._load;
Module._load = function (request, ...rest) {
  return request === 'obsidian' ? stub : load.call(this, request, ...rest);
};
const h = require('../main.js').helpers;

test('note names match the ones kb gives a new note', () => {
  assert.equal(h.noteName(new Date(2026, 11, 3, 9, 5, 7)), '2026-12-03-0905-07.md');
});

test('a taken name gets a number instead of overwriting', () => {
  const taken = new Set(['inbox/a.md', 'inbox/a-2.md']);
  assert.equal(h.uniquePath('inbox', 'a.md', (p) => taken.has(p)), 'inbox/a-3.md');
  assert.equal(h.uniquePath('inbox', 'b.md', (p) => taken.has(p)), 'inbox/b.md');
});

test('the inbox count skips the archive and hidden files, like kb status', () => {
  const paths = ['inbox/a.md', 'inbox/.gitkeep', 'inbox/.archive/old.md', 'inbox/sub/b.pdf', 'wiki/c.md'];
  assert.equal(h.inboxCount(paths, 'inbox'), 2);
});

test('kb runs from the vault, with PowerShell on Windows', () => {
  assert.deepEqual(h.kbInvocation('darwin', '/v', '', ['search', 'x']), ['/bin/bash', ['/v/bin/kb', 'search', 'x']]);
  const [prog, argv] = h.kbInvocation('win32', 'C:\\v', '', ['process']);
  assert.equal(prog, 'powershell.exe');
  assert.ok(argv.includes('C:\\v\\bin\\kb.ps1'));
  assert.equal(argv[argv.length - 1], 'process');
  assert.deepEqual(h.kbInvocation('linux', '/v', '/opt/kb', ['status']), ['/bin/bash', ['/opt/kb', 'status']]);
});

test('apps opened from the Dock still find agents in the usual folders', () => {
  assert.ok(h.extraPath('darwin', '/Users/r').includes('/opt/homebrew/bin'));
  assert.ok(h.extraPath('linux', '/home/r').includes('/home/r/.local/bin'));
  assert.deepEqual(h.extraPath('win32', 'C:\\Users\\r'), []);
});

test('search output is read even with a line before the JSON', () => {
  const out = 'kb: installing...\n{"query":"q","results":[{"path":"wiki/a.md","title":"A"}],"total_indexed":3}';
  assert.equal(h.parseSearch(out).results[0].path, 'wiki/a.md');
  assert.match(h.parseSearch('{"query":"q","results":[],"error":"ChromaDB not initialized: the search index is not built yet. Fix: kb index"}').error, /Fix: kb index/);
  assert.equal(h.parseSearch('').error, 'no output');
  assert.equal(h.parseSearch('Traceback\n{broken').error, '{broken');
});

test('the last line is the one to show', () => {
  assert.equal(h.lastLine('a\n\n  b  \n'), 'b');
  assert.equal(h.lastLine(''), '');
});

test('Spanish speakers get Spanish', () => {
  stub.lang = 'es';
  assert.equal(h.language(), 'es');
  stub.lang = 'fr';
  assert.equal(h.language(), 'en');
  for (const key of Object.keys(h.TEXT.en)) assert.ok(key in h.TEXT.es, `missing es text: ${key}`);
});

test('parseAsk reads kb ask --json, with noise before it', () => {
  const ok = h.parseAsk('kb: refreshing skills\n{"answer":"A [1]","sources":[{"n":1,"path":"p.md","title":"P"}],"warning":"cites no note"}');
  assert.equal(ok.answer, 'A [1]');
  assert.equal(ok.sources[0].path, 'p.md');
  assert.equal(ok.warning, 'cites no note');
  assert.equal(h.parseAsk('').error, 'no output');
  assert.equal(h.parseAsk('Traceback\nboom').error, 'Traceback\nboom');
});

test('parseDoctor keeps warnings and failures with their fix', () => {
  const out = [
    'KeyBrain doctor', '  Vault: /v',
    '[OK]   inbox/ exists',
    '[WARN] search index not built',
    '       Fix: kb index',
    '[FAIL] opencode not found',
    '       Fix: kb init',
    '[WARN] no git remote',
    'Summary: 1 ok, 2 warning(s), 1 failure(s)',
  ].join('\n');
  const { problems, checked } = h.parseDoctor(out);
  assert.equal(checked, true);
  assert.deepEqual(problems, [
    { level: 'warn', text: 'search index not built', fix: 'kb index' },
    { level: 'fail', text: 'opencode not found', fix: 'kb init' },
    { level: 'warn', text: 'no git remote', fix: '' },
  ]);
  assert.deepEqual(h.parseDoctor('Usage: kb <text>'), { problems: [], checked: false });
});

test('parseStatus reads kb status --json and reports what is not JSON', () => {
  assert.equal(h.parseStatus('kb: refreshing\n{"version":"0.7.0","inbox":{"pending":2}}').inbox.pending, 2);
  assert.equal(h.parseStatus('ERROR: vault not found').error, 'ERROR: vault not found');
});

test('privacySummary says plainly where notes go', () => {
  const t = h.TEXT.en;
  assert.deepEqual(h.privacySummary({ private: true }, t), ['Your notes stay on this computer.']);
  const cloud = { private: false, process: { local: false, provider: 'anthropic' }, ask: { local: false, provider: 'anthropic' } };
  assert.deepEqual(h.privacySummary(cloud, t), ['Filing the inbox sends notes to anthropic.', 'kb ask sends notes to anthropic.']);
  const unknown = { private: false, process: { local: null, provider: null }, ask: { local: true, provider: 'ollama' } };
  assert.match(h.privacySummary(unknown, t)[0], /can't tell if it is local/);
  assert.deepEqual(h.privacySummary(null, t), []);
});
