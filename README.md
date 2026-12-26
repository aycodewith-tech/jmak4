# JMAK4 — what changed in 4.0

This build takes the macOS agent harness to **JMAK4: a full AI agent automation
harness**. The trading side is gone and 20 new feature areas are in.

Nothing in the original agent loop was rewritten — every new capability is an
additive module under `j4/`, mounted at `/api/j4/<route>`, plus one appended
`<script>` block in the page. The original code paths still run exactly as they
did; the selftest proves it section by section.

---

## 1 — Rebrand → JMAK4

| before | now |
| --- | --- |
| `BRAND = "JMAK"` | `BRAND = "JMAK4"` |
| `VERSION = "JMAK 2.3.0 (macOS)"` | `VERSION = "JMAK4 4.0.0 (macOS)"` |
| tagline "macOS Trading & Desktop Agent" | "AI Agent Automation Harness" |
| data folder `~/.jmak` | **`~/.jmak4`** |
| `~/Library/Logs/JMAK` | `~/Library/Logs/JMAK4` |
| `dist/JMAK.app` | `dist/JMAK4.app` (`CFBundleName` / `CFBundleDisplayName`) |
| page title "JMAK — macOS Agent" | "JMAK4 — AI Agent Automation Harness" |
| sidebar "JMAK / MACOS AGENT" | "JMAK4 / AI AGENT HARNESS" |

`JMAK4_HOME` is the env override (the old `JMAK_HOME` is still honoured so
existing scripts keep working).

## 2 — Trading removed

Deleted: `strategy.py`, `desk.py`, `mt5auto.py`, `tradersbot.py`,
`botscript.py`, `mt5locate.py`.

Also removed: every trading route (`/api/strategies*`, `/api/desk*`,
`/api/mt5*`, `/api/tradersbot*`), the Trading section / Traders Bot / Signal
dashboard buttons, their modals, ~2000 lines of their CSS + JS, the MT5
auto-setup at start-up and the trading health checks in `selfrepair.py`.

The **Journal survived** — it was never trading-specific. It now lives in its
own `journal.py` with the same routines and the same `journal_note` /
`journal_read` agent tools, and gained workflow / security / agent / system
filters. `brain.py` keeps `strategy_run = None` so the run loop is byte-for-byte
the same as before.

## 3–20 — the new features

All of them live in `j4/` and are reachable from the sidebar.

| # | Feature | Module | Routes |
| --- | --- | --- | --- |
| 3 | Multi-agent system + personalities | `j4/agents.py` | `agents*` |
| 4 | Context awareness + self-correction | `j4/cognition.py` | `cognition/context*`, `cognition/selfcheck*` |
| 5 | Task planning + long-term memory | `j4/cognition.py` | `cognition/plan*`, `cognition/memory*` |
| 6 | Agent-activity warning + visual mouse | `j4/overlay.py` + UI | `overlay*` |
| 7 | Agent browser + code editor | `j4/devenv.py` | `devenv/browser*`, `devenv/code*` |
| 8 | Workflow automation engine | `j4/workflow.py` | `workflows*` |
| 9 | Multi-agent collaboration | `j4/agents.py` | `agents/collab*` |
| 10 | System intelligence & monitoring | `j4/sysmon.py` | `monitor*` |
| 11 | Knowledge base + personal memory | `j4/knowledge.py` | `knowledge*` |
| 12 | Brain Box + continuous mode | `j4/brainbox.py` | `brainbox*` |
| 13 | Web apps: integrations | `j4/integration.py` | `integrations*` |
| 14 | Security & permissions | `j4/security.py` | `security*` |
| 15 | Global AI overlay | `j4/overlay.py` | `overlay/show`, `overlay/hide`, `overlay/toggle` |
| 16 | Background agent mode | `j4/overlay.py` | `background*` |
| 17 | Local AI models (Ollama …) | `j4/devenv.py` | `devenv/models*` |
| 18 | Task replay | `j4/workspaces.py` | `replays*` |
| 19 | Project / session workspaces | `j4/workspaces.py` | `projects*` |
| 20 | Resizable panels · dashboard · alerts | `j4/dashboard.py` | `dashboard*`, `notifications*` |

`j4/__init__.py` is the hub: it imports each module, collects its `GET` /
`POST` routes, mounts them at `/api/j4/<route>` and gives every module the live
app handles at boot (`run_agent`, `call_tool`, `cancel_run`, the event bus).
A module that fails to import is skipped and reported by `/api/j4/health`
— it can never take the app down.

`j4_ui.py` holds the CSS/JS the page needs. `app.py` appends it with one
`WEB_HTML.replace("</body>", …)`, so the original HTML is untouched.

