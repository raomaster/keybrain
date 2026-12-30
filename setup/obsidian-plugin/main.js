/*
 * KeyBrain for Obsidian.
 *
 * Save to the inbox, search and process it without opening a terminal.
 * Plain JavaScript with no build step and no dependencies, so the file that
 * runs is the file you can read. It only talks to the KeyBrain commands in
 * this vault's bin/ folder; it makes no network requests of its own.
 */
'use strict';

const obsidian = require('obsidian');
const { Plugin, Modal, Notice, SuggestModal, PluginSettingTab, Setting, normalizePath } = obsidian;

// kb process files only this folder, so notes are always saved here.
const INBOX = 'inbox';

const DEFAULT_SETTINGS = {
  kbCommand: '',
  results: 8,
};

const TEXT = {
  en: {
    captureTitle: 'Save to KeyBrain',
    capturePlaceholder: 'Paste a link or write a note. KeyBrain files it for you.',
    save: 'Save to inbox',
    saved: (name) => `Saved to the inbox: ${name}`,
    empty: 'Nothing to save.',
    cmdCapture: 'Save a new note or link to the inbox',
    cmdSelection: 'Send the selected text to the inbox',
    cmdSearch: 'Search your knowledge',
    cmdProcess: 'Process the inbox now',
    cmdAsk: 'Ask your notes',
    askTitle: 'Ask KeyBrain',
    askPlaceholder: 'Ask a question. The answer comes from your notes, with sources.',
    ask: 'Ask',
    asking: 'Reading your notes...',
    sourcesHead: 'Sources',
    menuSend: 'Send to KeyBrain inbox',
    sent: (name) => `Sent to the inbox: ${name}`,
    searchPlaceholder: 'Search by meaning, in any words',
    searching: 'Searching...',
    noResults: 'No results.',
    processing: 'KeyBrain is processing the inbox. This can take a few minutes.',
    processed: 'Inbox processed.',
    failed: (msg) => `KeyBrain: ${msg}`,
    desktopOnly: 'This needs the desktop app.',
    status: (n) => (n === 1 ? 'KeyBrain: 1 in inbox' : `KeyBrain: ${n} in inbox`),
    statusTip: 'Click to process the inbox now',
    settingCommand: 'KeyBrain command',
    settingCommandDesc: 'Leave empty to use bin/kb in this vault.',
    settingResults: 'Search results',
    settingResultsDesc: 'How many results to show.',
  },
  es: {
    captureTitle: 'Guardar en KeyBrain',
    capturePlaceholder: 'Pega un enlace o escribe una nota. KeyBrain la ordena por ti.',
    save: 'Guardar en el inbox',
    saved: (name) => `Guardado en el inbox: ${name}`,
    empty: 'No hay nada que guardar.',
    cmdCapture: 'Guardar una nota o un enlace en el inbox',
    cmdSelection: 'Enviar el texto seleccionado al inbox',
    cmdSearch: 'Buscar en tu conocimiento',
    cmdProcess: 'Procesar el inbox ahora',
    cmdAsk: 'Preguntar a tus notas',
    askTitle: 'Preguntar a KeyBrain',
    askPlaceholder: 'Haz una pregunta. La respuesta sale de tus notas, con fuentes.',
    ask: 'Preguntar',
    asking: 'Leyendo tus notas...',
    sourcesHead: 'Fuentes',
    menuSend: 'Enviar al inbox de KeyBrain',
    sent: (name) => `Enviado al inbox: ${name}`,
    searchPlaceholder: 'Busca por significado, con tus palabras',
    searching: 'Buscando...',
    noResults: 'Sin resultados.',
    processing: 'KeyBrain está procesando el inbox. Puede tardar unos minutos.',
    processed: 'Inbox procesado.',
    failed: (msg) => `KeyBrain: ${msg}`,
    desktopOnly: 'Esto necesita la app de escritorio.',
    status: (n) => (n === 1 ? 'KeyBrain: 1 en el inbox' : `KeyBrain: ${n} en el inbox`),
    statusTip: 'Clic para procesar el inbox ahora',
    settingCommand: 'Comando de KeyBrain',
    settingCommandDesc: 'Déjalo vacío para usar bin/kb de este vault.',
    settingResults: 'Resultados de búsqueda',
    settingResultsDesc: 'Cuántos resultados mostrar.',
  },
};

