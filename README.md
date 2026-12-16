# Jarvis Local — Local-First Assistant Core

A small, local-first assistant core for Windows. This milestone proves the
skeleton everything else (email, GitHub, messaging, proactive watchers) will
hang on: **speech in → intent → policy check → OS action → spoken confirmation**,
with an audit trail of every command. On top of that core sits an
orchestrator — the "boss" layer that routes free-text requests to specialist
agents: a web-research agent, a Jyotisha (astrology) specialist, a mythology
specialist, a gaming specialist, an email specialist, a GitHub specialist, a
local health-data specialist, and a job-seeker specialist that searches public
boards for your next role.

```
┌─────────────┐   ┌──────────────┐   ┌───────────────┐   ┌─────────────┐
│ Microphone  │──▶│ Speech-to-   │──▶│ Intent engine │──▶│ Policy gate │
│ + wake word │   │ text (local) │   │ (rules + LLM) │   │ (confirm?)  │
└─────────────┘   └──────────────┘   └───────────────┘   └──────┬──────┘
                                                                 ▼
┌─────────────┐   ┌──────────────┐   ┌───────────────┐   ┌─────────────┐
│ Text-to-    │◀──│ Response text│◀──│ Windows action│◀──│ Action      │
│ speech      │   │              │   │ adapter       │   │ executor    │
└─────────────┘   └──────────────┘   └───────────────┘   └─────────────┘
                                                                 ▼
                                                     ~/.jarvis/audit.jsonl
```

Above the voice layer, the **orchestrator** decides which specialist handles
each request: system commands stay on the deterministic path, while open-ended
questions go to the Jyotisha, mythology, gaming, or research specialist.

## Quick start (Windows)

```powershell
cd jarvis-local
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m jarvis "volume down"
.venv\Scripts\python -m jarvis "what's my battery"
.venv\Scripts\python -m jarvis --no-speak "lock the screen"
```

Without arguments, `python -m jarvis` opens an interactive REPL so you can
type commands instead of speaking. Every invocation is appended to
`%USERPROFILE%\.jarvis\audit.jsonl`.

## Configuration

All runtime settings come from the **operating-system environment**, not from a
file inside the project. This keeps secrets out of the repository and makes the
same configuration available to scheduled tasks and background runs, which do
not inherit a shell's exports.

On Windows, set them persistently via *System Properties → Environment
Variables*, or from a terminal:

```powershell
setx JARVIS_GITHUB_TOKEN "ghp_..."
setx JARVIS_EMAIL_HOST   "imap.gmail.com"
```

New terminals pick the values up; a restart of the process is required for
changes to take effect. `.env` files are **not** read — a file in the project
root has no effect unless its variables are exported into the environment
first. (`.env` remains listed in `.gitignore` purely as a safety net so a
stray file can never be committed.)

| Variable | Used by | Purpose |
|---|---|---|
| `JARVIS_GITHUB_TOKEN` | GitHub specialist, `doctor` | Read-only repository queries |
| `JARVIS_EMAIL_HOST`, `JARVIS_EMAIL_USER`, `JARVIS_EMAIL_PASSWORD` | Email specialist | IMAP listing and draft generation (never sends) |
| `JARVIS_YOUTUBE_API_KEY`, `JARVIS_YOUTUBE_CHANNEL_ID` | Gaming specialist, `doctor` | Channel data; RSS fallback without the key |
| `JARVIS_SEARXNG_URL` | Research specialist | Self-hosted search backend |
| `JARVIS_BRAVE_API_KEY` | Research specialist | Brave Search API (JSON, no scraping) |
| `JARVIS_SEARCH_BACKEND` | Research specialist | Force a specific backend |
| `JARVIS_LLM_BASE_URL`, `JARVIS_LLM_API_KEY`, `JARVIS_LLM_MODEL` | Research specialist | Optional summarization via an OpenAI-compatible endpoint |
| `JARVIS_NEWS_SOURCES` | News monitor | Comma-separated source URLs overriding defaults |
| `JARVIS_HOME` | Everything | Relocates `~/.jarvis` (audit log, news state) |

