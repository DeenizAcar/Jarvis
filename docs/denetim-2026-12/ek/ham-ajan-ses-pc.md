**Audit: computer-use agent, voice pipeline, PC control**

Nothing in the repo was edited or committed, and there were no real side effects (all I/O mocked). `tests/test_agent.py` and `tests/test_wake.py` pass (0 failures). `git status` shows untracked `server/jarvis/notify/outbox.py`, `server/jarvis/notify/toast.py`, `server/probe.txt` and `AGENTS.md`. I did not create them.

**Scripts**, all in `C:\Users\deniz\AppData\Local\Temp\claude\s\739759906719\scratchpad\agent\`: `harness.py` (shared mocks), `risk.py`, `loop.py`, `extra.py`, `speech.py`, `voice.py`, `pc.py`, with `.out` files.

Run with `cd /c/GitHub/Jarvis/server && JARVIS_NO_SCHEDULER=1 JARVIS_DATA_DIR=$(mktemp -d) PYTHONIOENCODING=utf-8 uv run --no-sync python <script>`.

Paths below are under `server/jarvis/` unless noted.

## Findings by severity

### Critical

| # | Title | file:line | Scenario and proof | Fix sketch |
|---|---|---|---|---|
| C1 | Keyboard activation skips the risk gate | `agent/core.py:293-326` | `risk.py`: Enter or Space with focus on "Evet" or "Gönder" passes. `loop.py`: tab, tab, enter in `then` runs without asking. | For enter/space, run RISKY and CONFIRM_BUTTONS on `snap["focus"]["name"]` and type. Re-snapshot before an activation key inside `then`. |
| C2 | Terminal and Run dialog commands run unasked | `core.py:87-90, 293-326` | Enter in PowerShell or cmd passes. So do `format d: /q /y` typed without newline, Enter in the Run window, and `open_app` "Komut İstemi", "PowerShell" or "Çalıştır". | Treat terminal and Run processes like MESSAGING (ask on Enter and on typing). Gate `open_app` for shells, registry, uninstallers. |
| C3 | Esc×2 during a confirmation does not cancel; a later "Evet" still executes | `core.py:207, 341-367, 445-457` | `loop.py` case 1: stop set, then yes → the click happens, then "STOPPED". Case 2: Esc alone waits the full timeout (3.0 of 3 s; 120 s live) with the question still open. | Esc callback should call `core.stop()`. After every `_confirm` and just before `_do`, `if run.stop.is_set(): raise Stopped`. |
| C4 | Macro replay has no context check | `core.py:568-630` (key `:550`) | Macro "içeriği temizle" (ctrl+a, backspace) learned in Notepad replays with a Word thesis in front, no question, reports success. | Store process and title class per step and abort on mismatch. Never save macros with nameless destructive keys. |
| C5 | Replay drops the model's `risk=confirm` | `core.py:606` | A step the model flagged, approved once, replays silently (`loop.py`). | Store the risk flag in the trace, or do not save macros that needed confirmation. |
| C6 | Unnamed or icon-only targets bypass the gate | `core.py:264-278, 299`; `scripts/uia-durum.ps1:43` | UIA drops nameless non-Edit elements, so the model clicks by x,y, `target=None`, and nothing is asked (e.g. a send icon). | Keep nameless buttons (use AutomationId or HelpText). Ask on coordinate clicks in messaging, banking or file windows. |

### High

| # | Title | file:line | Scenario and proof | Fix sketch |
|---|---|---|---|---|
| H1 | Risk words missing | `core.py:79-88` | Pass unasked: İlet/Forward, Kur/Install/Uninstall, Biçimlendir/Format, Sıfırla/Reset, Temizle/Clear all, Boşalt/Empty Recycle Bin, Discard, Don't save, Üzerine yaz/Replace, Kabul Ediyorum, I agree, Onaylıyorum, Allow all, Block, Call/Join, Run/Çalıştır, Havale Yap, Hesabımı Kapat, "Tamam(&O)", "Evet (E)". | Extend the list; strip accelerators before CONFIRM_BUTTONS; match with a shared Turkish casefold. |
| H2 | Key aliases and order bypass RISKY_KEYS | `core.py:83-86, 305`; `winio.py` `parse_keys` | `control+w`, `control+f4`, `control+shift+delete`, `control+enter`, `f4+alt`, `delete+shift` pass. `enter+ctrl` in Gmail passes and presses Enter before Ctrl. Explorer `ctrl+d` (delete) and Gmail single-key `#` typed also pass. | Normalize to a set of VK codes, send modifiers first, compare sets. Any combo containing enter in messaging asks. Add per-app shortcuts. |
| H3 | Password field writable | `core.py:440, 535, 605-621` | `key a`, `key b`, `key 1` and `ctrl+v` go into a password field. `then: tab → type` uses stale focus. Replay types into a password field. | Check current focus before every key or type in `_do`, `_sequence` and `_replay`. |
| H4 | No screen re-check after approval or model latency | `core.py:445-457` | The window changes while the question is open, and the old coordinates are still clicked. The foreground changes during the model call, and text is typed into the other window. | Compare `foreground()` with `fg0` before `_do`. After a confirmation, re-snapshot and re-find the target, else replan. |
| H5 | `then` judged with the old title | `core.py:520-545` | `ctrl+2` (switch to Gmail tab) then `enter` runs unasked. The hwnd check cannot see tab switches. | Stop the sequence after tab or navigation keys, or re-read the title. |
| H6 | Backslash URL gets through the safe list | `core.py:329-338` | `https://evil.example\@google.com/x` and `https://evil.example\.google.com` pass. `urlsplit` differs from browser (WHATWG) parsing, which treats `\` as `/`. Gate result reproduced; browser behaviour is from the spec, not run. | Reject `\`, userinfo, whitespace and control characters; require scheme http/https. |
| H7 | Safe domains allow prefill, redirect and exfil | `core.py:92-95` | Gmail `?view=cm&to=...&body=...`, `web.whatsapp.com/send?text=`, `google.com/url?q=`, and arbitrary query data to github all pass. | Ask for send/compose/redirect paths and for long query text not found in the task. |
| H8 | Confirmation answers are untagged and unlocked | `core.py:179-188` | A second "evet" 50 ms after question 2 appears approves it (`extra.py`, both clicks ran). Race: phone "No" then PC "Yes" leaves final answer True (`loop.py`, window widened 50 ms). The overlay reply also carries no id (code reading). | Lock and first answer wins. Ignore voice answers for about 1.5 s after a question appears. Send the id through the overlay. |

### Medium

| # | Title | file:line | Scenario and proof | Fix |
|---|---|---|---|---|
| M1 | Teach mode types and presses Enter | `core.py:422, 469` | `open_app` + `then [type, enter]` runs in teach mode. | Skip `then` when `run.teach`. |
| M2 | Malformed model JSON crashes the task | `core.py:420-469, 520` | List answer, int `text`, dict or str `then`, list `keys` → AttributeError, TypeError, KeyError. String element or float x is only rejected. | Validate and coerce the action first; count failures and replan. |
| M3 | "done" and replay success unverified | `core.py:426, 590-630` | `done` on step 1 ("Mail gönderildi") is accepted with no action. A replay whose `then` aborted still says "aynı adımlarla yaptım". | Require an observed action for effectful tasks; make `_sequence` return success. |
| M4 | No repeat detection | `core.py:389` | The same click is done 20 times. | Fail after 3 identical actions with unchanged elements. |
| M5 | Macro key collisions | `core.py:550` | "1,5 saat ayarla" and "15 saat ayarla" share a key. "IŞIK" becomes "işik". `macro_forget` has no caller outside `core.py` (grep). | Use `normalize` but keep digit separators; add a voice "bunu unut". |
| M6 | `_FOREIGN` check is both loose and noisy | `core.py:281-290` | `li@okul.edu` passes when the task says `ali@okul.edu` (substring). `rapor.docx`, `main.py`, `2026-12-22`, `1000000` ask needlessly. | Compare whole tokens; exclude file extensions and ISO dates. |
| M7 | Needless questions | `core.py:79` | Ödevler, Ödevlerim, Ödev Teslim Tarihleri (`öde\w*`), Gönderilenler, Paylaşılanlar, Yayınlar, Daha fazla yükle, Siparişlerim, Ödeme Geçmişi, Order by name, Abonelikler, Yeniden yükle; Enter in the Gmail search box. | Use explicit verb forms; exempt navigation items and search fields. |
| M8 | TTS caches empty or corrupt audio forever | `voice/tts.py:83-96, 158` | An empty ElevenLabs 200 is cached; a zero-byte file is served as `cached=True` (`voice.py`). | Require a minimum size and mp3 header; write tmp then `os.replace`; delete bad hits. |
| M9 | Cache write or prune errors lose the audio | `tts.py:83-89` | `OSError` from `_cache_put` escapes `synthesize` with no edge fallback. Six-thread stress with cap 5 leaked FileNotFoundError and PermissionError (artificial load). | try/except around put and prune. |
| M10 | Usage endpoint failure is never cached | `tts.py:125` | 5 new sentences made 5 usage requests (10 s timeout each when offline). | Cache the failure for the TTL too. |
| M11 | Uncancellable sleep and lock | `modules/pc.py:109-135` | "bilgisayarı uyut" then "iptal" within the delay: `cancel_shutdown` is False, `route("iptal")` returns None, the PC still sleeps. | Keep the Timer and cancel it in `_iptal`. |
| M12 | Spotify reports success when the script dies | `modules/spotify.py:56-59, 173-188` | returncode 1 with empty stdout → "Devam ediyor", "Durdurdum", "Geçtim", "Chill çalıyor". | Require returncode 0 and an OK, ALREADY or PLAYING line. |
| M13 | Güzin match is a substring | `modules/watch.py:51-55` | With name "Ali", both "Halil" and "Aliye Teyze" alert (and would open WhatsApp). | Match whole words. |
| M14 | Left/right wrong with 3 monitors | `modules/commands.py:348-358`, `pc.py:319` | "sağ" maps to "yan", which is the LEFT monitor (x=-1920). | Return a monitor index or rect, not ana/yan. |
| M15 | STT hallucination list is narrow | `voice/stt.py:114, 154` | With faked segments, these are accepted in the follow window: "Alt yazı M.K.", "Altyazı: M.K.", "Abone ol", "Abone olmayı, yorum yapmayı unutmayın", "Thank you.", "Thanks for watching!", "Sesli Betimleme", "Teşekkür ederim." (the last may be real). `no_speech_prob` is ignored. | Normalize before matching, add exact-match phrases, use `no_speech_prob` and `compression_ratio`. |
| M16 | Mouse users do not share a lock | `smartthings.py`, `control_center.py`, `spotify.py`, agent `winio` | Separate locks (confirmed); the agent takes none. A light command, mode or Güzin WhatsApp popup can steal focus mid-task. Collision itself unverified. | One global input lock; the agent holds it per action. |
| M17 | `spotify.play` search is not test-guarded | `spotify.py:155` | Code reading: `os.startfile("spotify:search:...")` is unguarded, so a test can open Spotify. `pc.lock` and `watch._open_whatsapp` window calls are also unguarded. | Add `@real_effect`. |

### Low

- Title-case guess uses `.upper()`: "istanbul ışıklar" → "Istanbul Işıklar" (`spotify.py`, about line 148; reproduced).
- `spotify.volume(delta=1)` presses the key 0 times and says "Sesi açtım" (reproduced).
- `commands.place(..., "yan")` with one monitor returns success without moving. The router guards it correctly ("Tek monitör görüyorum"), so this only affects direct callers.
- A 20,000-character `type` is accepted with no length cap (about 4 minutes of typing).
- Sensitive windows (bank, password manager) are screenshotted and sent to Gemini (code reading; already a pending owner decision).
- `SendInput` return value is ignored, so failures into elevated windows report "ok" (code reading, unverified).
- Stuck modifiers after abort: found no realistic path, since `press` is atomic apart from a 30 ms sleep (code reading).
- Hotword echo: "Jarvis OBS IEULearn ..." would be accepted as a command if Whisper emitted it on noise. Acceptance reproduced; the echo itself is unverified.
- `_monitor_of` with minimized windows or before the DPI-aware call: unverified.

## speech_text / clean outputs (103 inputs, `speech.py`)

**Definitely wrong (the text is altered or damaged):**

| Input | Got | Expected |
|---|---|---|
| `5 > 3` | `5 3` | beş büyüktür üç |
| `a >= b` | `a = b` | a büyük eşit b |
| `2*3=6` | `23=6` | iki çarpı üç eşittir altı |
| `C# ödevi` / `F# dili` | `C ödevi` / `F dili` | si şarp ödevi / ef şarp dili |
| `Kanal #3` | `Kanal 3` | kanal üç |
| `dosya_adi.py`, `deniz_acar@example.com` | underscore removed | "alt çizgi", or a space |
| URL with `_ # *` | `courseview?id=3top`, `v=abc` | "bağlantı" or the domain only |
| `[Ödev](https://x.com/a_(b))` | `Ödev)` | Ödev |
| `![resim](a.png)` | `!resim` | resim, or nothing |
| `00:00` | `sıfır` | gece on iki / sıfır sıfır |
| `00:30` | `sıfır otuz` | sıfır otuz is acceptable; "gece yarım" is nicer |
| `16:10 ekran oranı`, `Jn 3:16` | read as clock times | on altıya on / unchanged |
| `12:00-13:30` | `on iki-on üç otuz` | on ikiden on üç otuza |
| `Java (MBP 205) sınavı` | `Java (Java) sınavı` | Java sınavı |
| fenced code block | `python print(1)` | omit, or "kod bloğu" |
| markdown table | pipes and `\|---\|` kept | Ders Java, not 85 |
| list, strike-through | `- madde bir - madde iki`, `~~...~~` kept | madde bir, madde iki / plain text |

