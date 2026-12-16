/* Jarvis local console — vanilla, no build step, no external assets. */
(() => {
  "use strict";

  const $ = (sel) => document.querySelector(sel);
  const state = {
    agents: [],
    byKey: new Map(),
    selected: null,
    pending: false,
    trace: [],
  };

  const transcript = $("#transcript");
  const emptyState = $("#empty-state");
  const composer = $("#composer");
  const prompt = $("#prompt");
  const sendButton = $("#send");
  const chips = $("#chips");
  const agentList = $("#agent-list");
  const weatherCard = $("#weather-card");
  const traceEl = $("#trace");
  const statusPill = $("#status-pill");

  /* ------------------------------------------------------------- helpers */
  const escape = (value) =>
    String(value).replace(/[&<>"']/g, (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])
    );

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function nowLabel() {
    return new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  }

  async function getJSON(url) {
    const response = await fetch(url, { headers: { Accept: "application/json" } });
    if (!response.ok) throw new Error(`${url} → ${response.status}`);
    return response.json();
  }

  /* --------------------------------------------------------------- roster */
  function renderAgents(agents) {
    agentList.textContent = "";
    weatherCard.textContent = "";
    state.byKey = new Map(agents.map((agent) => [agent.key, agent]));

    for (const agent of agents) {
      const card = el("button", "agent-card");
      card.type = "button";
      card.dataset.key = agent.key;
      card.style.setProperty("--accent", agent.accent);
      card.innerHTML = `
        <span class="agent-glyph" aria-hidden="true"><span class="glyph-mark">${escape(agent.glyph)}</span></span>
        <span class="agent-body">
          <span class="agent-name">${escape(agent.name)}</span>
          <span class="agent-role">${escape(agent.role)}</span>
        </span>
        <span class="status-dot ${agent.status}" title="${escape(agent.status)}" aria-label="${escape(agent.status)}"></span>`;
      card.addEventListener("click", () => selectAgent(agent.key));
      agentList.appendChild(card);
    }

    const weather = agents.find((agent) => agent.key === "weather");
    if (weather) {
      weatherCard.innerHTML = `
        <span class="agent-glyph" aria-hidden="true"><span class="glyph-mark">${escape(weather.glyph)}</span></span>
        <div class="agent-body">
          <span class="agent-name">${escape(weather.name)}</span>
          <span class="agent-role">${escape(weather.role)} · ${escape(weather.subtitle || "")}</span>
        </div>`;
    }
    $("#agent-count").textContent = `${agents.length} specialists`;
  }

  function selectAgent(key) {
    state.selected = key;
    for (const card of agentList.querySelectorAll(".agent-card")) {
      card.classList.toggle("is-active", card.dataset.key === key);
    }
    const agent = state.byKey.get(key);
    if (agent) {
      prompt.placeholder = `Ask ${agent.name}…`;
      renderChips(agent.examples, agent.name);
    }
  }

  function renderChips(items, label) {
    chips.textContent = "";
    if (!items || !items.length) return;
    const labelNode = el("span", "label", label ? `${label} · try` : "Try");
    chips.appendChild(labelNode);
    for (const example of items) {
      const button = el("button", "chip", example);
      button.type = "button";
      button.addEventListener("click", () => {
        prompt.value = example;
        prompt.focus();
        autoGrow();
      });
      chips.appendChild(button);
    }
  }

  /* -------------------------------------------------------------- messages */
  function clearEmptyState() {
    if (emptyState && emptyState.parentNode) emptyState.remove();
  }

  function addMessage({ role, text, agent, intent, elapsed, sources, failed }) {
    clearEmptyState();
    const wrapper = el("div", `msg ${role}`);
    wrapper.style.setProperty("--accent", agent ? agent.accent : "#8fa0b5");
    const avatar = el("div", "avatar", role === "user" ? "→" : agent ? agent.glyph : "·");
    avatar.setAttribute("aria-hidden", "true");
    const body = el("div", "msg-body");
    const head = el("div", "msg-head");
    if (role === "assistant") {
      head.appendChild(el("span", "who", agent ? agent.name : "Jarvis"));
      if (intent) head.appendChild(el("span", "intent", intent));
      if (elapsed !== undefined) head.appendChild(el("span", "", `${elapsed} ms`));
      head.appendChild(el("span", "", nowLabel()));
    }
    body.appendChild(head);

    const bubble = el("div", "bubble");
    bubble.textContent = text;
    if (failed) bubble.style.borderLeftColor = "var(--danger)";
    body.appendChild(bubble);

    if (sources && sources.length) {
      const links = el("div", "sources");
      for (const source of sources.slice(0, 3)) {
        const link = el("a", "", source);
        link.href = source;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        links.appendChild(link);
      }
      body.appendChild(links);
    }

    wrapper.append(avatar, body);
    transcript.appendChild(wrapper);
    scrollToEnd();
    return wrapper;
  }

  function addTyping(agent) {
    clearEmptyState();
    const wrapper = el("div", "msg assistant typing");
    wrapper.style.setProperty("--accent", agent ? agent.accent : "#8fa0b5");
    wrapper.append(el("div", "avatar", agent ? agent.glyph : "·"));
    const body = el("div", "msg-body");
    body.appendChild(el("div", "msg-head"));
    const bubble = el("div", "bubble");
    bubble.append(el("span"), el("span"), el("span"));
    body.appendChild(bubble);
    wrapper.appendChild(body);
    transcript.appendChild(wrapper);
    scrollToEnd();
    return wrapper;
  }

  function scrollToEnd() {
    transcript.scrollTop = transcript.scrollHeight;
  }

  /* ---------------------------------------------------------------- trace */
  function renderTrace(entries) {
    state.trace = entries;
    traceEl.textContent = "";
    if (!entries.length) {
      traceEl.appendChild(el("p", "trace-empty", "No delegations yet. Commands you run will appear here."));
      return;
    }
    for (const entry of entries) {
      const row = el("div", "trace-row");
      const agent = state.byKey.get(entry.specialist);
      const bar = el("span", "bar");
      bar.style.background = agent ? agent.accent : "var(--faint)";
      const what = el("span", "what");
      const specialist = el("em", "", entry.specialist || "—");
      what.append(specialist);
      if (entry.intent) what.append(document.createTextNode(` · ${entry.intent}`));
      const when = el("span", "when", new Date(entry.ts).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" }));
      row.append(bar, what, when);
      traceEl.prepend(row);
      while (traceEl.children.length > 40) traceEl.lastChild.remove();
    }
  }

  async function refreshTrace() {
    try {
      const entries = await getJSON("/api/audit?limit=24");
      renderTrace(entries);
    } catch {
      /* trace is supplementary; ignore transient failures */
    }
  }

  /* ------------------------------------------------------------ exchange */
  async function send(text) {
    const trimmed = text.trim();
    if (!trimmed || state.pending) return;
    state.pending = true;
    sendButton.disabled = true;
    prompt.value = "";
    autoGrow();

    addMessage({ role: "user", text: trimmed });
    const typing = addTyping(null);

    try {
      const response = await fetch("/api/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify({ text: trimmed }),
      });
      if (!response.ok) throw new Error(`request failed (${response.status})`);
      const payload = await response.json();
      typing.remove();
      const agent = state.byKey.get(payload.specialist);
      addMessage({
        role: "assistant",
        text: payload.text,
        agent,
        intent: payload.intent,
        elapsed: payload.elapsed_ms,
        sources: payload.sources,
        failed: !payload.ok,
      });
      if (agent) {
        for (const card of agentList.querySelectorAll(".agent-card")) {
          if (card.dataset.key === agent.key) {
            card.classList.add("is-active");
            setTimeout(() => card.classList.remove("is-active"), 1600);
          }
        }
      }
      refreshTrace();
    } catch (error) {
      typing.remove();
      addMessage({
        role: "assistant",
        text: `Could not reach the local console: ${error.message}`,
        failed: true,
      });
    } finally {
      state.pending = false;
      sendButton.disabled = false;
      prompt.focus();
    }
  }

  /* ---------------------------------------------------------------- boot */
  function autoGrow() {
    prompt.style.height = "auto";
    prompt.style.height = `${Math.min(prompt.scrollHeight, 160)}px`;
  }

  async function boot() {
    try {
      const agents = await getJSON("/api/agents");
      renderAgents(agents);
      statusPill.innerHTML = '<span class="dot"></span>local · ready';
      prompt.focus();
    } catch {
      statusPill.textContent = "offline";
    }
    refreshTrace();
    setInterval(refreshTrace, 2500);
  }

  /* --------------------------------------------------------------- events */
  composer.addEventListener("submit", (event) => {
    event.preventDefault();
    send(prompt.value);
  });

  prompt.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      send(prompt.value);
    }
  });

  prompt.addEventListener("input", autoGrow);

  document.addEventListener("keydown", (event) => {
    if (event.key === "/" && document.activeElement !== prompt) {
      event.preventDefault();
      prompt.focus();
    }
  });

  const themeToggle = $("#theme-toggle");
  const stored = (() => {
    try {
      return localStorage.getItem("jarvis-theme");
    } catch {
      return null;
    }
  })();
  if (stored) document.documentElement.dataset.theme = stored;
  themeToggle.addEventListener("click", () => {
    const next = document.documentElement.dataset.theme === "light" ? "dark" : "light";
    document.documentElement.dataset.theme = next;
    try {
      localStorage.setItem("jarvis-theme", next);
    } catch {
      /* storage may be unavailable; theme still applies for this session */
    }
  });

  boot();
})();