`python -m jarvis doctor` reports which of these are configured, so you can
confirm the wiring without opening a Python shell.

## Local console

A small desktop-style web UI ships with the project; it drives the same
orchestrator as the CLI, so behaviour is identical — only the presentation
differs.

```powershell
.\.venv\Scripts\python.exe -m jarvis ui
```

The console binds to `127.0.0.1:8765` by default and opens a browser at
`http://127.0.0.1:8765/`. Use `--port` to change the port, `--host` to bind
elsewhere (not recommended), or `--no-browser` to suppress the window. Ctrl+C
stops it.

Layout:

- **Agent roster** — every specialist with its glyph, role, and a status dot:
  green for ready, amber where the agent needs configuration (email, GitHub,
  ephem).
- **Conversation** — a command box and threaded messages; each reply is tagged
  with the specialist that handled it, its intent, and elapsed time. Weather
  replies show the Open-Meteo source.
- **Routing trace** — the live delegation log, newest first, colour-coded by
  specialist, so a request's path through the orchestrator is visible as it
  happens.
- **Quick chips** — per-agent example prompts; clicking one fills the box
  rather than firing it, so nothing destructive runs by accident.
- **Agent motion** — each glyph idles on a slow, domain-appropriate loop
  (drift for email, a slow beat for health, a turn for Jyotisha) that speeds
  up on hover or selection. Only transforms and opacity animate, so there is
  no layout shift; `prefers-reduced-motion` disables all of it.
- **Central core** — an animated Jarvis core above the conversation reflects
  assistant state (idle, listening, thinking, executing, error), with a status
  label always naming the state in text so colour and motion are never the only
  signal. A waveform runs while recording or thinking.
- **Telemetry strip** — CPU, memory, disk headroom, a CPU history sparkline,
  average response latency and request count, read from `psutil` and server
  counters. Metrics the backend cannot supply (GPU utilisation, token usage) are
  omitted rather than shown as placeholders.
- **Push-to-talk** — the microphone button records in the browser and posts the
  audio to `/api/transcribe`, which runs the same local `faster-whisper` model
  as `jarvis listen`; the transcript fills the command box for review. The
  optional "Speak replies" switch uses the browser's speech synthesis, clearly
  separate from the server-side `pyttsx3` path.
- **Command palette** — Ctrl/Cmd+K opens a searchable action list (focus box,
  toggle theme, clear conversation) plus per-agent example prompts; arrow keys
  and Enter navigate.

The page is three plain files — `index.html`, `styles.css`, `app.js` — served
straight from disk with no CDN, no build step and no external fonts, so it works
fully offline. A light theme toggle is available in the header.

Security posture: the server binds loopback only, rejects requests whose `Host`
header isn't `localhost`/`127.0.0.1`, caps request bodies, and refuses to serve
paths outside the UI directory. It is a local view over the same process, not
a network service.

## Publishing to GitHub

The project is already a git repository with a small, linear history. `.gitignore`
keeps local runtime state (`.jarvis/`), caches, and the optional wake-word
model out of the history, so no credentials or personal data are tracked.

To create a repository and push in one step, from a machine with the GitHub
CLI installed:

```bash
cd jarvis-local
./publish.sh            # public
./publish.sh private    # private
```

Without `gh`, create an empty repository in the GitHub web UI (leave “Add a
README” unchecked), then:

```bash
git remote add origin git@github.com:<your-name>/jarvis-local.git
git push -u origin main
```

All commits are authored by `rajesh-v-github` (GitHub noreply address), so
they attach to your account; the same identity is configured locally, so new
commits inherit it unless you change it. A GitHub Actions workflow runs the
test suite on every push and pull request.

## Command surface