function language() {
  let lang = 'en';
  try {
    if (typeof obsidian.getLanguage === 'function') lang = obsidian.getLanguage();
    else if (typeof window !== 'undefined' && window.localStorage) lang = window.localStorage.getItem('language') || 'en';
  } catch (e) {
    lang = 'en';
  }
  return String(lang).toLowerCase().startsWith('es') ? 'es' : 'en';
}

// noteName(date) → "2026-12-30-1405-12.md", the same kind of name `kb "text"` uses.
function noteName(date) {
  const p = (n) => String(n).padStart(2, '0');
  return `${date.getFullYear()}-${p(date.getMonth() + 1)}-${p(date.getDate())}-` +
    `${p(date.getHours())}${p(date.getMinutes())}-${p(date.getSeconds())}.md`;
}

// uniquePath(folder, name, exists) → folder/name, or folder/name-N.ext when taken.
function uniquePath(folder, name, exists) {
  const dot = name.lastIndexOf('.');
  const stem = dot > 0 ? name.slice(0, dot) : name;
  const ext = dot > 0 ? name.slice(dot) : '';
  let path = normalizePath(`${folder}/${name}`);
  let n = 2;
  while (exists(path)) {
    path = normalizePath(`${folder}/${stem}-${n}${ext}`);
    n += 1;
  }
  return path;
}

// inboxCount(paths, folder) → files waiting in the inbox, as `kb status` counts them.
function inboxCount(paths, folder) {
  const root = normalizePath(folder) + '/';
  return paths.filter((p) => p.startsWith(root) &&
    !p.startsWith(root + '.archive/') &&
    !p.split('/').pop().startsWith('.')).length;
}

// kbInvocation(platform, vaultPath, custom, args) → [program, argv] that runs kb.
function kbInvocation(platform, vaultPath, custom, args) {
  const sep = platform === 'win32' ? '\\' : '/';
  if (platform === 'win32') {
    const script = custom || `${vaultPath}${sep}bin${sep}kb.ps1`;
    return ['powershell.exe', ['-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', script, ...args]];
  }
  const script = custom || `${vaultPath}${sep}bin${sep}kb`;
  return ['/bin/bash', [script, ...args]];
}

// extraPath(home) → folders where agents and Homebrew usually live; apps opened
// from the Dock or Start menu often don't get the PATH of your terminal.
function extraPath(platform, home) {
  if (platform === 'win32') return [];
  return [`${home}/.local/bin`, `${home}/.opencode/bin`, '/opt/homebrew/bin', '/usr/local/bin'];
}

// parseSearch(stdout) → {results, error} from `kb search --json`.
function parseSearch(stdout) {
  const text = String(stdout || '').trim();
  const start = text.indexOf('{');
  if (start < 0) return { results: [], error: text || 'no output' };
  try {
    const data = JSON.parse(text.slice(start));
    return { results: Array.isArray(data.results) ? data.results : [], error: data.error || '' };
  } catch (e) {
    return { results: [], error: text.split('\n').pop() };
  }
}

// parseAsk(stdout) → {answer, sources, error, warning} from `kb ask --json`.
function parseAsk(stdout) {
  const text = String(stdout || '').trim();
  const start = text.indexOf('{');
  const empty = { answer: '', sources: [], error: '', warning: '' };
  if (start < 0) return Object.assign(empty, { error: text || 'no output' });
  try {
    const data = JSON.parse(text.slice(start));
    return {
      answer: String(data.answer || ''),
      sources: Array.isArray(data.sources) ? data.sources : [],
      error: String(data.error || ''),
      warning: String(data.warning || ''),
    };
  } catch (e) {
    return Object.assign(empty, { error: text.split('\n').pop() });
  }
}

// lastLine(text) → the last line that says something, for a short notice.
function lastLine(text) {
  const lines = String(text || '').split('\n').map((l) => l.trim()).filter(Boolean);
  return lines.length ? lines[lines.length - 1] : '';
}

class CaptureModal extends Modal {
  constructor(app, plugin) {
    super(app);
    this.plugin = plugin;
  }

