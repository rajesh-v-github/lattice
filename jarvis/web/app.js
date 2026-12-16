/* Jarvis local console — vanilla JS, no build step, no external assets. */
(() => {
  "use strict";

  if ("scrollRestoration" in history) history.scrollRestoration = "manual";
  const $ = (sel) => document.querySelector(sel);
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  const state = {
    agents: [],
    byKey: new Map(),
    selected: null,
    pending: false,
    coreState: "idle",
    lastSpecialist: null,
    agentState: new Map(),
    telemetry: { cpu: [], memory: null, disk: null, battery: null },
    recording: false,
    mediaRecorder: null,
    audioChunks: [],
    speak: false,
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
  const core = $("#core");
  const stateLabel = $("#state-label");
  const stateMessage = $("#state-message");
  const stage = $(".stage");
  const ptp = $("#ptt");
  const ptpLabel = $("#ptt-label");
  const speakToggle = $("#speak-toggle");
  const palette = $("#palette");
  const paletteBackdrop = $("#palette-backdrop");
  const paletteInput = $("#palette-input");
  const paletteList = $("#palette-list");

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

  /* ------------------------------------------------------------- core state */
  const STATE_COPY = {
    idle: ["idle", "Ready. Ask a question or issue a command."],
    listening: ["listening", "Recording — speak your command, then stop."],
    thinking: ["thinking", "Routing your request through the specialists…"],
    executing: ["executing", "Running the command and preparing the reply."],
    error: ["error", "Something went wrong. Review the message below."],
  };

  function setCoreState(next, messageOverride) {
    state.coreState = next;
    core.dataset.state = next;
    stage.dataset.live = next === "listening" || next === "thinking";
    const [label, message] = STATE_COPY[next];
    stateLabel.textContent = label;
    stateMessage.textContent = messageOverride || message;
  }

  /* --------------------------------------------------------------- roster */
  function renderAgents(agents) {
    agentList.textContent = "";
    weatherCard.textContent = "";
    state.byKey = new Map(agents.map((agent) => [agent.key, agent]));
    state.agentState.clear();

    for (const agent of agents) {
      const card = el("div", "agent-card");
      card.dataset.key = agent.key;
      card.style.setProperty("--accent", agent.accent);
      card.tabIndex = 0;
      card.setAttribute("role", "button");
      card.setAttribute("aria-expanded", "false");
      card.innerHTML = `
        <span class="agent-glyph" aria-hidden="true"><span class="glyph-mark">${escape(agent.glyph)}</span></span>
        <span class="agent-body">
          <span class="agent-name">${escape(agent.name)}</span>
          <span class="agent-role">${escape(agent.role)}</span>
        </span>
        <span class="agent-meta">
          <span class="status-pill ${agent.status === "ready" ? "" : "needs"}">${escape(agent.status)}</span>
          <span class="agent-time"></span>
          <button class="detail-toggle" type="button" aria-label="Toggle details for ${escape(agent.name)}">▾</button>
        </span>
        <span class="agent-detail">
          <p>${escape(agent.blurb)}</p>
          <div class="detail-examples">${agent.examples.map((ex) => `<span>${escape(ex)}</span>`).join("")}</div>
        </span>`;
      card.addEventListener("click", () => selectAgent(agent.key));
      card.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          selectAgent(agent.key);
        }
      });
      const toggle = card.querySelector(".detail-toggle");
      toggle.addEventListener("click", (event) => {
        event.stopPropagation();
        const open = card.classList.toggle("is-open");
        toggle.setAttribute("aria-expanded", String(open));
        card.setAttribute("aria-expanded", String(open));
      });
      agentList.appendChild(card);
    }

    const weather = agents.find((agent) => agent.key === "weather");
    if (weather) {
      weatherCard.innerHTML = `
        <span class="agent-glyph" aria-hidden="true"><span class="glyph-mark">${escape(weather.glyph)}</span></span>
        <div class="agent-body">
          <span class="agent-name">${escape(weather.name)}</span>
          <span class="agent-role">${escape(weather.role)} · ${escape(weather.subtitle || "")}</span>
        </div>
        <span class="status-pill">keyless</span>`;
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
    chips.appendChild(el("span", "label", label ? `${label} · try` : "Try"));
    for (const example of items) {
      const button = el("button", "chip", example);
      button.type = "button";
      button.addEventListener("click", () => {
        prompt.value = example;
        prompt.focus({ preventScroll: true });
        autoGrow();
      });
      chips.appendChild(button);
    }
  }

  /* ------------------------------------------------------------ agent state */
  function markAgent(agentKey, status, intent, elapsedMs) {
    if (!agentKey) return;
    state.agentState.set(agentKey, {
      status,
      intent,
      since: Date.now(),
      elapsedMs,
    });
    for (const card of agentList.querySelectorAll(".agent-card")) {
      if (card.dataset.key !== agentKey) continue;
      card.classList.toggle("is-running", status === "running");
      card.classList.toggle("is-failed", status === "failed");
      const pill = card.querySelector(".status-pill");
      pill.className = `status-pill ${status}`;
      pill.textContent = status;
      const time = card.querySelector(".agent-time");
      if (time) time.textContent = status === "running" ? "running" : `${elapsedMs ?? 0} ms`;
    }
  }

  function pulseCard(agentKey, className) {
    const card = agentList.querySelector(`.agent-card[data-key="${agentKey}"]`);
    if (!card) return;
    card.classList.remove(className);
    void card.offsetWidth;
    card.classList.add(className);
    setTimeout(() => card.classList.remove(className), 1400);
  }

  /* ------------------------------------------------------------ messages */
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

    const bubble = el("div", `bubble${failed ? " failed" : ""}`);
    bubble.textContent = text;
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

  function addTyping() {
    clearEmptyState();
    const wrapper = el("div", "msg assistant typing");
    wrapper.style.setProperty("--accent", "#8fa0b5");
    wrapper.append(el("div", "avatar", "·"));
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

  function addSystemNote(text) {
    clearEmptyState();
    const note = el("div", "system-note", text);
    transcript.appendChild(note);
    scrollToEnd();
    return note;
  }

  function scrollToEnd() {
    transcript.scrollTop = transcript.scrollHeight;
  }

  /* ---------------------------------------------------------------- trace */
  function renderTrace(entries) {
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
      what.append(el("em", "", entry.specialist || "—"));
      if (entry.intent) what.append(document.createTextNode(` · ${entry.intent}`));
      const when = el("span", "when", new Date(entry.ts).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" }));
      row.append(bar, what, when);
      traceEl.prepend(row);
      while (traceEl.children.length > 40) traceEl.lastChild.remove();
    }
  }

  async function refreshTrace() {
    try {
      renderTrace(await getJSON("/api/audit?limit=24"));
    } catch {
      /* trace is supplementary */
    }
  }

  /* -------------------------------------------------------------- telemetry */
  function pushSample(value) {
    state.telemetry.cpu.push(value);
    if (state.telemetry.cpu.length > 40) state.telemetry.cpu.shift();
    const points = state.telemetry.cpu
      .map((v, i) => `${(i / 39) * 120},${28 - Math.min(v, 100) / 100 * 24}`)
      .join(" ");
    $("#cpu-line").setAttribute("points", points);
    $("#cpu-line").classList.toggle("high", value >= 80);
  }

  function setGauge(id, value, suffix = "%") {
    const el = document.getElementById(`${id}-value`);
    const bar = document.getElementById(`${id}-bar`);
    if (value === null || value === undefined) {
      if (el) el.textContent = "—";
      if (bar) bar.style.width = "0%";
      return;
    }
    if (el) el.textContent = `${Math.round(value)}${suffix}`;
    if (bar) bar.style.width = `${Math.max(0, Math.min(100, value))}%`;
  }

  async function refreshTelemetry() {
    if (document.hidden) return;
    try {
      const [system, stats] = await Promise.all([
        getJSON("/api/system"),
        getJSON("/api/stats"),
      ]);
      if (typeof system.cpu === "number") {
        pushSample(system.cpu);
        setGauge("cpu", system.cpu);
      }
      setGauge("memory", system.memory);
      setGauge("disk", system.disk_free, "%");
      setGauge("battery", system.battery, "%");
      const avg = stats.requests ? Math.round(stats.total_ms / stats.requests) : 0;
      setGauge("latency", avg, " ms");
      const req = document.getElementById("requests-value");
      if (req) req.textContent = String(stats.requests || 0);
    } catch {
      /* telemetry is supplementary */
    }
  }

  /* ---------------------------------------------------------------- send */
  async function send(text) {
    const trimmed = String(text || "").trim();
    if (!trimmed || state.pending) return;
    state.pending = true;
    sendButton.disabled = true;
    prompt.value = "";
    autoGrow();
    addMessage({ role: "user", text: trimmed });
    const typing = addTyping();
    setCoreState("thinking");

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
      const elapsed = payload.elapsed_ms;
      markAgent(payload.specialist, payload.ok ? "done" : "failed", payload.intent, elapsed);
      if (state.lastSpecialist && state.lastSpecialist !== payload.specialist && payload.specialist !== "none") {
        pulseCard(state.lastSpecialist, "is-handoff");
      }
      if (payload.specialist !== "none") state.lastSpecialist = payload.specialist;
      addMessage({
        role: "assistant",
        text: payload.text,
        agent,
        intent: payload.intent,
        elapsed,
        sources: payload.sources,
        failed: !payload.ok,
      });
      if (payload.ok) {
        setCoreState(payload.specialist === "system" ? "executing" : "idle", payload.ok ? "Reply ready." : undefined);
      } else {
        setCoreState("error");
      }
      if (payload.ok && state.speak && "speechSynthesis" in window) speak(payload.text);
      refreshTrace();
    } catch (error) {
      typing.remove();
      addMessage({ role: "assistant", text: `Could not reach the local console: ${error.message}`, failed: true });
      setCoreState("error");
    } finally {
      state.pending = false;
      sendButton.disabled = false;
      prompt.focus({ preventScroll: true });
    }
  }

  /* ------------------------------------------------------------------ voice */
  function setListening(on) {
    state.recording = on;
    ptp.setAttribute("aria-pressed", String(on));
    ptpLabel.textContent = on ? "Stop & transcribe" : "Hold to talk";
    if (on) setCoreState("listening");
    else if (!state.pending) setCoreState("idle");
  }

  async function toggleRecording() {
    if (state.recording) return stopRecording();
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      addSystemNote("Microphone capture is not available in this browser.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const chunks = [];
      state.mediaRecorder = new MediaRecorder(stream);
      state.audioChunks = chunks;
      state.mediaRecorder.ondataavailable = (event) => {
        if (event.data.size) chunks.push(event.data);
      };
      state.mediaRecorder.onstop = async () => {
        stream.getTracks().forEach((track) => track.stop());
        const blob = new Blob(chunks, { type: state.mediaRecorder.mimeType || "audio/webm" });
        if (!blob.size) {
          setListening(false);
          addSystemNote("Nothing was recorded — hold the button while speaking.");
          return;
        }
        try {
          const response = await fetch("/api/transcribe", {
            method: "POST",
            headers: { "Content-Type": blob.type || "audio/webm" },
            body: blob,
          });
          if (!response.ok) {
            const detail = (await response.text()).trim();
            throw new Error(detail ? `${response.status} — ${detail.slice(0, 180)}` : `${response.status}`);
          }
          const payload = await response.json();
          const transcript = (payload.text || "").trim();
          if (!transcript) throw new Error("the model returned no text");
          prompt.value = transcript;
          autoGrow();
          prompt.focus({ preventScroll: true });
          addSystemNote("Transcribed locally — review and send.");
        } catch (error) {
          addSystemNote(`Transcription failed: ${error.message}`);
        } finally {
          setListening(false);
        }
      };
      state.mediaRecorder.start();
      setListening(true);
    } catch (error) {
      setListening(false);
      addSystemNote(`Microphone unavailable: ${error.message}`);
    }
  }

  function stopRecording() {
    if (state.mediaRecorder && state.mediaRecorder.state !== "inactive") {
      state.mediaRecorder.stop();
    } else {
      setListening(false);
    }
  }

  function speak(text) {
    if (!("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.rate = 1;
    window.speechSynthesis.speak(utterance);
  }

  /* -------------------------------------------------------------- palette */
  function paletteItems() {
    const items = [
      { glyph: "⌘", label: "Focus command box", hint: "Jump to the prompt" },
      { glyph: "◐", label: "Toggle theme", hint: "Switch dark / light" },
      { glyph: "✕", label: "Clear conversation", hint: "Remove all messages" },
    ];
    for (const agent of state.agents) {
      for (const example of agent.examples.slice(0, 2)) {
        items.push({ glyph: agent.glyph, label: example, hint: agent.name, agent });
      }
    }
    return items;
  }

  function openPalette() {
    paletteBackdrop.hidden = false;
    paletteInput.value = "";
    renderPalette("");
    paletteInput.focus();
  }

  function closePalette() {
    paletteBackdrop.hidden = true;
    document.getElementById("palette-trigger").focus();
  }

  function renderPalette(query) {
    const q = query.trim().toLowerCase();
    const items = paletteItems().filter((item) => !q || `${item.label} ${item.hint}`.toLowerCase().includes(q));
    paletteList.textContent = "";
    if (!items.length) {
      paletteList.appendChild(el("li", "palette-empty", "No matching action."));
      return;
    }
    items.slice(0, 12).forEach((item, index) => {
      const row = el("li", "palette-item");
      row.setAttribute("role", "option");
      row.setAttribute("aria-selected", String(index === 0));
      row.dataset.index = String(index);
      row.innerHTML = `<span class="glyph">${escape(item.glyph)}</span>
        <span class="label">${escape(item.label)}</span>
        <span class="hintline">${escape(item.hint || "")}</span>`;
      row.addEventListener("click", () => runPaletteItem(item));
      paletteList.appendChild(row);
    });
  }

  function runPaletteItem(item) {
    closePalette();
    if (item.agent) {
      prompt.value = item.label;
      autoGrow();
      prompt.focus({ preventScroll: true });
      return;
    }
    if (item.label === "Toggle theme") {
      document.documentElement.dataset.theme = document.documentElement.dataset.theme === "light" ? "dark" : "light";
      return;
    }
    if (item.label === "Clear conversation") {
      transcript.textContent = "";
      transcript.appendChild(emptyState);
      state.lastSpecialist = null;
      return;
    }
    prompt.focus({ preventScroll: true });
  }

  /* -------------------------------------------------------------- utilities */
  function autoGrow() {
    prompt.style.height = "auto";
    prompt.style.height = `${Math.min(prompt.scrollHeight, 150)}px`;
  }

  function scrollToEnd() {
    transcript.scrollTop = transcript.scrollHeight;
  }

  /* ------------------------------------------------------------------ boot */
  function boot() {
    const el = $("#boot");
    const finish = () => el.classList.add("is-done");
    if (reduceMotion) return finish();
    setTimeout(finish, 1800);
    el.addEventListener("click", finish, { once: true });
  }

  /* ---------------------------------------------------------------- events */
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

  ptp.addEventListener("click", () => (state.recording ? stopRecording() : toggleRecording()));
  speakToggle.addEventListener("change", () => {
    state.speak = speakToggle.checked;
    if (state.speak && "speechSynthesis" in window) window.speechSynthesis.cancel();
  });

  $("#palette-trigger").addEventListener("click", openPalette);
  paletteBackdrop.addEventListener("click", (event) => {
    if (event.target === paletteBackdrop) closePalette();
  });
  paletteInput.addEventListener("input", () => renderPalette(paletteInput.value));
  paletteInput.addEventListener("keydown", (event) => {
    const rows = [...paletteList.querySelectorAll(".palette-item")];
    if (event.key === "Escape") {
      closePalette();
    } else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      if (!rows.length) return;
      const current = rows.findIndex((row) => row.getAttribute("aria-selected") === "true");
      const next = event.key === "ArrowDown" ? Math.min(rows.length - 1, current + 1) : Math.max(0, current - 1);
      rows.forEach((row, i) => row.setAttribute("aria-selected", String(i === next)));
      rows[next].scrollIntoView({ block: "nearest" });
    } else if (event.key === "Enter") {
      const first = paletteList.querySelector('.palette-item[aria-selected="true"]');
      if (first) runPaletteItem(paletteItems()[Number(first.dataset.index)]);
    }
  });

  document.addEventListener("keydown", (event) => {
    if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
      event.preventDefault();
      paletteBackdrop.hidden ? openPalette() : closePalette();
    }
    if (event.key === "/" && document.activeElement !== prompt && paletteBackdrop.hidden) {
      event.preventDefault();
      prompt.focus({ preventScroll: true });
    }
  });

  document.addEventListener("visibilitychange", () => {
    document.documentElement.classList.toggle("is-hidden", document.hidden);
  });

  const themeToggle = $("#theme-toggle");
  const storedTheme = (() => {
    try {
      return localStorage.getItem("jarvis-theme");
    } catch {
      return null;
    }
  })();
  if (storedTheme) document.documentElement.dataset.theme = storedTheme;
  themeToggle.addEventListener("click", () => {
    document.documentElement.dataset.theme =
      document.documentElement.dataset.theme === "light" ? "dark" : "light";
    try {
      localStorage.setItem("jarvis-theme", document.documentElement.dataset.theme);
    } catch {
      /* storage may be unavailable */
    }
  });

  /* ------------------------------------------------------------------ boot */
  boot();
  window.scrollTo(0, 0);
  (async function init() {
    try {
      const agents = await getJSON("/api/agents");
      renderAgents(agents);
      statusPill.innerHTML = '<span class="dot"></span>local · ready';
      prompt.focus({ preventScroll: true });
    } catch {
      statusPill.textContent = "offline";
      addSystemNote("Could not load the agent roster. Is the console still running?");
    }
    await refreshTelemetry();
    setInterval(refreshTelemetry, 3000);
    refreshTrace();
    setInterval(refreshTrace, 2500);
  })();
})();