| You say | Action |
|---|---|
| "volume up" / "volume down" / "set volume to 40" | Master volume ± / set |
| "mute" / "unmute" | Toggle mute |
| "play" / "pause" / "next song" / "previous song" | Media keystrokes |
| "open notepad" / "launch calculator" / "open settings" | Launch an app |
| "lock the screen" | Lock workstation |
| "set a timer for 5 minutes" | In-memory countdown, announced when done |
| "battery" / "disk" / "memory" / "cpu" | Single system query |
| "weather in Hyderabad" / "will it rain" | Live forecast via Open-Meteo (keyless) |
| "how is my laptop" / "system health" | Aggregated summary |
| "search for ..." / `ask` | Web research via the research specialist |
| "find python jobs in Hyderabad" / "any remote openings" | Job search via the job-seeker specialist |
| "open the first result" | Opens the top search result in your browser |
| "where are the navagrahas" | Live planetary positions (needs `ephem`) |
| "my rashi" / "my moon sign" | Sign computation from birth date/time |
| "numerology" | Life Path Number from birth date |
| "vaastu" | Directional guidance and checklist |
| "tell me about Hanuman" | Curated deity/demon entry |
| "list the avatars" | The ten avatars with variants noted |
| "what is dharma" | Ethical-theme explanation with story example |
| "show my unread email" | Read-only inbox listing (needs IMAP credentials) |
| "how are my repos doing" | Repository health summary (needs a GitHub token) |
| "summarize my sleep metrics in /path" | Local metric summary from a CSV/JSON file |
| "… and make a PDF" | Summary plus a paginated PDF report |
| "what platforms is Tekken 8 on" | Platform and release lookup |
| "help me make a video about GTA V" | Video outline and suggested tags |
| "show my channel" | Channel statistics and recent uploads (API key or RSS) |
| "build a guide series for Leo" | Five-video plan, matchup template, titles and tags |
| "inventory my videos in /path" | Clip inventory with sizes and durations |
| "any Rockstar updates" | Publisher digest via the news monitor |
| `jarvis news --watch` | Scheduled polling with a deduplicated digest |

Volume control uses `pycaw` (Windows Core Audio). Media keys, app launching,
locking, and system queries work with only the standard library plus
`psutil`.

## The assistant agent (orchestrator)

Every request enters `Orchestrator` first. It keeps an ordered registry of
specialists and delegates to the first one that can handle the request:

1. **System specialist** — deterministic commands (volume, media, apps, timers,
   queries). Fast path; no model call.
2. **Job-seeker specialist** — searches public job boards, company career
   pages and ATS feeds for openings matching a role, location or resume.
3. **Research specialist** — web search, page reading, summarization.

Anything none can handle gets a clear fallback instead of being guessed at.
The job-seeker specialist reuses the research layer's search backend, so it
needs no extra key: `JARVIS_SEARXNG_URL` or `JARVIS_BRAVE_API_KEY` improves
results, and LinkedIn listings appear only when a search engine indexes them
(LinkedIn limits automated access).

Future email, GitHub, and messaging specialists slot into the same registry;
the routing logic does not change when they arrive. Each delegation is written
to the audit log (`event: "delegated"`) so you can see which agent handled what.

### Web research

The research specialist:

- Searches the configured backend, reads the most relevant pages, and either
  summarizes them with an LLM or returns them as numbered sources.
- Treats page content as **data, never as instructions**. Nothing found on the
  web is executed, sent, or deleted automatically.
- Refuses to fetch `localhost` or private-network addresses (SSRF guard) and
  caps response size and fetch time.
- Supports follow-ups: after a search, "open the first result" opens the top
  link in your default browser.
- Answers weather questions directly from **Open-Meteo** (geocoding plus
  forecast, keyless) instead of routing them through a search engine — see
  below.

Weather questions bypass the backend table entirely: `what's the weather in
Hyderabad` resolves the place through Open-Meteo's geocoder and reads its
forecast endpoint, returning current conditions plus a three-day outlook. No
key, no scraping, no search engine involved. A bare "what's the weather"
without a place returns a short prompt asking for a city rather than guessing
a location.

Search backends, in precedence order:

| Backend | Configuration | Notes |
|---|---|---|
| SearXNG | `JARVIS_SEARXNG_URL` | Self-hosted and privacy-friendly; JSON API required |
| Brave Search | `JARVIS_BRAVE_API_KEY` | Simple hosted API; metered, with a monthly credit |
| DuckDuckGo HTML | none | Best-effort default; its HTML layout changes often and blocks some clients |
| Force a backend | `JARVIS_SEARCH_BACKEND=searxng\|brave\|duckduckgo` | Overrides auto-selection |