  onOpen() {
    const t = this.plugin.t;
    this.titleEl.setText(t.captureTitle);
    const area = this.contentEl.createEl('textarea', { cls: 'keybrain-capture', attr: { rows: '6', placeholder: t.capturePlaceholder } });
    const row = this.contentEl.createDiv({ cls: 'keybrain-capture-row' });
    const button = row.createEl('button', { text: t.save, cls: 'mod-cta' });
    const save = async () => {
      if (await this.plugin.saveToInbox(area.value)) this.close();
    };
    button.addEventListener('click', save);
    area.addEventListener('keydown', (evt) => {
      if (evt.key === 'Enter' && (evt.metaKey || evt.ctrlKey)) {
        evt.preventDefault();
        save();
      }
    });
    setTimeout(() => area.focus(), 0);
  }

  onClose() {
    this.contentEl.empty();
  }
}

class SearchModal extends SuggestModal {
  constructor(app, plugin) {
    super(app);
    this.plugin = plugin;
    this.setPlaceholder(plugin.t.searchPlaceholder);
    this.emptyStateText = plugin.t.noResults;
    this.lastQuery = '';
    this.lastResults = [];
    this.timer = null;
  }

  // Waits for a short pause in typing, so each key doesn't start a search.
  getSuggestions(query) {
    const q = query.trim();
    if (q.length < 3) return [];
    if (q === this.lastQuery) return this.lastResults;
    return new Promise((resolve) => {
      clearTimeout(this.timer);
      this.timer = setTimeout(async () => {
        const found = await this.plugin.search(q);
        this.lastQuery = q;
        this.lastResults = found;
        resolve(found);
      }, 350);
    });
  }

  renderSuggestion(hit, el) {
    el.addClass('keybrain-result');
    const head = el.createDiv({ cls: 'keybrain-result-head' });
    head.createSpan({ text: hit.title || hit.path, cls: 'keybrain-result-title' });
    if (typeof hit.relevance === 'number') head.createSpan({ text: ` ${Math.round(hit.relevance)}%`, cls: 'keybrain-result-score' });
    el.createDiv({ text: hit.path, cls: 'keybrain-result-path' });
    el.createDiv({ text: String(hit.text || '').slice(0, 220), cls: 'keybrain-result-text' });
  }

  async onChooseSuggestion(hit) {
    const file = this.app.vault.getAbstractFileByPath(normalizePath(hit.path));
    if (file) await this.app.workspace.getLeaf(false).openFile(file);
    else new Notice(hit.path);
  }
}

// Asks a question and shows the answer with the notes it cites. The answer
// is shown as plain text, never run as Markdown or HTML: it can quote notes
// that came from the web.
class AskModal extends Modal {
  constructor(app, plugin) {
    super(app);
    this.plugin = plugin;
  }

  onOpen() {
    const t = this.plugin.t;
    this.titleEl.setText(t.askTitle);
    const area = this.contentEl.createEl('textarea', { cls: 'keybrain-capture', attr: { rows: '3', placeholder: t.askPlaceholder } });
    const row = this.contentEl.createDiv({ cls: 'keybrain-capture-row' });
    const button = row.createEl('button', { text: t.ask, cls: 'mod-cta' });
    const out = this.contentEl.createDiv({ cls: 'keybrain-answer' });
    const ask = async () => {
      const question = area.value.trim();
      if (!question || this.busy) return;
      this.busy = true;
      button.disabled = true;
      out.empty();
      out.createDiv({ text: t.asking, cls: 'keybrain-result-path' });
      const result = await this.plugin.ask(question);
      this.busy = false;
      button.disabled = false;
      this.show(out, result);
    };
    button.addEventListener('click', ask);
    area.addEventListener('keydown', (evt) => {
      if (evt.key === 'Enter' && (evt.metaKey || evt.ctrlKey || !evt.shiftKey)) {
        evt.preventDefault();
        ask();
      }
    });
    setTimeout(() => area.focus(), 0);
  }