### Where the new features hook into the existing agent

| hook | file | what it does |
| --- | --- | --- |
| system prompt | `brain.py` | context, memory, personal profile, knowledge, project and integration blocks |
| tool dispatch | `brain.py` | `security.gate_tool()` before, `workspaces.record_action()` after |
| run start / end | `brain.py` | overlay activity + replay begin/end |
| `/api/run` | `app.py` | `brainbox.build_prefix()` appended to the message |
| Hard Stop | `app.py` | stops j4 workers, continuous mode and the overlay |
| `/api/j4/*` | `app.py` | 51 GET + 107 POST routes |

Every hook is wrapped in `try/except`, so a failure in one of them leaves the
original behaviour intact.

---

## Defaults worth knowing

* **Security is permissive out of the box** so the app behaves exactly as it did
  before, *except* for the things the brief asked to block: catastrophic
  commands (`rm -rf /`, `sudo`, `curl | sh`, …), protected system paths
  (`/System`, `/usr/bin`, `~/.ssh`, …), blocked apps (Terminal, Keychain,
  1Password, …) and confirmation before deleting files or anything financial.
  Flip any area to `ask` or `deny` in **Settings ▸ Security ▸ Permissions**.
* **JMAK4's own data folder is always writable**, whatever `allowed_roots` says.
* **Continuous mode, collaborations, workflows and background tasks need a
  model runner.** Without an API key they are planned/saved and say so honestly
  instead of pretending to have run.
* **The global hotkey needs Accessibility permission.** macOS refuses to create
  a keyboard event tap without it (the app's own push-to-talk has the same
  requirement). Until it is granted, the overlay opens from the ✦ Overlay
  button or **Alt+Space** inside the app, and the API reports the exact reason.

## Verifying it yourself

```bash
python3 app.py --selftest        # sections [14]–[18] are the new ones
python3 app.py                   # the real app (native window)
```

The selftest now runs 18 sections, including `[17] JMAK4 feature hub`, which
exercises every one of the 20 feature areas against a temporary data folder
(real HTTP calls, real file writes, real rollbacks, real vault encryption).

---

## Layout fix — scrollable rail, resizing never hides a menu (CSS only)

Reported symptom: on a 720p-high window the sidebar's nav list ran past the
bottom of the window, so **Settings / Plugins / Schedules / Learned approaches
and the 10 JMAK4 panels below them — plus the device bar — were unreachable**.
The chat list had been squeezed to 8 px to make room.

What changed — **styling only, no logic, no computation, no routes, no JS**:

* `app.py` — one new commented block, `/* LAYOUT FIT … */`, placed just before
  the existing `RESPONSIVE` block:
  * `#side-foot` / `#actions` / `#device-bar` are now shrink-safe; the nav list
    scrolls inside the rail and the device bar stays pinned to the bottom.
  * `#side-foot` is capped at `min(calc(100% - 250px), 74%)`, which always
    leaves ~139 px of the rail for the chat list (`#side-scroll`), which keeps
    its own scrollbar.
  * `#sidebar` is capped at `86vw`, so a rail dragged very wide can no longer
    eat a small window.
  * `#header` gets `flex-wrap:wrap`, so its buttons wrap instead of being
    pushed off the edge (verified: it still renders as a single 54 px row at
    1320/1280/1024/940/900 px — nothing changes visually on the desktop).
  * thin scrollbars for the two scroll areas.
* `j4_ui.py` — two CSS one-liners:
  * `#sidebar{position:relative}` (the sidebar resize grip's positioning
    context) is now scoped to `@media (min-width:861px)`. Below 861 px `app.py`
    turns the rail into a `position:fixed` off-canvas drawer, and the old
    unscoped rule was silently overriding that — so the ☰ drawer was broken
    (the rail just slid off-screen and still ate layout width). The drawer
    works again; the resize grip still works on the desktop layout.
  * `#j4-right` (the slide-out live dashboard) gets `max-width:96vw`.

Verified with Playwright against the running app, in **Chromium and Firefox**,
at 1600×1000, 1440×900, 1320×900 (native window default), 1280×800, 1280×720,
1100×700, 1024×700, 940×620 (native window minimum), 900×650, 860×640,
800×600, 720×560, 640×520, 560×480 and 480×430: **no clipped or unreachable
button in the rail, the header or the composer**, no horizontal document
overflow, the nav list scrollable when it needs to be, the device bar always
visible. Also exercised for real: mouse-wheel scrolling of both lists, a click
on a nav button opening its panel, a drag of the sidebar resize grip
(296 → 356 px, and the stored width was put back to 236), the theme toggle and
the rail collapse/expand. `python3 app.py --selftest` → 18/18 sections, exit 0.