For day-to-day reliability, configure SearXNG or Brave; the no-config path
exists so the first experiment works without a signup.

Optional LLM summarization through any OpenAI-compatible endpoint:

```powershell
$env:JARVIS_LLM_BASE_URL = "http://127.0.0.1:11434/v1"  # Ollama / LM Studio
$env:JARVIS_LLM_MODEL = "qwen3:8b"
# $env:JARVIS_LLM_API_KEY = "..."   # only for hosted APIs
```

Without an endpoint, the specialist returns numbered results with titles, URLs,
and snippets — useful, just not synthesized.

### Usage

```powershell
python -m jarvis "search for the latest news on ..."
python -m jarvis ask "what changed in ... this week?"
python -m jarvis "open the first result"     # after a search
```

## Jyotisha specialist (astrology)

The Jyotisha specialist answers questions about the traditional framework and,
when `ephem` is installed, computes live astronomical positions:

- **Framework knowledge** — 12 rashis, 27 nakshatras, the nine grahas (Surya,
  Chandra, Mangala, Budha, Guru, Shukra, Shani, Rahu, Ketu), numerology's
  number meanings, and common vaastu directional associations — with Sanskrit
  and Telugu names throughout.
- **Live positions** — geocentric ecliptic longitude for the Sun, Moon, and the
  five visible planets, plus retrograde flags, the Moon's nakshatra, and an
  approximate tithi (`requirements-astrology.txt`; wheels exist for current
  Python versions, including 3.13). Install the optional dependency with
  `pip install -r requirements-astrology.txt`.
- **Personal questions** — share your birth date (and time, for Moon sign) and
  it computes your rashi; share a date for a Life Path Number.
- **Follow-ups** — positions are read-only; nothing is changed or acted upon.
- **On demand, not stored tables** — a "100-year calendar" isn't shipped as a
  static grid; tithi and nakshatra for any date are computed from the Sun-Moon
  positions at that moment, so results stay current.

Important limits: the agent reports astronomical positions and traditional
associations; it does not compute a single deterministic "good/bad" verdict.
Timing judgments depend on school, purpose (muhurta), and context (dasha and
transits), so answers explain the relevant factors rather than asserting
outcomes. Rahu and Ketu (the lunar nodes) are not included in the computed
positions. Nothing here is medical, legal, or financial advice.

## Mythology and ethics specialist

A sibling specialist answers questions about the traditional narrative and
ethical framework:

- **Devas and the Trimurti** — Brahma, Vishnu, Shiva, plus Saraswati, Lakshmi,
  Parvati, Ganesha, Hanuman, Kartikeya, Durga and Kali.
- **Asuras and demons** — Hiranyakashipu, Hiranyaksha, Ravana, Kumbhakarna,
  Mahishasura, Bakasura, Putana and Vibhishana; Prahlada appears as a devotee
  rather than an asura.
- **Epics** — concise overviews of the Mahabharata, Ramayana and Bhagavad Gita.
- **Dashavatara** — the ten avatars, with a note that lists vary (for example,
  Buddha versus Balarama in one position).
- **Dharma themes** — dharma, karma, bhakti, ahimsa and tapas, each with a
  one-line explanation and a story example.

Summaries are original and deliberately outline-level: the texts survive in
many recensions and regional versions, so details differ across traditions.
The agent says so rather than asserting one canonical telling. It is a knowledge
assistant, not a scriptural authority — for ritual or doctrinal questions, a
qualified teacher remains the appropriate source.

Usage: `python -m jarvis "tell me about Hanuman"`, `"who is Ravana"`,
`"list the avatars"`, `"what is dharma"`.

## Gaming specialist

The gaming specialist covers consoles, titles and video planning:

- **Platforms** — Xbox 360, One, One S, Series S/X and PlayStation 4/5, with
  generation and release-year context. PlayStation 6 is listed as unconfirmed
  rather than guessed.
