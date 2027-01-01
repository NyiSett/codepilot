"use strict";

const DEFAULT_SYSTEM = "You are a precise, expert coding assistant. Help the user write, debug, explain, and improve code. When you write code: use the language the user is working in, include a short explanation, prefer clear and idiomatic solutions, and put complete code inside fenced code blocks with the language label. If a request is ambiguous, state your assumptions briefly and then give the most useful answer. Be concise but thorough.";

const KEY_LINKS = {
  groq: "https://console.groq.com/keys",
  gemini: "https://aistudio.google.com/app/apikey",
};

const SETTINGS_KEY = "codepilot.settings.v1";
const CHAT_KEY = "codepilot.chat.v1";
const SESSIONS_KEY = "codepilot.sessions.v1";

const els = {
  app: document.getElementById("app"),
  agent: document.getElementById("agent"),
  provider: document.getElementById("provider"),
  model: document.getElementById("model"),
  modelOptions: document.getElementById("modelOptions"),
  keyWrap: document.getElementById("keyWrap"),
  apiKey: document.getElementById("apiKey"),
  keyLink: document.getElementById("keyLink"),
  temperature: document.getElementById("temperature"),
  tempVal: document.getElementById("tempVal"),
  useTools: document.getElementById("useTools"),
  historyList: document.getElementById("historyList"),
  memoryList: document.getElementById("memoryList"),
  memoryInput: document.getElementById("memoryInput"),
  memoryAdd: document.getElementById("memoryAdd"),
  memoryClear: document.getElementById("memoryClear"),
  taskList: document.getElementById("taskList"),
  taskPrompt: document.getElementById("taskPrompt"),
  taskInterval: document.getElementById("taskInterval"),
  taskAdd: document.getElementById("taskAdd"),
  systemPrompt: document.getElementById("systemPrompt"),
  context: document.getElementById("context"),
  newChat: document.getElementById("newChat"),
  exportChat: document.getElementById("exportChat"),
  logoutBtn: document.getElementById("logoutBtn"),
  sidebarToggle: document.getElementById("sidebarToggle"),
  menuBtn: document.getElementById("menuBtn"),
  installBtn: document.getElementById("installBtn"),
  themeBtn: document.getElementById("themeBtn"),
  status: document.getElementById("status"),
  statusDot: document.getElementById("statusDot"),
  providerBadge: document.getElementById("providerBadge"),
  chatTitle: document.getElementById("chatTitle"),
  messages: document.getElementById("messages"),
  input: document.getElementById("input"),
  send: document.getElementById("send"),
  attachBtn: document.getElementById("attachBtn"),
  fileInput: document.getElementById("fileInput"),
  attachments: document.getElementById("attachments"),
};

const state = {
  providers: {},
  agent: "auto",
  provider: "pollinations",
  model: "",
  messages: [],
  sessions: [],
  currentSessionId: null,
  deferredPrompt: null,
  streaming: false,
  attachments: [],
  images: [],
};

const THEME_KEY = "codepilot.theme.v1";

function applyTheme(theme) {
  document.documentElement.dataset.theme = theme;
  els.themeBtn.textContent = theme === "light" ? "☀" : "☾";
}

function initTheme() {
  let theme = "dark";
  try { theme = localStorage.getItem(THEME_KEY) || "dark"; } catch (_) {}
  applyTheme(theme === "light" ? "light" : "dark");
}

/* ---------------- utilities ---------------- */

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[c]);
}

function scrollToBottom() {
  els.messages.scrollTop = els.messages.scrollHeight;
}

function autoGrow() {
  els.input.style.height = "auto";
  els.input.style.height = Math.min(els.input.scrollHeight, 200) + "px";
}