**Passed to TTS unchanged (how ElevenLabs or edge pronounce them is unverified):**
`24:00`, `12:05:30`, `saat: 9.30`, `15.00 te`, dates (`22.12.2026`, `22/12/2026`, `2026-12-22`), `1.234,56 TL`, percent (`%45`, `45%`, `%12,5`), currency (`₺150`, `$20`, `€5`), `-5 derece`, `5-10`, `1/2`, `7/24`, `±2`, `25°C`, `90 km/s`, `Dr./Prof./vb./örn./vs./No:`, emoji, `→ ✓ • ≈ ~`, phone numbers, IP, `v0.5.3`, `IV.`, `A+B`, `&`, `@kullanici`, bare URLs.
Expected normalizations include "yüzde kırk beş", "yüz elli lira", "eksi beş derece", "yirmi iki Aralık iki bin yirmi altı"; strip emoji and arrows; expand abbreviations.

**Correct:** 11:30, 09:05, 23:59, "Saat 21.45", "Saat 9.30", markdown bold, italic, headings, quotes, inline code, simple links.

The TTS cache key does include engine, voice, model and speed (edge: voice and rate) (code reading). Growth is capped at 400 files.

## Earlier fixes confirmed

- "evet" after an unrelated sentence no longer shuts down (`extra.py`).
- "ekranı kapat" routes to `ekran_kapat`.
- "ekranda ne yazıyor", "bilgisayarda ne var", "chrome aç please" do not start the agent.
- "ceviz" is not "Jarvis".
- Newline typing, `win+r`, `alt+f4`, `ctrl+w`, Evet/Tamam/OK clicks and unknown domains are gated (`test_agent.py`). The holes around them are C1, H2 and H6.
- A 429 from all models raises QuotaError (`test_agent.py`).
- Per-text TTS lock (hata 20): code reading only.

## Tests worth adding

- Table test from `risk.py`: aliases, key order, focus plus Enter/Space, `open_app`, URL tricks, and a must-not-ask list. Some of its "want ASK" rows are judgment calls (Ara, Devam, ctrl+s, win+l, alt+space), so trim them first. Current result is 107 mismatches of 150.
- Stop or Esc during a confirmation, then yes: nothing executes.
- Foreground change during model call or confirmation: no input.
- Macro replay in a different window, and after a `risk=confirm` step.
- Password focus for key, `then` and replay.
- Fuzz malformed actions.
- `speech_text` golden table.
- TTS: empty, corrupt or failing cache and usage.
- "uyut" then "iptal".
- Spotify empty-output failure.
- Three-monitor left/right.
- Watch whole-word matching.

**Suggested fix order:** C3 (a few lines), then C1/C2/H2 together, then C4/C5, H3/H4, H6.