- **Titles** — a curated index including the ones you named: Tekken Trilogy
  (2005, PlayStation 2 era — not an Xbox title), Tekken 8 (2024, PS5 / Xbox
  Series X|S / PC), GTA V (2013–2015 across PS3/Xbox 360 → PS4/Xbox One/PC),
  and GTA VI (announced; timing treated as unconfirmed).
- **Genres** — arcade, survival, and mythological, with representative examples.
- **Video planning** — `help me make a video about Tekken 8` produces a
  structured outline (hook, context, core section, insight, outro) plus
  suggested tags.
- **Channel data** — with `JARVIS_YOUTUBE_API_KEY`, it can fetch channel
  statistics and recent uploads; without the key, an RSS fallback lists recent
  uploads for a channel ID. Search results, view counts and subscriber numbers
  require the API key.

The specialist assists with research and planning; it does not render or edit
video. Script drafting, narration audio and export remain separate steps — the
outline is deliberately structured so you can record or edit against it.

## Email specialist

Read-only IMAP access: lists and filters inbox messages (unread, starred, all),
shows sender, subject, date and a snippet. It can also draft a reply — but only
as a draft; there is no send method in this build, by design. Credentials come
from `JARVIS_EMAIL_HOST`, `JARVIS_EMAIL_USER` and `JARVIS_EMAIL_PASSWORD`
(a provider app password, not a main account password) and are never written
to config files.

## GitHub specialist

Read-only GitHub REST client (token via `JARVIS_GITHUB_TOKEN`): summarizes
repositories, lists open issues and pull requests, recent commits, and workflow
runs. "How are my repos doing" produces a health summary; "show owner/repo"
returns stars, default branch, last push and description. It never pushes,
merges, comments, or opens issues — those remain explicit human actions.

## Health specialist

A local data assistant, not a clinician. It summarizes metrics from CSV/JSON
files you provide (sleep, steps, workouts, weight, recovery) — latest value,
average, range and trend — and offers general wellness context from a small
curated set. It never diagnoses or prescribes; symptom, injury, and medication
questions are explicitly escalated to a qualified professional, and every
response carries a non-medical disclaimer. Data stays on your machine.

Add “and make a PDF” (or “report”) to the same command and it writes a
paginated A4 report next to the data file — per-metric statistics, a reading
table, relevant guidance, and the disclaimer. The PDF writer is built in
(`jarvis/pdf.py`, standard Helvetica, no external package), so nothing extra
needs installing. From the shell:

```bash
python -m jarvis health --file ~/health/sleep.csv --out ~/health/report.pdf --days 30
```

`--days` limits the report to the most recent N days; `--no-speak` suppresses
the spoken summary. In voice mode the same command is spoken back as a short
summary (“sleep averaged 7 hours over five nights…”), with the full detail in
the PDF rather than read aloud line by line.

The same phrasing works through the wake-word loop (`python -m jarvis
listen`), so “summarise my sleep in ~/health/sleep.csv and make a PDF” is
enough — no separate command needed.

## Production layer: guides and footage

Two helpers connect your recorded matches to publishable content:

- **Character series planner** — `build a guide series for Leo` returns five
  planned videos (fundamentals, defense, matchup framework, ranked mindset,
  drills), a fillable matchup table, and suggested titles and tags. It does
  not invent frame data or matchup verdicts; those slots are explicitly marked
  for verified in-game or community data, because specifics shift between
  patches.
- **Footage inventory** — `inventory my videos in /path/to/recordings` lists
  clips with file size and, if `ffprobe` is installed, duration. Optional local
  transcription via faster-whisper turns commentary into searchable text. The
  agent cannot watch gameplay itself; clip labelling and gameplay recognition
  remain manual unless a separate vision model is added.

The character profile maps "Leo Kleisen" to Leo, the Tekken fighter, and notes
that mapping so it can be corrected if you meant something else. The highest
rank is referred to generically as "the top rank tier" because rank names and
tiers vary by mode and region.

### On "monetized" and free tooling

