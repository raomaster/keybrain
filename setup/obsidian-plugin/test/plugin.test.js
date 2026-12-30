// Loads the plugin with a fake Obsidian app and a fake kb, to check the parts
// that talk to the vault and to the KeyBrain commands.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const Module = require('node:module');

const notices = [];
const stub = {
  Plugin: class {
    constructor(app) { this.app = app; this.commands = []; this.events = []; }
    addRibbonIcon() {}
    addCommand(c) { this.commands.push(c); }
    registerEvent(e) { this.events.push(e); }
    addStatusBarItem() {
      return { text: '', addClass() {}, setAttribute() {}, addEventListener() {}, setText(t) { this.text = t; } };
    }
    addSettingTab() {}
    async loadData() { return null; }
    async saveData() {}
  },
  Modal: class {}, SuggestModal: class {}, PluginSettingTab: class {}, Setting: class {},
  Notice: class { constructor(msg) { notices.push(msg); } hide() {} },
  Platform: { isDesktopApp: true },
  normalizePath: (p) => p.replace(/\\/g, '/').replace(/\/+/g, '/').replace(/^\/|\/$/g, ''),
  getLanguage: () => 'en',
};
const load = Module._load;
Module._load = function (request, ...rest) {
  return request === 'obsidian' ? stub : load.call(this, request, ...rest);
};
const KeyBrainPlugin = require('../main.js');

function fakeApp(base) {
  const files = new Map();
  const vault = {
    adapter: { getBasePath: () => base },
    getAbstractFileByPath: (p) => files.get(p) || null,
    createFolder: async (p) => { files.set(p, { path: p, folder: true }); },
    create: async (p, data) => { const f = { path: p, name: p.split('/').pop(), extension: 'md', data }; files.set(p, f); return f; },
    getFiles: () => [...files.values()].filter((f) => !f.folder),
    on: () => ({}),
  };
  const workspace = { on: () => ({}), onLayoutReady: (cb) => cb() };
  const fileManager = {
    renameFile: async (file, to) => { files.delete(file.path); file.path = to; files.set(to, file); },
  };
  return { vault, workspace, fileManager, files };
}

test('saving writes a new inbox note and updates the count', async () => {
  const app = fakeApp('/nowhere');
  const plugin = new KeyBrainPlugin(app);
  await plugin.onload();
  assert.equal(plugin.statusEl.text, 'KeyBrain: 0 in inbox');
  assert.equal(await plugin.saveToInbox('  https://example.com/article  '), true);
  const saved = app.vault.getFiles()[0];
  assert.match(saved.path, /^inbox\/\d{4}-\d{2}-\d{2}-\d{4}-\d{2}\.md$/);
  assert.equal(saved.data, 'https://example.com/article\n');
  plugin.refreshStatus();
  assert.equal(plugin.statusEl.text, 'KeyBrain: 1 in inbox');
  assert.equal(await plugin.saveToInbox('   '), false);
});

test('notes go to inbox/ even with an old inbox folder setting, since kb process files only inbox/', async () => {
  const app = fakeApp('/nowhere');
  const plugin = new KeyBrainPlugin(app);
  plugin.loadData = async () => ({ inboxFolder: 'capture' });
  await plugin.onload();
  await plugin.saveToInbox('idea');
  assert.match(app.vault.getFiles()[0].path, /^inbox\//);
});

test('sending a note moves it into the inbox', async () => {
  const app = fakeApp('/nowhere');
  const plugin = new KeyBrainPlugin(app);
  await plugin.onload();
  const note = await app.vault.create('wiki/idea.md', 'x');
  await plugin.sendToInbox(note);
  assert.equal(note.path, 'inbox/idea.md');
});

test('search runs the vault\'s kb and shows a fix when it fails', { skip: process.platform === 'win32' }, async () => {
  const base = fs.mkdtempSync(path.join(os.tmpdir(), 'kb-plugin-'));
  fs.mkdirSync(path.join(base, 'bin'));
  const kb = path.join(base, 'bin', 'kb');
  fs.writeFileSync(kb, [
    '#!/usr/bin/env bash',
    'printf "%s\\n" "$KB_VAULT $*" > "$KB_VAULT/args"',
    'echo "kb: refreshing skills" >&2',
    'if [ "$2" = "broken" ]; then echo \'{"query":"broken","results":[],"error":"ChromaDB not initialized: the search index is not built yet. Fix: kb index"}\'; exit 0; fi',
    'echo \'{"query":"q","results":[{"path":"wiki/a.md","title":"A","relevance":81.2,"text":"t"}],"total_indexed":1}\'',
  ].join('\n'));
  fs.chmodSync(kb, 0o755);
  const plugin = new KeyBrainPlugin(fakeApp(base));
  await plugin.onload();
  const hits = await plugin.search('local first notes');
  assert.equal(hits[0].path, 'wiki/a.md');
  const args = fs.readFileSync(path.join(base, 'args'), 'utf8');
  assert.match(args, new RegExp(`^${base} search local first notes --json --unique-files -n 8`));
  notices.length = 0;
  assert.deepEqual(await plugin.search('broken'), []);
  assert.match(notices.join('\n'), /Fix: kb index/);
  fs.rmSync(base, { recursive: true, force: true });
});

test('on mobile, search says it needs the desktop app', async () => {
  stub.Platform.isDesktopApp = false;
  const plugin = new KeyBrainPlugin(fakeApp('/nowhere'));
  await plugin.onload();
  notices.length = 0;
  assert.deepEqual(await plugin.search('anything'), []);
  assert.match(notices.join('\n'), /desktop app/);
  stub.Platform.isDesktopApp = true;
});
