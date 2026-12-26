# JMAK3 — Traders Bot: bugs found and fixed

**Date:** 2026-12-24
**Scope:** `/Users/aacellular/Downloads/JMAK3` (Traders Bot + scanner script contract)
**Reported by the user:** "no trading settings should be hardcoded", "the watchlist
pairs error out with *not connected to MetaTrader 5*", "only 5/15m supported".

Everything below is verified by tool output — see **Verification** at the bottom.

---

## BUG 1 — Watchlist symbols were upper-cased, so MetaTrader could not find them

**Symptom.** Auto-scan ran, `last_symbols: 20`, but every pair failed and the
dashboard showed *"no MetaTrader 5 connection"*. Only `XAUUSD` (already upper
case) ever scanned.

**Root cause.** MetaTrader 5 symbol names are **case-sensitive**
(`Volatility 10 Index` exists, `VOLATILITY 10 INDEX` does not). Three places
in `tradersbot.py` mangled the user's symbol text:

| Where | What it did |
|---|---|
| `normalise()` (`symbols` handler) | `s.upper()` + truncated the name at 24 chars — cut `Volatility 100 (1s) Index` down to a name that does not exist |
| `scan()` | `syms = [str(s).upper() for s in …]` |
| `get_candles()` | `symbol = str(symbol or "").upper()` |

**Fix.**
* `normalise()` keeps the name exactly as the user typed / picked from the broker
  list (de-duplicated case-insensitively, 64-char cap, 60 symbols).
* New helpers in `tradersbot.py`:
  * `broker_symbol_names(mcp, fresh=False)` — the broker's own instrument list
    (cached 90 s, `forget_symbols()` clears it after a settings save / reconnect).
  * `_norm_symbol()` — letters+digits only, lower case, for tolerant matching.
  * `resolve_symbol(mcp, want)` — exact → case-insensitive → letters/digits only
    → unique prefix. That last step also repairs a name that was cut short
    somewhere upstream. When the broker list cannot be read the name is used
    untouched (nothing is invented).
* `get_candles()` resolves the symbol before it is ever sent to MetaTrader, and
  returns the broker's exact spelling.

**Proof:** `resolve_symbol(mcp,'VOLATILITY 10 INDEX') → 'Volatility 10 Index'`,
`'VOLATILITY 10 INDE' → 'Volatility 10 Index'` against the live 704-instrument
broker list.

---

## BUG 2 — Every failed candle request was reported as "not connected to MetaTrader 5"

**Symptom.** The error banner said the bot is not connected to MetaTrader 5 while
MetaTrader was connected and answering (account 20.66, live quotes fine).

**Root cause.** `get_candles()` returned the same generic "no MetaTrader 5
connection" string whenever the candle call failed for **any** reason (wrong
symbol spelling, unsupported timeframe, empty answer).

**Fix.** `get_candles()` now collects the real reason(s) from the MCP server and
from the local `MetaTrader5` package and returns them verbatim
(`"MetaTrader returned no candles for X on H4"`, `"the MCP server refused …"`,
`"local MetaTrader5: …"`). The "no connection" text is only produced when neither
the MCP server nor the local Python package exists at all.

**Proof:** live scan of the 20-pair watchlist returns `errors: []`.

---

## BUG 3 — Trading timeframes were hard-coded to a 5-value whitelist (M5 / M15 / …)

**Symptom.** The user's chart timeframe (M1) and confirmation timeframe (H1) were
forced back to `M15` / `M5`; `M2` (needed by step 5 "2m Change of Character")
was not accepted at all.

**Root cause.** A short `TIMEFRAMES` whitelist plus a `normalise()` branch and
`get_candles()` default (`str(timeframe or "M15")`) that silently replaced any
other value with `M15` / `M5`.