function renderAttachments() {
  els.attachments.innerHTML = "";
  const items = [
    ...state.attachments.map((a, i) => ({ name: a.name, kind: "file", index: i })),
    ...state.images.map((a, i) => ({ name: a.name, kind: "image", index: i })),
  ];
  for (const item of items) {
    const chip = document.createElement("span");
    chip.className = "attachment-chip";
    chip.textContent = (item.kind === "image" ? "🖼 " : "📄 ") + item.name;
    const remove = document.createElement("button");
    remove.className = "remove";
    remove.type = "button";
    remove.textContent = "×";
    remove.title = "Remove attachment";
    remove.addEventListener("click", () => {
      if (item.kind === "image") state.images.splice(item.index, 1);
      else state.attachments.splice(item.index, 1);
      renderAttachments();
    });
    chip.appendChild(remove);
    els.attachments.appendChild(chip);
  }
}

async function loadMemory() {
  try {
    const res = await fetch("/api/memory");
    if (!res.ok) return;
    const data = await res.json();
    const facts = data.facts || [];
    els.memoryList.innerHTML = "";
    if (!facts.length) {
      els.memoryList.innerHTML = '<div class="info-empty">No memories yet</div>';
      return;
    }
    for (const fact of facts) {
      const item = document.createElement("div");
      item.className = "info-item";
      item.textContent = fact;
      els.memoryList.appendChild(item);
    }
  } catch (_) {}
}

async function loadTasks() {
  try {
    const res = await fetch("/api/tasks");
    if (!res.ok) return;
    const data = await res.json();
    const tasks = data.tasks || [];
    els.taskList.innerHTML = "";
    if (!tasks.length) {
      els.taskList.innerHTML = '<div class="info-empty">No scheduled tasks</div>';
      return;
    }
    for (const task of tasks) {
      const item = document.createElement("div");
      item.className = "info-item";
      const text = document.createElement("span");
      text.textContent = task.prompt.slice(0, 70);
      item.appendChild(text);
      const remove = document.createElement("button");
      remove.className = "x";
      remove.type = "button";
      remove.textContent = "×";
      remove.title = "Delete task";
      remove.addEventListener("click", async () => {
        await fetch("/api/tasks/" + encodeURIComponent(task.id), { method: "DELETE" });
        loadTasks();
      });
      item.appendChild(remove);
      els.taskList.appendChild(item);
    }
  } catch (_) {}
}

/* ---------------- markdown + highlighting ---------------- */

