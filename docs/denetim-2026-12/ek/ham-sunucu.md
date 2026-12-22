Audit of C:\GitHub\Jarvis\server at bbc49f5. I wrote nothing inside the repo and sent nothing to the live service. Probe scripts and their output are in C:\Users\deniz\AppData\Local\Temp\claude\s\739759906719\scratchpad\server\ (p_*.py, *.out).

NOTE: untracked files appeared in the repo during the audit, not mine: server/jarvis/notify/outbox.py and toast.py (23:58:36) and server/probe.txt (0 bytes, 23:58:53), plus AGENTS.md (already there at start). Someone else seems to be working on finding 1. I did not review those files; no tracked file had changed at the end.

## Findings (by severity)

**1. HIGH: notifications are lost for good when the send fails.** school.py:69-75, 98-104, 266-286, 298-303; notify/fcm.py:58-99; briefing.py:184-188; app_update.py:43-48.
- State is stored BEFORE the send, and `_notify` swallows the error.
- `fcm.send()` does not raise when every delivery fails (network down), so callers treat it as sent.
- Result: new homework, grade or reminder never resent; `briefing_sent` marked; APK never re-announced; OBS "session closed" never repeated; `check_fail_*` marked notified.
- Proof (p_notify):
  - no device: `events 1 | next check events: 0`
  - all failed: `send() -> SendResult(sent=0, failed=1)`, then `briefing_sent=2026-12-22`, `reminders_sent=['a9:1d','a9:3d','a9:3h']`, `apk_announced=2`, `notified: True`
- Fix:
```python
# fcm.send, after _deliver
if res.sent == 0: raise NotifyError("hiçbir cihaza ulaşmadı")
# school._notify and other callers: on exception, queue it
q = json.loads(kv_get("notify_outbox") or "[]"); q.append({title, body, channel, data, at}); kv_set(..., q[-100:])
# scheduler, every 2 min: flush_outbox() (drop >48h); also flush from POST /api/devices/fcm
```

**2. HIGH: IEULearn freezes permanently at semester rollover.** school.py:82-92.
- `if old.get("grades") and not new.get("grades"): raise EmptyPage`. A new term (February) has no grades yet, so every check raises and the snapshot never updates.
- New assignments are never notified, reminders run on the old term, and `learn_snapshot()` re-fetches on every question.
- Proof (p_learn): checks 0-2 with a new assignment and empty grades all give `EmptyPage`; stored ids stay `['0'..'4']`.
- Fix: accept the empty state after N consecutive identical results or when assignments carry unknown courses or ids:
```python
if new has any item whose course not in {x["course"] for x in old lists}: return   # new term
n = int(kv_get(f"empty_{source}") or 0)+1; kv_set(...)
if n < 96: raise EmptyPage   # ~1 day at 15 min
```

**3. MEDIUM: one empty fragment slips past the guard and re-spams.** school.py:91 (`any(old) and not any(new)`).
- Only the assignments (or only tests) fragment broken: the empty list is stored, and on recovery everything is "Yeni ödev".
- For OBS, empty attendance alone is stored too, so changes across the gap are never diffed (code reading).
- Proof (p_learn): glitch `stored, notified=0`; recover `notified=5 ['Yeni ödev']`.
- Fix: guard per key, keeping the old list:
```python
for k in keys:
    if old.get(k) and not new.get(k): new[k] = old[k]   # and count it; accept after N times
```
The parsers return `[]` for any unknown page, so also require an expected container or marker in each fragment.

**4. MEDIUM: Claude's `run` field bypasses the PC confirmation for the screen agent.** api/app.py:255-260.
- `computer_task` from the PC asks "yapayım mı?", but `run="bilgisayarda …"` (or "X aç, Y …") goes through `route()` and calls `agent.start` directly. This undoes 16 December fix 6 on this path.
- `run="bilgisayarı uyut"` also executes unconfirmed. `kapat` still asks.
- Proof (p_brain): `computer_task` gives `agent_started=[] pending=agent_task`; `run='bilgisayarda …'` gives `agent_started=['bilgisayarda gmail ac ve son maili sil']`.
- Fix: `route(reply.run, phone, from_model=True)`. When `from_model and not phone`, `_ajan`/`_goster` call `pending.ask("agent_task", ...)`, and power actions always go through confirmation.

**5. MEDIUM: backups copy corruption and rotate the good copies out.** storage/backup.py:34-47.
- `src.backup(dst)` of a damaged DB succeeds, and after 7 days only damaged files remain. `selfcheck` only checks mtime.
- There is no restore procedure, and config.toml and cookies are not backed up.
- Proof (p_db): a healthy backup restores (`integrity ok, 2000 messages`). After corrupting the source, no exception, and all 7 remaining files report `Tree 5 page 127` errors.
- Fix:
```python
ok = dst.execute("pragma quick_check").fetchone()[0] == "ok"   # before dst.close()
if not ok: tmp.unlink(); raise RuntimeError("veritabanı bozuk")   # no rotation; send a "sistem" notification
```

**6. MEDIUM: config.toml mistakes take everything down silently.** config.py:257-286.
- `load_config()` runs per request and per job. At startup it crash-loops the service every 60 s with no notification.
- A UTF-8 BOM, which PowerShell 5.1 `-Encoding utf8` produces, is enough.
- Proof (p_config):
  - BOM: `TOMLDecodeError`
  - unknown key: `TypeError`
  - half-saved: `TOMLDecodeError`
  - cp1254: `UnicodeDecodeError`
  - `timeout_seconds="120"`: loads as a str and fails later