**Fix.**
* `_ALL_TF` — every timeframe MetaTrader 5 has a constant for (M1, M2, M3, M4,
  M5, M6, M10, M12, M15, M20, M30, H1, H2, H3, H4, H6, H8, H12, D1, W1, MN1) =
  21 codes, exposed as `TIMEFRAMES` to the dashboard (`tbData.timeframes`).
* `tf_minutes(tf)` parses any code of that shape — `M2`, `M45`, `H2`, `D3`,
  `W1`, `MN1` all work, not just the list.
* `normalise()` keeps **whatever the user picked** for `timeframe` and
  `confirm_timeframe` (`""` = no confirmation).
* No function falls back to M15/M5 behind the user's back; M15/M5 only survive as
  the *initial defaults* of a fresh, never-configured install.

**Proof:** `tf_minutes('M2')=2`, `tf_minutes('M45')=45`, `tf_minutes('MN1')=43200`,
`normalise({timeframe:'m2', confirm_timeframe:'h1'}) → 'M2' / 'H1'`.

---

## BUG 4 — The scanner script could not get Daily / H4 / H1 / 2m candles

**Symptom.** The strategy's steps 2-5 are written *for other timeframes* (Daily,
H4, H1, 2m) but the bot only handed over the chart-timeframe candles, so the
script had to guess / aggregate them from M15 — that is what forced the
"only 5/15m" behaviour the user complained about.

**Fix — a contract, not a hard-code.**
* The scanner script declares what it needs at module level:
  `REQUIRED_TIMEFRAMES = ("D1", "H4", "H1", "M2")`.
* `required_timeframes(script)` reads that declaration (max 8 codes, validated by
  `tf_minutes`).
* `frames_for(mcp, symbol, cfg, script, chart_tf, chart_candles)` fetches each
  declared timeframe from MetaTrader (one request each, ~10 ms) and returns
  `{timeframe: candles}` — the chart timeframe is included.
* `ctx["frames"]` carries them to the script; `botscript.make_ctx(…, frames)`
  was extended, and `botscript.contract_text()` / `build_prompt()` now document
  `REQUIRED_TIMEFRAMES` and `ctx["frames"]` so every future scanner script is
  written against the same contract.
* A timeframe that cannot be fetched is simply left out — the script then
  aggregates from what it did get (it never crashes).
* `_confirm_timeframe()` re-runs **the same script** on the user's confirmation
  timeframe and requires the side to match; no timeframe is hard-coded there
  either.

**Proof:** live `frames_for` fetched 220 bars on each of D1, H4, H1, M2 for
`Volatility 10 Index`; `required_timeframes(scanner) → ['D1','H4','H1','M2']`.

---

## BUG 5 — Candles were handed to the scanner NEWEST-FIRST (series read backwards)

**Found while re-verifying today — this one silently corrupted every verdict.**

**Symptom.** The scanner contract says *candles oldest first, newest is
`candles[-1]`*, but the MetaTrader MCP server answers **newest first** (its CSV
row index counts down from the latest bar). With 220 bars of D1 the parsed
series started at 2026-12-24 and ended at 2026-05-19 — i.e. the script read the
whole series backwards: "recent" structure, sweeps and FVG retests were all
taken from the wrong end of the chart.

**Root cause.** `parse_candles()` returned the CSV rows in the order they arrived
and nothing re-ordered them.

**Fix.** `tradersbot.py`:
* `_time_key(t)` — epoch seconds from ISO (`2026-12-24 00:00:00+00:00`,
  `…T…Z`), naive ISO or an epoch number.
* `oldest_first(candles)` — returns the series oldest-first: leaves it alone if
  already ascending, reverses it if descending, sorts by time when mixed, and
  leaves the order untouched when no time can be parsed.
* `parse_candles()` = `oldest_first(_parse_candles_raw(text))` (the old body was
  renamed, behaviour otherwise identical).

**Proof after fix:** D1 `first=2026-05-19 last=2026-12-24`; H4
`first=2026-11-17 16:00 last=2026-12-24 04:00`; H1 `first=2026-12-15 04:00
last=2026-12-24 07:00`; M2 `first=00:40 last=07:58`; M1 `first=04:20 last=07:59`.