  show(out, result) {
    const t = this.plugin.t;
    out.empty();
    if (result.answer) out.createDiv({ text: result.answer, cls: 'keybrain-answer-text' });
    if (result.error || result.warning) out.createDiv({ text: result.error || result.warning, cls: 'keybrain-result-path' });
    if (!result.sources.length) return;
    out.createDiv({ text: t.sourcesHead, cls: 'keybrain-result-title' });
    const list = out.createEl('ol', { cls: 'keybrain-sources' });
    for (const src of result.sources) {
      const item = list.createEl('li', { attr: { value: String(src.n) } });
      const link = item.createEl('a', { text: src.title || src.path, href: '#' });
      link.addEventListener('click', async (evt) => {
        evt.preventDefault();
        const file = this.app.vault.getAbstractFileByPath(normalizePath(src.path));
        if (file) {
          await this.app.workspace.getLeaf(false).openFile(file);
          this.close();
        } else new Notice(src.path);
      });
      item.createSpan({ text: ` ${src.path}`, cls: 'keybrain-result-path' });
    }
  }

  onClose() {
    this.contentEl.empty();
  }
}

class KeyBrainSettingTab extends PluginSettingTab {
  constructor(app, plugin) {
    super(app, plugin);
    this.plugin = plugin;
  }

  display() {
    const t = this.plugin.t;
    const el = this.containerEl;
    el.empty();
    new Setting(el).setName(t.settingCommand).setDesc(t.settingCommandDesc).addText((c) => c
      .setValue(this.plugin.settings.kbCommand)
      .onChange(async (v) => { this.plugin.settings.kbCommand = v.trim(); await this.plugin.saveSettings(); }));
    new Setting(el).setName(t.settingResults).setDesc(t.settingResultsDesc).addText((c) => c
      .setValue(String(this.plugin.settings.results))
      .onChange(async (v) => {
        const n = parseInt(v, 10);
        if (n > 0 && n <= 50) { this.plugin.settings.results = n; await this.plugin.saveSettings(); }
      }));
  }
}

class KeyBrainPlugin extends Plugin {
  async onload() {
    this.settings = Object.assign({}, DEFAULT_SETTINGS, await this.loadData());
    this.t = TEXT[language()];
    const t = this.t;

    this.addRibbonIcon('brain', t.captureTitle, () => new CaptureModal(this.app, this).open());
    this.addCommand({ id: 'save-to-inbox', name: t.cmdCapture, callback: () => new CaptureModal(this.app, this).open() });
    this.addCommand({
      id: 'send-selection-to-inbox',
      name: t.cmdSelection,
      editorCheckCallback: (checking, editor) => {
        const text = editor.getSelection();
        if (!text) return false;
        if (!checking) this.saveToInbox(text);
        return true;
      },
    });
    this.addCommand({ id: 'search', name: t.cmdSearch, callback: () => this.openSearch() });
    this.addCommand({ id: 'process-inbox', name: t.cmdProcess, callback: () => this.processInbox() });
    this.addCommand({ id: 'ask', name: t.cmdAsk, callback: () => this.openAsk() });

    this.registerEvent(this.app.workspace.on('editor-menu', (menu, editor) => {
      const text = editor.getSelection();
      if (!text) return;
      menu.addItem((item) => item.setTitle(t.cmdSelection).setIcon('brain').onClick(() => this.saveToInbox(text)));
    }));
    this.registerEvent(this.app.workspace.on('file-menu', (menu, file) => {
      if (!file || file.extension !== 'md' || this.inInbox(file.path)) return;
      menu.addItem((item) => item.setTitle(t.menuSend).setIcon('brain').onClick(() => this.sendToInbox(file)));
    }));

    this.statusEl = this.addStatusBarItem();
    this.statusEl.addClass('keybrain-status');
    this.statusEl.setAttribute('aria-label', t.statusTip);
    this.statusEl.addEventListener('click', () => this.processInbox());
    const refresh = () => this.refreshStatus();
    this.app.workspace.onLayoutReady(refresh);
    for (const name of ['create', 'delete', 'rename']) this.registerEvent(this.app.vault.on(name, refresh));

    this.addSettingTab(new KeyBrainSettingTab(this.app, this));
  }

  async saveSettings() {
    await this.saveData(this.settings);
    this.refreshStatus();
  }

  inInbox(path) {
    return path.startsWith(INBOX + '/');
  }

  async ensureInbox() {
    const folder = INBOX;
    if (!this.app.vault.getAbstractFileByPath(folder)) await this.app.vault.createFolder(folder);
    return folder;
  }

