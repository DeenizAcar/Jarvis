PERF REPORT (Jarvis, 23 Dec, ~00:00-00:45). No repo files edited by me; live service only got GETs.

CAVEATS
- Machine load swung 1-100% during the run (emulator, Gradle, Unreal, ffmpeg), so absolute numbers move. A/B pairs are the reliable part.
- The working tree was being edited concurrently (27 modified files; also a 0-byte server\probe.txt that is not mine). Check before acting.
- Already fixed there while I measured (verify and commit, do not redo):
  - load_config cache: 0.95 -> 0.15 ms, but those two runs were under different load.
  - last_seen written once a minute.
  - SQLite WAL.
  - Whisper local_files_only: model path lookup 521 -> 33 ms (n=5/20).
  - 127.0.0.1 served before Tailscale is ready. Log history: service start -> listening med 21 s, p95 237, max 796 (n=87).
- The live process (started 19:14) still runs the old code.

BIGGEST FINDING: the service runs at low priority
- Task Scheduler "Jarvis" has Priority=7. All live processes, claude.exe included: CPU BelowNormal (0x4000), I/O priority 1 (low), page priority 2 (low).
- Live /health:
  - 2.4-12 s stalls, repeatedly (n=20 runs: med 2.5 s, p95 6-8 s, max 10 s); first curl round 4.9-19 s.
  - 2-10 ms when it is warm and awake.
  - A 404 path (event loop only) stalls too, so this is not the threadpool or a handler.
  - Working set was seen at 27 MB and later 2.1 GB (commit 3.7 GB): it gets paged out.
- Whisper "93 s":
  - Starts that waited for Tailscale (= logins): load med 61 s, p95 146, max 279 (n=87).
  - Manual restarts: med 3 s, p95 5 (n=56).
  - Unbuffered read of the 1.5 GB model.bin takes only 1.27 s, so the disk is not the limit.
  - Cause (inferred): login contention combined with low CPU, I/O and page priority. The old HF online check added about 0.5 s or more.
- A/B at 74% CPU load, same code at low vs normal priority:
  - import jarvis.api.app: 7977 vs 2834 ms median (max 23.3 vs 6.6 s), n=5.
  - Tiny /health p95: 229 vs 21 ms (med 6.3 vs 3.5), n=30.
  - I did not reproduce the multi-second live stalls in the A/B, so the priority fix may not remove all of them. Re-run bench_live.py afterwards.

TABLE (sorted by user-visible gain)
| what | now (med/p95, n) | after | factor | effort | risk | exact change |
|---|---|---|---|---|---|---|
| 1 Process priority | see above | normal priority (A/B measured) | 2.8x load-time work, 11x p95 under load | XS | low; competes a bit more with games | scripts\jarvis-servis.ps1:58 add `-Priority 4` (owner runs `kur` as admin). No-admin alternative: in service.py main(), before _spawn: SetPriorityClass(0x20), NtSetInformationProcess(33 I/O=2, 39 page=5); children inherit. Code in perf\prio.py (tested only on a process that had lowered itself) |
| 2 Whisper junk audio | STT 406/1014 ms, max 21 312 ms (n=256). 21 s was a 3 s clip, unsure. 126 of 269 calls are "unsure" | worst case about 2-3 s (estimate) | ~7x worst case | XS | some hard audio gets no retry | jarvis/voice/stt.py ~l.139: add `temperature=0.0` (or [0.0,0.4]) and `without_timestamps=True`. The default retries up to 6 temperatures while holding _lock, blocking real commands |
| 3 VAD tail | fixed 800 ms on every voice command | 500 ms (estimate, -300 ms) | ~1.2x end to end | XS | cuts off slow speakers | hud/index.html:447 `silent >= 800` -> 500. Better: send speculatively at 400 ms, discard if speech resumes (-400 ms, M) |
| 4 TTS not streamed | uncached ElevenLabs 779/1544 ms (n=14); cached 12 ms | first audio about 250 ms (estimate) | ~3x for new sentences | M | cache write and fallback handling | tts.py _elevenlabs: use /stream; return StreamingResponse from _speech_response; HUD sets audio.src to a URL instead of awaiting blob() (needs an auth method for the URL). Pre-generating frequent replies is the cheaper half |
| 5 First "X aç/kapat" after 1 h idle | Get-StartApps in new PowerShell 1684/1916 ms (n=6) | about 0 (stale-while-revalidate) | >100x | S | newly installed app appears one call later | agent/apps.py start_apps: if the cache is non-empty return it and refresh in a thread; warm it in app.py lifespan. Also hit by any sentence ending in "aç" that reaches _git |
| 6 WoL info blocks first /api/status | 8255/11414 ms (n=4, loaded machine); redone every call if None | about 0 in the request | - | XS | none | app.py:237 _wol: compute in a lifespan thread, cache failure with a TTL. Android quick client readTimeout is 5 s (JarvisApi.kt:196), so it can time out if status uses it (not checked) |
| 7 PowerShell per light/Spotify/profile command | start 211/253 ms; +UIA assemblies 405; +inline C# 590; +window enumeration 672/828 ms; cold p95 4-5 s (n=10-12) | long-lived host: round trip 11/27 ms, enumeration 30/40 ms (n=30-100, measured) | ~20x overhead | M | hung host needs timeout and restart (copy agent/uia.py) | one `ps_host.py` as in uia.py; scripts become functions, Add-Type once. Also smartthings-isik.ps1 fixed sleeps (500 at l.52, 1200 after drag/click, 2500 toggle): poll Read-Level every 100 ms (saves about 1 s, estimate) |
| 8 HUD redraw cost (headless Edge, RTX, n=5 s per cell) | idle: 86 fps, 2.9/3.8 ms JS, 243% of one core. speaking: 81 fps, 3.6/5.8 ms, 246% | no shadowBlur + 2 batched tick strokes + 5 particle colour buckets + idle 30 fps: idle 25%; JS 0.9/1.4 ms; CPU per frame while speaking about 30 -> 4.6 ms | ~10x idle, ~6x per frame | S | loses the glow unless pre-rendered to an offscreen layer | hud/index.html: arc() shadowBlur; tick loop (one stroke per tick with shadowBlur 6 = 96 shadowed strokes); particle loop; frame() `if(state==='idle' && now-last<33)`. Halo gradient and pos arrays are also allocated per frame |
| 9 Filler sound timing | starts 1 s after listen returns = about 2.2 s after speech ends | about 1.5 s (estimate) | 1.5x perceived | XS | filler on fast local replies | hud/index.html FILLER_MS 1000 -> 400 |
| 10 Envelope (phone only) | 38/43 ms for a 9 s clip; 196/368 ms for 44 s (n=25) | 0.15 ms cache hit (estimate) | >100x, small in absolute terms | XS | none | tts.envelope: save .json next to the mp3. Android already fetches it in parallel |
| 11 test_agent.py | 7.2 s med (max 8.3), 19.3 s under cProfile with heavier load | 4.2 s med (max 5.8), n=3, 113 OK / 0 FAIL both | 1.7x | XS | none; the timeout is still exercised | tests/test_agent.py _fast_cfg confirm_timeout 2 -> 0.2; test DB synchronous=OFF. Also stub apps.start_apps: intents.route("hayır yeni sekmede aç") appears to start a real Get-StartApps (slowest check 9.5 s; inferred) |