function highlight(code) {
  const rules = [
    [/(\/\/[^\n]*|#[^\n]*$)/gm, "cmt"],
    [/("(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`)/g, "str"],
    [/\b(\d+(?:\.\d+)?)\b/g, "num"],
    [/\b(const|let|var|function|return|if|else|elif|for|while|class|def|import|from|as|async|await|new|try|except|catch|finally|throw|public|private|static|void|int|float|str|bool|None|True|False|true|false|null|undefined|self|this|export|default)\b/g, "kw"],
  ];
  const matches = [];
  for (const [re, cls] of rules) {
    re.lastIndex = 0;
    let m;
    while ((m = re.exec(code)) !== null) {
      matches.push({ start: m.index, end: m.index + m[0].length, text: m[0], cls });
    }
  }
  matches.sort((a, b) => a.start - b.start || b.end - a.end);
  let out = "";
  let pos = 0;
  for (const mt of matches) {
    if (mt.start < pos) continue;
    out += escapeHtml(code.slice(pos, mt.start));
    out += '<span class="tok-' + mt.cls + '">' + escapeHtml(mt.text) + "</span>";
    pos = mt.end;
  }
  out += escapeHtml(code.slice(pos));
  return out;
}

function inline(text) {
  let s = escapeHtml(text);
  s = s.replace(/`([^`]+)`/g, "<code>$1</code>");
  s = s.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  s = s.replace(/\*([^*]+)\*/g, "<em>$1</em>");
  s = s.replace(
    /!\[([^\]]*)\]\(((?:https?:\/\/|\/|data:)[^)]+)\)/g,
    '<span class="chat-image-wrap"><img class="chat-image" src="$2" alt="$1" />' +
    '<a class="image-download" href="$2" download="$1" target="_blank" rel="noopener">⬇ Download</a></span>'
  );
  s = s.replace(/\[([^\]]+)\]\(((?:https?:\/\/|\/)[^)]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');
  return s;
}

function renderText(raw) {
  if (!raw.trim()) return "";
  let html = "";
  let listOpen = false;
  const closeList = () => {
    if (listOpen) { html += "</ul>"; listOpen = false; }
  };
  for (const line of raw.split("\n")) {
    const t = line.trim();
    if (!t) { closeList(); continue; }
    if (/^[-*]\s+/.test(t)) {
      if (!listOpen) { html += "<ul>"; listOpen = true; }
      html += "<li>" + inline(t.replace(/^[-*]\s+/, "")) + "</li>";
      continue;
    }
    closeList();
    if (/^#{1,4}\s+/.test(t)) {
      const level = t.match(/^#+/)[0].length;
      html += "<h" + level + ">" + inline(t.replace(/^#+\s+/, "")) + "</h" + level + ">";
    } else if (/^>\s?/.test(t)) {
      html += "<blockquote>" + inline(t.replace(/^>\s?/, "")) + "</blockquote>";
    } else {
      html += "<p>" + inline(t) + "</p>";
    }
  }
  closeList();
  return html;
}

function renderCode(lang, code) {
  const body = code.replace(/\n$/, "");
  const lines = body.split("\n").map((line, i) => {
    return (
      '<span class="code-line"><span class="ln">' + (i + 1) + "</span>" +
      '<span class="lc">' + (highlight(line) || "&nbsp;") + "</span></span>"
    );
  }).join("");
  return (
    '<div class="code-block"><div class="code-head">' +
    '<span class="code-lang">' + escapeHtml(lang || "code") + "</span>" +
    '<button class="copy-btn" type="button" data-code="' + encodeURIComponent(body) + '">⧉ Copy</button>' +
    "</div><pre><code>" + lines + "</code></pre></div>"
  );
}

function renderMarkdown(text) {
  if (!text) return "";
  const parts = [];
  const fence = /```([\w+-]*)\n?([\s\S]*?)```/g;
  let last = 0;
  let m;
  while ((m = fence.exec(text)) !== null) {
    parts.push({ code: false, value: text.slice(last, m.index) });
    parts.push({ code: true, lang: m[1], value: m[2] });
    last = m.index + m[0].length;
  }
  parts.push({ code: false, value: text.slice(last) });
  return parts.map((p) => (p.code ? renderCode(p.lang, p.value) : renderText(p.value))).join("");
}

/* ---------------- messages ---------------- */

function buildMessage(msg) {
  const wrap = document.createElement("div");
  wrap.className = "message " + msg.role;

  const avatar = document.createElement("div");
  avatar.className = "avatar";
  avatar.textContent = msg.role === "user" ? "YOU" : "AI";

  const body = document.createElement("div");
  body.className = "message-body";
  const content = document.createElement("div");
  content.className = "content";
  content.innerHTML = renderMarkdown(msg.content);
  body.appendChild(content);

  if (msg.role === "assistant") {
    const actions = document.createElement("div");
    actions.className = "msg-actions";
    actions.innerHTML = '<button class="regen-btn" type="button" title="Generate this answer again">↻ Regenerate</button>';
    body.appendChild(actions);
  }

  wrap.appendChild(avatar);
  wrap.appendChild(body);
  return { wrap, content };
}

function buildEmpty() {
  const el = document.createElement("div");
  el.className = "empty";
  el.innerHTML =
    '<div class="empty-mark">&lt;/&gt;</div>' +
    "<h2>What are we building?</h2>" +
    "<p>Ask for code, debugging help, explanations, or reviews. Everything runs on free AI providers — no subscription required.</p>" +
    '<div class="suggestions">' +
    '<button class="suggestion" data-prompt="Write a Python function that validates an email address">Write a Python function…</button>' +
    '<button class="suggestion" data-prompt="Explain this error and how to fix it: TypeError: Cannot read properties of undefined">Explain an error…</button>' +
    '<button class="suggestion" data-prompt="Review this code for bugs and suggest improvements">Review my code…</button>' +
    '<button class="suggestion" data-prompt="Write a SQL query to find duplicate email addresses in a users table">Write a SQL query…</button>' +
    "</div>";
  return el;
}

function renderMessages() {
  els.messages.innerHTML = "";
  if (!state.messages.length) {
    els.messages.appendChild(buildEmpty());
    return;
  }
  for (const msg of state.messages) els.messages.appendChild(buildMessage(msg).wrap);
  scrollToBottom();
}

function renderSteps(msg) {
  if (!msg.steps || !msg.steps.length) return "";
  const items = msg.steps
    .map((step) => {
      const text = typeof step === "string" ? step : step.text || "";
      return '<div class="step-item"><span class="step-dot"></span><span>' + escapeHtml(text) + "</span></div>";
    })
    .join("");
  const open = state.streaming ? " open" : "";
  const label = state.streaming ? "Working…" : "Steps (" + msg.steps.length + ")";
  return '<details class="thinking-steps"' + open + "><summary>" + label + "</summary>" + items + "</details>";
}

function updateBubble(contentEl, msg) {
  contentEl.innerHTML =
    renderSteps(msg) +
    renderMarkdown(msg.content) +
    (state.streaming ? '<span class="cursor"></span>' : "");
  scrollToBottom();
}

function setStreaming(on) {
  state.streaming = on;
  els.send.disabled = on;
  els.input.disabled = on;
  els.app.classList.toggle("streaming", on);
  if (!on) els.input.focus();
}

/* ---------------- settings + persistence ---------------- */

function saveSettings() {
  localStorage.setItem(SETTINGS_KEY, JSON.stringify({
    agent: state.agent,
    provider: state.provider,
    model: state.model,
    temperature: els.temperature.value,
    useTools: els.useTools.checked,
    systemPrompt: els.systemPrompt.value,
    context: els.context.value,
  }));
}

function loadSettings() {
  try {
    const s = JSON.parse(localStorage.getItem(SETTINGS_KEY) || "{}");
    if (s.agent) state.agent = s.agent;
    els.agent.value = state.agent;
    if (s.provider) state.provider = s.provider;
    state.model = s.model || "";
    if (s.temperature) els.temperature.value = s.temperature;
    els.tempVal.textContent = els.temperature.value;
    els.useTools.checked = s.useTools !== false;
    els.systemPrompt.value = s.systemPrompt || DEFAULT_SYSTEM;
    els.context.value = s.context || "";
  } catch (_) {
    els.systemPrompt.value = DEFAULT_SYSTEM;
  }
}

function sessionId() {
  return Date.now().toString(36) + Math.random().toString(36).slice(2, 7);
}

function loadChatRaw() {
  try {
    const saved = JSON.parse(localStorage.getItem(CHAT_KEY) || "[]");
    return Array.isArray(saved)
      ? saved.filter((m) => m.role && m.content !== undefined)
      : [];
  } catch (_) {
    return [];
  }
}

function saveSessions() {
  localStorage.setItem(SESSIONS_KEY, JSON.stringify(state.sessions.slice(-30)));
}

function loadSessions() {
  try {
    const saved = JSON.parse(localStorage.getItem(SESSIONS_KEY) || "[]");
    state.sessions = Array.isArray(saved) ? saved : [];
  } catch (_) {
    state.sessions = [];
  }
  if (!state.sessions.length) {
    const old = loadChatRaw();
    if (old.length) {
      state.sessions.push({
        id: sessionId(),
        title: (old.find((m) => m.role === "user")?.content || "Chat").slice(0, 42),
        created_at: Date.now(),
        updated_at: Date.now(),
        messages: old.slice(-80),
      });
      saveSessions();
    }
  }
  const current =
    state.sessions.find((s) => s.id === state.currentSessionId) ||
    state.sessions[state.sessions.length - 1];
  state.currentSessionId = current ? current.id : null;
  state.messages = current ? (current.messages || []).slice() : [];
}

function saveChat() {
  localStorage.setItem(CHAT_KEY, JSON.stringify(state.messages.slice(-80)));
  let session = state.sessions.find((s) => s.id === state.currentSessionId);
  if (!session) {
    if (!state.messages.length) return;
    session = {
      id: sessionId(),
      title: (state.messages[0]?.content || "Chat").slice(0, 42),
      created_at: Date.now(),
      updated_at: Date.now(),
      messages: [],
    };
    state.sessions.push(session);
    state.currentSessionId = session.id;
  }
  session.messages = state.messages.slice(-80);
  session.updated_at = Date.now();
  if (state.messages.length && (!session.title || session.title === "New conversation")) {
    session.title = state.messages[0].content.slice(0, 42);
  }
  saveSessions();
}

function renderHistory() {
  els.historyList.innerHTML = "";
  const sorted = [...state.sessions].sort(
    (a, b) => (b.updated_at || 0) - (a.updated_at || 0)
  );
  if (!sorted.length) {
    els.historyList.innerHTML = '<div class="info-empty">No conversations yet</div>';
    return;
  }
  for (const item of sorted) {
    const row = document.createElement("div");
    row.className = "info-item";

    const open = document.createElement("button");
    open.className = "history-open";
    open.type = "button";
    open.textContent = item.title || "Chat";
    open.title = item.title || "Chat";
    open.addEventListener("click", () => {
      state.currentSessionId = item.id;
      state.messages = (item.messages || []).slice();
      renderMessages();
      renderHistory();
      els.chatTitle.textContent = item.title || "New conversation";
      autoGrow();
    });

    const del = document.createElement("button");
    del.className = "x";
    del.type = "button";
    del.textContent = "×";
    del.title = "Delete conversation";
    del.addEventListener("click", () => {
      state.sessions = state.sessions.filter((s) => s.id !== item.id);
      if (state.currentSessionId === item.id) {
        const next = state.sessions[state.sessions.length - 1];
        state.currentSessionId = next ? next.id : null;
        state.messages = next ? (next.messages || []).slice() : [];
      }
      saveSessions();
      saveChat();
      renderMessages();
      renderHistory();
    });

    row.appendChild(open);
    row.appendChild(del);
    els.historyList.appendChild(row);
  }
}

/* ---------------- provider controls ---------------- */

function populateProviders() {
  els.provider.innerHTML = "";
  for (const [key, cfg] of Object.entries(state.providers)) {
    const option = document.createElement("option");
    option.value = key;
    option.textContent = cfg.label;
    els.provider.appendChild(option);
  }
  const wanted = state.providers[state.provider] ? state.provider : Object.keys(state.providers)[0];
  els.provider.value = wanted;
  state.provider = wanted;
  updateModelOptions();
}

function updateModelOptions() {
  const cfg = state.providers[state.provider];
  if (!cfg) return;
  els.modelOptions.innerHTML = "";
  for (const model of cfg.models) {
    const option = document.createElement("option");
    option.value = model;
    els.modelOptions.appendChild(option);
  }
  // Drop stale built-in models (e.g. ones removed from a free tier) but keep
  // custom values the user typed for providers that support them.
  if (state.provider === "pollinations" && !cfg.models.includes(state.model)) {
    state.model = cfg.defaultModel;
  }
  if (!state.model) state.model = cfg.defaultModel;
  els.model.value = state.model;

  els.keyWrap.classList.toggle("hidden", !cfg.needsKey);
  if (cfg.needsKey) {
    els.keyLink.href = KEY_LINKS[state.provider] || "#";
    els.keyLink.textContent = cfg.keyConfigured
      ? "Key found in backend/.env (or paste another) →"
      : "Get a free key →";
  }
  els.providerBadge.textContent = state.provider + " · " + state.model;
  els.status.textContent = "Ready · " + cfg.label;
  els.statusDot.className = "status-dot ok";
  if (state.messages.length) els.chatTitle.textContent = state.messages[0].content.slice(0, 42);
  saveSettings();
}

/* ---------------- chat ---------------- */

function handleSSEChunk(chunk, msg, contentEl) {
  const line = chunk.split("\n").find((l) => l.startsWith("data:"));
  if (!line) return;
  const data = line.slice(5).trim();
  if (!data || data === "[DONE]") return;
  let event;
  try { event = JSON.parse(data); } catch (_) { return; }
  if (event.type === "step") {
    msg.steps = msg.steps || [];
    msg.steps.push(event.text);
    updateBubble(contentEl, msg);
  } else if (event.type === "delta") {
    msg.content += event.text;
    updateBubble(contentEl, msg);
  } else if (event.type === "tool_confirm") {
    showToolConfirm(event, contentEl);
  } else if (event.type === "tool_call") {
    msg.content += "\n\n> 🔧 **Tool:** " + event.tool + " · " + JSON.stringify(event.arguments) + "\n";
    updateBubble(contentEl, msg);
  } else if (event.type === "tool_result") {
    msg.content += "> ✅ **Result:** " + String(event.result).replace(/[\r\n]+/g, " ") + "\n";
    updateBubble(contentEl, msg);
  } else if (event.type === "error") {
    msg.content += "\n\n> **Error:** " + event.message;
    updateBubble(contentEl, msg);
  }
}

/* A sandbox command waits for this card: the backend holds the tool call until
   the answer arrives, and treats silence as "no". */
function showToolConfirm(event, contentEl) {
  const body = contentEl.parentElement;
  const card = document.createElement("div");
  card.className = "confirm-card";
  card.innerHTML =
    '<div class="confirm-title">Run this command in the sandbox?</div>' +
    '<pre class="confirm-cmd"></pre>' +
    '<div class="confirm-actions">' +
    '<button class="confirm-approve" type="button">Run command</button>' +
    '<button class="confirm-deny" type="button">Deny</button>' +
    "</div>";
  card.querySelector(".confirm-cmd").textContent = event.command || "";
  const actions = body.querySelector(".msg-actions");
  if (actions) body.insertBefore(card, actions);
  else body.appendChild(card);
  scrollToBottom();

  const answer = async (approve) => {
    card.dataset.answered = "1";
    card.classList.add(approve ? "approved" : "denied");
    card.querySelectorAll("button").forEach((b) => { b.disabled = true; });
    const title = card.querySelector(".confirm-title");
    try {
      const res = await fetch("/api/tool/confirm", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id: event.id, approve: approve }),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({ error: res.statusText }));
        throw new Error(err.error || "Request failed with status " + res.status);
      }
      title.textContent = approve ? "Command approved" : "Command denied";
    } catch (err) {
      title.textContent = "Could not send your answer: " + err.message;
    }
  };

  card.querySelector(".confirm-approve").addEventListener("click", () => answer(true));
  card.querySelector(".confirm-deny").addEventListener("click", () => answer(false));
}

async function send() {
  const text = els.input.value.trim();
  if (!text || state.streaming) return;

  const context = els.context.value.trim();
  const content = context
    ? text + "\n\n---\n**Context:**\n```\n" + context + "\n```"
    : text;

  state.messages.push({ role: "user", content });
  els.input.value = "";
  autoGrow();
  els.messages.innerHTML = "";
  for (const msg of state.messages) els.messages.appendChild(buildMessage(msg).wrap);
  scrollToBottom();

  await streamAssistant();
}

async function regenerate() {
  if (state.streaming) return;
  const last = state.messages[state.messages.length - 1];
  if (!last || last.role !== "assistant") return;
  state.messages.pop();
  renderMessages();
  await streamAssistant();
}

async function streamAssistant() {
  const assistantMsg = { role: "assistant", content: "" };
  state.messages.push(assistantMsg);
  els.messages.appendChild(buildMessage(assistantMsg).wrap);
  const lastContent = els.messages.lastElementChild.querySelector(".content");

  setStreaming(true);
  els.status.textContent = "Generating…";

  const payload = {
    messages: state.messages.slice(0, -1).map((m) => ({ role: m.role, content: m.content })),
    agent: els.agent.value,
    provider: state.provider,
    model: state.model,
    apiKey: els.apiKey.value.trim() || null,
    systemPrompt: els.systemPrompt.value.trim() || DEFAULT_SYSTEM,
    temperature: parseFloat(els.temperature.value),
    use_tools: els.useTools.checked,
    attachments: state.attachments.slice(),
    images: state.images.slice(),
  };

  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (res.status === 401) { location.replace("/login"); return; }
    if (!res.ok) {
      const err = await res.json().catch(() => ({ error: res.statusText }));
      throw new Error(err.error || "Request failed with status " + res.status);
    }
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let idx;
      while ((idx = buffer.indexOf("\n\n")) !== -1) {
        const chunk = buffer.slice(0, idx);
        buffer = buffer.slice(idx + 2);
        handleSSEChunk(chunk, assistantMsg, lastContent);
      }
    }
    if (!assistantMsg.content) assistantMsg.content = "*(No response returned.)*";
  } catch (err) {
    assistantMsg.content += "\n\n> **Error:** " + err.message;
    els.status.textContent = "Request failed";
    els.statusDot.className = "status-dot err";
  } finally {
    setStreaming(false);
    els.messages.querySelectorAll(".confirm-card:not([data-answered])").forEach((card) => {
      card.dataset.answered = "1";
      card.querySelectorAll("button").forEach((b) => { b.disabled = true; });
      card.querySelector(".confirm-title").textContent =
        "No answer sent — the command was not run";
    });
    updateBubble(lastContent, assistantMsg);
    state.attachments = [];
    state.images = [];
    renderAttachments();
    saveChat();
    renderHistory();
    if (state.messages.length === 2) {
      els.chatTitle.textContent = state.messages[0].content.slice(0, 42);
    }
    els.status.textContent = "Ready · " + (state.providers[state.provider]?.label || "");
    els.statusDot.className = "status-dot ok";
  }
}

function exportChat() {
  if (!state.messages.length) return;
  const lines = ["# CodePilot conversation", ""];
  for (const m of state.messages) {
    lines.push("## " + (m.role === "user" ? "You" : "Assistant"), "", m.content, "");
  }
  const blob = new Blob([lines.join("\n")], { type: "text/markdown" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "codepilot-chat.md";
  a.click();
  URL.revokeObjectURL(url);
}

/* ---------------- events + init ---------------- */

function bindEvents() {
  els.provider.addEventListener("change", () => {
    state.provider = els.provider.value;
    state.model = "";
    updateModelOptions();
  });
  els.model.addEventListener("change", () => {
    state.model = els.model.value;
    els.providerBadge.textContent = state.provider + " · " + state.model;
    saveSettings();
  });
  els.temperature.addEventListener("input", () => {
    els.tempVal.textContent = els.temperature.value;
    saveSettings();
  });
  els.memoryAdd.addEventListener("click", async () => {
    const fact = els.memoryInput.value.trim();
    if (!fact) return;
    const res = await fetch("/api/memory", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ fact }),
    });
    if (res.ok) { els.memoryInput.value = ""; loadMemory(); }
  });
  els.memoryClear.addEventListener("click", async () => {
    await fetch("/api/memory", { method: "DELETE" });
    loadMemory();
  });
  els.taskAdd.addEventListener("click", async () => {
    const prompt = els.taskPrompt.value.trim();
    if (!prompt) return;
    const res = await fetch("/api/tasks", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        prompt,
        interval_seconds: parseInt(els.taskInterval.value, 10),
      }),
    });
    if (res.ok) { els.taskPrompt.value = ""; loadTasks(); }
  });

  els.agent.addEventListener("change", () => {
    state.agent = els.agent.value;
    saveSettings();
  });
  els.useTools.addEventListener("change", saveSettings);
  els.systemPrompt.addEventListener("change", saveSettings);
  els.context.addEventListener("change", saveSettings);
  els.apiKey.addEventListener("change", saveSettings);

  els.attachBtn.addEventListener("click", () => els.fileInput.click());
  els.fileInput.addEventListener("change", () => {
    const files = Array.from(els.fileInput.files || []);
    for (const file of files) {
      if (file.type.startsWith("image/")) {
        const reader = new FileReader();
        reader.onload = () => {
          const data = String(reader.result || "").split(",")[1] || "";
          if (data) state.images.push({ name: file.name, data, mime: file.type || "image/png" });
          renderAttachments();
        };
        reader.readAsDataURL(file);
      } else {
        const reader = new FileReader();
        reader.onload = () => {
          state.attachments.push({
            name: file.name,
            content: String(reader.result || "").slice(0, 20000),
          });
          renderAttachments();
        };
        reader.readAsText(file);
      }
    }
    els.fileInput.value = "";
  });

  els.send.addEventListener("click", send);
  els.input.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); }
  });
  els.input.addEventListener("input", autoGrow);

  els.exportChat.addEventListener("click", exportChat);
  els.logoutBtn.addEventListener("click", async () => {
    await fetch("/api/logout", { method: "POST" });
    location.replace("/login");
  });
  els.newChat.addEventListener("click", () => {
    if (state.streaming) return;
    state.currentSessionId = sessionId();
    state.sessions.push({
      id: state.currentSessionId,
      title: "New conversation",
      created_at: Date.now(),
      updated_at: Date.now(),
      messages: [],
    });
    state.messages = [];
    state.attachments = [];
    state.images = [];
    renderAttachments();
    saveSessions();
    saveChat();
    renderMessages();
    renderHistory();
    els.chatTitle.textContent = "New conversation";
    els.input.focus();
  });

  const isMobile = () => window.matchMedia("(max-width: 760px)").matches;
  const sidebarOpen = () => isMobile()
    ? els.app.classList.contains("sidebar-open")
    : !els.app.classList.contains("sidebar-collapsed");
  const toggleSidebar = () => {
    const open = !sidebarOpen();
    if (isMobile()) {
      els.app.classList.toggle("sidebar-open", open);
    } else {
      els.app.classList.toggle("sidebar-collapsed", !open);
    }
  };
  els.menuBtn.addEventListener("click", toggleSidebar);
  els.sidebarToggle.addEventListener("click", toggleSidebar);

  if (window.matchMedia("(display-mode: standalone)").matches) {
    els.installBtn.classList.add("hidden");
  }
  window.addEventListener("beforeinstallprompt", (e) => {
    e.preventDefault();
    state.deferredPrompt = e;
    els.installBtn.classList.remove("hidden");
  });
  els.installBtn.addEventListener("click", async () => {
    if (!state.deferredPrompt) return;
    state.deferredPrompt.prompt();
    await state.deferredPrompt.userChoice;
    state.deferredPrompt = null;
    els.installBtn.classList.add("hidden");
  });

  els.themeBtn.addEventListener("click", () => {
    const next = document.documentElement.dataset.theme === "light" ? "dark" : "light";
    applyTheme(next);
    try { localStorage.setItem(THEME_KEY, next); } catch (_) {}
  });

  els.messages.addEventListener("click", async (e) => {
    const regen = e.target.closest(".regen-btn");
    if (regen) { regenerate(); return; }

    const btn = e.target.closest(".copy-btn");
    if (!btn) return;
    const code = decodeURIComponent(btn.dataset.code || "");
    try {
      await navigator.clipboard.writeText(code);
      btn.textContent = "✓ Copied!";
    } catch (_) {
      const ta = document.createElement("textarea");
      ta.value = code;
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      ta.remove();
      btn.textContent = "✓ Copied!";
    }
    setTimeout(() => { btn.textContent = "⧉ Copy"; }, 1500);
  });

  els.messages.addEventListener("click", (e) => {
    const suggestion = e.target.closest(".suggestion");
    if (!suggestion) return;
    els.input.value = suggestion.dataset.prompt || "";
    autoGrow();
    els.input.focus();
  });
}

async function init() {
  initTheme();
  loadSettings();
  bindEvents();
  try {
    const res = await fetch("/api/providers");
    if (res.status === 401) { location.replace("/login"); return; }
    state.providers = await res.json();
    populateProviders();
  } catch (_) {
    els.status.textContent = "Server unavailable";
    els.statusDot.className = "status-dot err";
  }
  loadSessions();
  renderMessages();
  renderHistory();
  if (state.messages.length) {
    els.chatTitle.textContent = state.messages[0].content.slice(0, 42);
  }
  renderAttachments();
  loadMemory();
  loadTasks();
  autoGrow();
  els.input.focus();
}

init();