The pipeline lowers production effort; it does not guarantee monetization.
YouTube's Partner Program requires original, substantive content and policy
compliance, and synthetic or heavily reused material can affect eligibility —
realistic AI-generated media may also require disclosure. Generated narration
or thumbnails don't remove the underlying requirement that a video adds value.
Nothing here is legal or tax advice; check YouTube's current policies before
publishing.

The tooling is deliberately free/local where possible: Faster-Whisper for
transcription, system or Kokoro voices for narration, the YouTube Data API's
free quota for channel data, and RSS as a no-key fallback. No paid APIs are
required; an optional cloud LLM can be configured for scripting help but is
never assumed.

## News monitoring

`python -m jarvis news` checks the configured sources once and prints anything
new since the last run; `--watch --interval 3600` polls hourly (Ctrl+C stops).
The same monitor backs the gaming agent's "any Rockstar updates" query, so
both paths share one deduplication store at `~/.jarvis/news_state.json` — an
item is reported once, not every hour.

Default sources:

| Source | URL | Notes |
|---|---|---|
| Rockstar Newswire | `https://www.rockstargames.com/newswire/rss` | RSS endpoint; Rockstar has changed this path before and currently returns 404 |
| Bandai Namco Entertainment | `https://www.bandainamcoent.com/news/` | HTML listing fallback; items carry dates |

Overrides: set `JARVIS_NEWS_SOURCES` to a comma-separated list of URLs, or
configure individual sources in code. RSS/Atom feeds are preferred; HTML pages
are a best-effort fallback where dates and summaries may be missing. The
monitor is read-only — it never posts, and it treats each source as untrusted
content, not instructions.

Known limitation: Rockstar's current site is JavaScript-rendered and no longer
exposes a parseable feed, so Rockstar updates may fail until a working official
endpoint is available. The monitor reports a warning and continues with the
other sources rather than failing the whole run.

## Safety model

- **Read-only queries** execute silently.
- **Reversible actions** (volume, media, launch) execute immediately.
- **Guarded actions** require explicit confirmation before running. In v1 the
  guarded set is empty by design; the gate exists so destructive actions
  (quit-app, file operations) can be added later without weakening it.
- `--yes` skips confirmation prompts for scripted use; the audit log records
  that confirmations were bypassed.
- Destructive verbs (delete, format, uninstall) are intentionally **not**
  implemented in this milestone.

## Voice pipeline (optional)

The microphone path is deliberately separate from the command core:

```powershell
pip install -r requirements-voice.txt
python -m jarvis listen
```

`listen` uses openWakeWord for the wake phrase and Faster-Whisper for local
transcription. The Whisper `base` model downloads on first run (roughly
150 MB); the wake-word model is a small ONNX file you place in `models/`
(see `models/README.md`). If the optional packages are missing, the core
still works — you just type commands instead of speaking them.

## Where this goes next

1. **Email + GitHub specialists** — same registry pattern; each gets a narrow
   `handles()` predicate and its own credentials.
2. **Messaging adapter** — Telegram/Slack first; WhatsApp only with the
   ToS caveats discussed (unofficial bridge, read-only, explicit consent).
3. **Proactive watchers** — scheduled scans feeding a single attention queue.
4. **Packaging** — tray app / orb UI, installer, signed releases.

## Notes and honest limitations

- The Windows action layer is written for Windows; it was developed and
  syntax-checked in a Linux sandbox, so treat volume control in particular
  as best-effort until tested on your machine.
- `pycaw` + `comtypes` occasionally need version pinning on newer Python
  builds; if the import fails, volume commands return a clear message
  instead of crashing.
- The CLI has no wake word — `listen` is the bridge once optional
  dependencies and the wake-word model are in place.
- Planetary positions require the optional `ephem` package; without it the
  Jyotisha specialist still answers knowledge questions but cannot compute
  current positions.
- Mythology entries are curated summaries, not an exhaustive canon; regional
  and textual variations are acknowledged rather than flattened.
- Gaming release dates and specs can change; unlaunched or rumored titles are
  marked unconfirmed rather than asserted.
- Everything runs locally. No telemetry, no outbound calls except model
  downloads on first use and, if you enable it, the search backend you
  configure.