  // Saves text as a new inbox note, like `kb "text"`. Works on mobile too.
  async saveToInbox(text) {
    const body = String(text || '').trim();
    if (!body) {
      new Notice(this.t.empty);
      return false;
    }
    const folder = await this.ensureInbox();
    const path = uniquePath(folder, noteName(new Date()), (p) => !!this.app.vault.getAbstractFileByPath(p));
    await this.app.vault.create(path, body + '\n');
    new Notice(this.t.saved(path.split('/').pop()));
    return true;
  }

  // Moves a note into the inbox, so the next run files it.
  async sendToInbox(file) {
    const folder = await this.ensureInbox();
    const path = uniquePath(folder, file.name, (p) => !!this.app.vault.getAbstractFileByPath(p));
    await this.app.fileManager.renameFile(file, path);
    new Notice(this.t.sent(file.name));
  }

  refreshStatus() {
    if (!this.statusEl) return;
    const n = inboxCount(this.app.vault.getFiles().map((f) => f.path), INBOX);
    this.statusEl.setText(this.t.status(n));
  }

  vaultPath() {
    const adapter = this.app.vault.adapter;
    return adapter && typeof adapter.getBasePath === 'function' ? adapter.getBasePath() : null;
  }

  // Runs a kb command of this vault. Desktop only: mobile has no programs to run.
  runKb(args) {
    const vault = this.vaultPath();
    if (!obsidian.Platform.isDesktopApp || !vault) return Promise.reject(new Error(this.t.desktopOnly));
    const { execFile } = require('child_process');
    const os = require('os');
    const platform = process.platform;
    const [program, argv] = kbInvocation(platform, vault, this.settings.kbCommand, args);
    const sep = platform === 'win32' ? ';' : ':';
    const env = Object.assign({}, process.env, {
      KB_VAULT: vault,
      PATH: [process.env.PATH || '', ...extraPath(platform, os.homedir())].filter(Boolean).join(sep),
    });
    return new Promise((resolve, reject) => {
      execFile(program, argv, { cwd: vault, env, maxBuffer: 16 * 1024 * 1024, windowsHide: true }, (err, stdout, stderr) => {
        if (err && !stdout) reject(new Error(lastLine(stderr) || err.message));
        else resolve({ stdout: String(stdout), stderr: String(stderr), code: err ? err.code : 0 });
      });
    });
  }

  openSearch() {
    if (!obsidian.Platform.isDesktopApp) {
      new Notice(this.t.desktopOnly);
      return;
    }
    new SearchModal(this.app, this).open();
  }

  async search(query) {
    try {
      const out = await this.runKb(['search', query, '--json', '--unique-files', '-n', String(this.settings.results)]);
      const found = parseSearch(out.stdout);
      if (found.error) new Notice(this.t.failed(found.error), 10000);
      return found.results;
    } catch (e) {
      new Notice(this.t.failed(e.message), 10000);
      return [];
    }
  }

  openAsk() {
    if (!obsidian.Platform.isDesktopApp) {
      new Notice(this.t.desktopOnly);
      return;
    }
    new AskModal(this.app, this).open();
  }

  // Runs `kb ask --json`; on failure the result carries the error to show.
  async ask(question) {
    try {
      const out = await this.runKb(['ask', question, '--json']);
      return parseAsk(out.stdout);
    } catch (e) {
      return { answer: '', sources: [], error: e.message, warning: '' };
    }
  }

  async processInbox() {
    if (this.processing) return;
    this.processing = true;
    const notice = new Notice(this.t.processing, 0);
    try {
      const out = await this.runKb(['process']);
      notice.hide();
      new Notice(out.code ? this.t.failed(lastLine(out.stderr) || lastLine(out.stdout)) : this.t.processed, 8000);
    } catch (e) {
      notice.hide();
      new Notice(this.t.failed(e.message), 10000);
    } finally {
      this.processing = false;
      this.refreshStatus();
    }
  }
}

KeyBrainPlugin.helpers = { noteName, uniquePath, inboxCount, kbInvocation, extraPath, parseSearch, parseAsk, lastLine, language, TEXT };
module.exports = KeyBrainPlugin;