HOT PATH (per call; calls per local request)
- require_device (1): 0.8-8 ms with the write, 0.3-0.8 without.
- _save (2, synchronous on the event loop): 0.8-9.6 ms, p95 27. kv_set commit: 0.27-8 ms. fsync cost follows disk load; my WAL A/B was noise-dominated (WAL was slower for _save in the second run), so claim no WAL speed-up.
- kv_get: 0.2-1 ms, 1-3 per route.
- route(): matched 0.36-0.65 ms; variant path 3 ms; "ödevlerim" 5.4 ms; unmatched 1.0-1.3 ms (n=60). 66 patterns, a full miss is 0.05 ms.
- load_config: 0 calls in route(), 1 in for_speech. for_speech 5 ms (parses two snapshot JSONs from KV).
- keyring CredRead: 0.24-0.55 ms (timed with a missing key, no secret read), 1 per synth. Cache path hash 0.5 ms; cache hit 0.15 ms; cache put with prune 4 ms.

LATENCY BUDGET (service healthy, voice via HUD, end of speech -> sound)
- Local command, cached reply: VAD 800 + STT 406 + HTTP/auth/DB about 20 + route 1-5 + TTS 12 + fetch/decode about 50 (estimate) = about 1.3 s. New sentence: about 2.1 s. After items 2, 3 and 4: about 0.9 s cached, 1.1 s new (estimate).
- Local command with PowerShell (light): add 3-9 s (router "yerlesim" seen at 7.7 s). Items 5 and 7 cut most of the launch overhead.
- Claude question: 800 + 406 + Claude 3100/5482 (n=15) + TTS 780/1544 = about 5.1 s median, 8 s p95; filler at about 2.2 s. After: about 4.2 s, filler about 1.3 s (estimate).
- Under load with today's priority, add seconds to any of these.

NOT WORTH OPTIMISING
- Router regexes, normalize, config parsing, keyring, hashing, TTS cache lookup.
- SQLite beyond what is already in the tree.
- Import laziness: api.app is 2.15 s med (sqlmodel 0.6, fastapi 0.56, school 0.26), paid once per start.
- tailscale.exe (90 ms, at start only).
- Minute jobs (publish.tick, announce_if_new): a KV read and a small file read. Their "missed by N s" warnings are a symptom of starvation, not a cost.
- Merging /api/voice/listen + /api/chat: saves milliseconds.
- GPU memory: 3.9 of 8 GB used in total.

SCRIPTS: C:\Users\deniz\AppData\Local\Temp\claude\s\739759906719\scratchpad\perf\
- Run from C:\GitHub\Jarvis\server with PYTHONDONTWRITEBYTECODE=1 PYTHONIOENCODING=utf-8 uv run --no-sync python <path>, one at a time.
- common.py (DB copy, deleted on exit), bench_hot.py, bench_route.py, bench_tts.py, bench_start.py, bench_proc.py
- bench_live.py, bench_live2.py (live GET stalls), proc_prio.py (live process priorities, read-only), prio.py, bench_prio.py (A/B)
- bench_hud.py (its B variants patch exact strings in index.html, so it needs updating after HUD edits)
- bench_tests.py, bench_tests_ab.py (with test_agent_fast.py, a snapshot copy: regenerate it after test edits)
- parse_log.py, bench_hf.py
- bench_http.py timed out on the stalled service; use bench_live.py instead.

The scratchpad is temporary, so copy the scripts elsewhere if they should survive.