- Fix:
```python
try: raw = tomllib.loads(path.read_text(encoding="utf-8-sig")); cfg = _build(raw); _last_good = cfg
except (OSError, ValueError, TypeError) as e: log.error(...); return _last_good or Config()
```
Also drop unknown keys with a warning, and add the error to selfcheck. Note that falling back to defaults re-enables youtube, tiktok and agent, so keep those disabled in the fallback.

**7. MEDIUM: Jarvis says "Tamam" and does nothing.** api/app.py:255-268.
- When `run` matches no intent, the placeholder "Tamam" is shown, and any `computer_task` is skipped because of `not reply.run`.
- Proof (p_brain): `run unmatched + computer_task: speak='Tamam' agent_started=[] pending=None`.
- Fix:
```python
handled = r2 is not None
if reply.computer_task and not handled: ...
elif reply.run and not handled: reply.speak = reply.display = "Bunu komuta çeviremedim, başka türlü söyler misin?"
```

**8. MEDIUM: morning summary is lost if the PC sleeps through it.** scheduler/jobs.py:52-63.
- `misfire_grace_time=3600`, and the late path runs only at service start. Waking from sleep at 09:30 for an 08:00 job sends nothing that day.
- Proof: code reading plus the job dump (p_sched).
- Fix: add `cron minute="*/10"` running `if start <= now <= start+3h: briefing.send_morning()` (already idempotent per day).
- The dump also shows obs, reminders and db_backup at the default 1 s grace. Setting `job_defaults={"misfire_grace_time":600,"coalesce":True}` covers them.

**9. LOW: pairing attempt limit is racy.** auth.py:45-68. 100 parallel wrong guesses against a fresh code had 12-18 actually compared (limit 5). Fix: `with _pair_lock:` around the body of `pair()`.

**10. LOW: `kv_set` race.** storage/db.py:74-87. 8 threads x 60 keys raised `IntegrityError` twice (first insert of the same key). Fix: `INSERT ... ON CONFLICT(key) DO UPDATE`. Separately, the read-modify-write of `topics_approved` (topics.approve from the router, production._set_topic from its thread) has no shared lock and can lose an approval or status (code reading; production is disabled now).

**11. LOW: claude.exe missing gives HTTP 500.** api/app.py:250-252 (`ClaudeNotFound` uncaught; plausible during a Claude Code update). Proof (p_brainfail): `500`. Fix: catch it, and `OSError` in `_run_once`, and return `MSG_FAILED`.

**12. LOW: request bodies are buffered before auth.** An unauthenticated 50 MB POST to /api/chat returns 401 after a 150 MB memory peak (Tailscale/loopback only). Fix: middleware returning 413 above 11 MB, counting streamed bytes too.

**13. LOW: compound commands without a comma are still swallowed.** router/intents.py:1353. "ışığı aç sonra müziği çal" (typical STT output) becomes music "Işığı Aç Sonra Müziği"; with a comma it works. Fix: also split on bare ` sonra ` when every part matches an intent.

**14. LOW (code reading):** `agent_runs/*.jsonl`, `debug/tiktok/*.png` and the `message` table are never pruned. Fix: a daily job deleting files older than 30 days.

## 16 December fixes confirmed (probe unless noted)
- 1 stale "evet" no longer powers off.
- 2 "ekranı kapat" turns the monitor off.
- 3 risk gate asks for `\n` in type, win+r, alt+f4, ctrl+w, the "Evet" button and non-safe open_url, including `google.com@evil`.
- 4 ContextVar (code).
- 5 "ceviz"/"gaviz" ignored.
- 6 "chrome aç please" and screen questions don't start the agent, and PC `computer_task` asks first (except finding 4).
- 7 late summary at service start (test_maintenance).
- 8 "YouTube'u kapat/açmasana" no longer searches.
- 9 "Spotify'ı aç" no longer goes to the music intent.
- 10 "sesi yüzde 30" sets system volume.
- 11 only partly (finding 13).
- 13 only partly (findings 2-3).
- 20 per-text TTS lock (code).
- 21 brain session limit (test_brain_session).
- Also "hafta sonu" on Sunday and "example.company".
- test_maintenance, test_brain_session, test_brain_accounts, test_brain_live and test_wake ran with no failures shown.
- Not checked: 12, and 14-19 (HUD/Android).

Still open from the old low list: `msedge.exe` is not in `apps.NEVER_CLOSE`; no last-good config; no KV locking. Correction to that list: `busy_timeout` is already 5000 ms (Python default), though journal_mode is `delete`.

Checked with no finding: docs/openapi return 404; /hud rejects a foreign Host; only /, /health, /apk, /apk/latest, /api/pair and /hud work without a token; a cross-origin `text/plain` POST to /api/pair gets 422 and burns no attempts; no user-controlled file paths found in the API.

## Missing tests worth adding
- test_api_auth: every route except the allow-list returns 401; /hud Host and non-loopback give 404; LOCAL_TOKEN is rejected from a non-loopback client.
- test_pair: expiry, 5-attempt limit, single use, parallel guesses.
- test_notify_outbox: no device or all failed means the notice is retried, for school, reminders, briefing and APK.
- test_learn_guard: new term (empty grades, new assignments) and a single broken fragment.
- test_parsers: saved HTML fixtures for learn and obs, plus maintenance and login pages.
- test_claude_run: `run` cannot start the agent or power actions unconfirmed; unmatched `run` doesn't say "Tamam".
- test_config: BOM, typo, unknown key and wrong type don't raise.
- test_backup_restore: restored copy opens with the app; corrupted source doesn't rotate good backups.
- test_scheduler: the morning job is recovered after a simulated sleep.
- test_router: comma-less "sonra" compound; `count_windows` in test mode (it currently raises TypeError because `_close_targets` returns None under `@real_effect(None)`, so "X kapat" can't be tested).