---

## BUG 6 — Scanner script for "Structure LTF" guessed its timeframes

**Symptom.** The first version of `st_7d6c3a2b.py` built Daily/H4/H1 from the
chart candles (≈220 M15 bars ≈ 2-3 days of "daily" data) and evaluated the "2m"
step on the chart timeframe, because at that time the bot supplied nothing else.

**Fix.** The script now reads `ctx["frames"]` for the timeframes its own strategy
names (`REQUIRED_TIMEFRAMES = ("D1","H4","H1","M2")`), and only aggregates from
the chart candles as a fallback when a frame is missing. Nothing about the chart
timeframe is assumed — it is read from `ctx["timeframe"]`.

**Proof:** the script imports, declares the four timeframes, and returns the 5
user steps word for word (changing `STEPS` wording would fail the dashboard
checklist).

---

## Files changed

| File | Change |
|---|---|
| `JMAK3/tradersbot.py` | symbols kept as written + `resolve_symbol` / `broker_symbol_names` / `_norm_symbol`; real error text from MetaTrader; `_ALL_TF` 21 timeframes + `tf_minutes`; `required_timeframes` / `frames_for`; `oldest_first` / `_time_key` + `parse_candles` ordering fix |
| `JMAK3/botscript.py` | `make_ctx(…, frames)` → `ctx["frames"]`; contract text + prompt document `REQUIRED_TIMEFRAMES` and `ctx["frames"]` |
| `~/.jmak/bot_scanners/st_7d6c3a2b.py` | Structure LTF scanner: reads D1/H4/H1/M2 from `ctx["frames"]`, aggregates only as fallback |
| `~/.jmak/tradersbot.json` | watchlist rewritten with the broker's exact 20 names (backup: `~/.jmak/backups/tradersbot_before_watchlist_fix.json`) |
| `JMAK3/tradersbot.py.bak-before-candle-order-fix` | backup of the file before BUG 5's fix |

---

## Verification

| Check | Result |
|---|---|
| `python3 -m py_compile tradersbot.py botscript.py app.py strategy.py desk.py` | rc 0 |
| `python3 tests/test_upgrades.py` | **Ran 129 tests — OK** (re-run after the candle-order fix) |
| `tradersbot.TIMEFRAMES` | 21 codes, M1 … MN1 |
| `tf_minutes` | M2→2, M15→15, H4→240, D1→1440, MN1→43200, M45→45, H2→120, junk→0 |
| `required_timeframes(scanner)` | `['D1','H4','H1','M2']` |
| `resolve_symbol` on live broker list (704 instruments) | `VOLATILITY 10 INDEX` → `Volatility 10 Index`; `VOLATILITY 10 INDE` → `Volatility 10 Index` |
| `get_candles` D1/H4/H1/M2/M1, count 220 | all `ok=True`, oldest→newest, correct last bar |
| Full `scan()` over the 20-pair watchlist on live MetaTrader | 6.5 s, `symbols=20`, `errors=[]`, 1 signal found (`Volatility 25 Index`, SELL, confidence 95), 19 skipped as "no confirmed setup" |

---

## Assumptions / notes

* The broker offers **20** volatility instruments (no `Volatility 150 Index` and
  no `Volatility 250 Index`, only the `(1s)` versions of those two) — the
  watchlist holds exactly those 20. `XAUUSD` was left out because step 1 of the
  strategy ("Only Trade Volatility pairs") rejects it.
* `M15` / `M5` remain the **initial defaults** for a brand-new install that has
  never saved settings; every saved value (M1, H2, D1 …) now wins and no code
  path replaces it.
* The candle-order bug means every scan result produced before this fix was
  computed on a reversed series — signals in the dashboard from before this
  build should be ignored.
* `auto_enter` stays `false`: the bot scans and reports, it never places an order.
