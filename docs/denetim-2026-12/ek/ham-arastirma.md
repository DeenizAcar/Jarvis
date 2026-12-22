# Jarvis product research (22 Dec 2026)

Repo was only read; I only created the empty scratchpad `ideas` folder. The live service was not contacted. Already planned items (test report §4-6, skydive report) are not repeated as new ideas.

Still open from those reports, going by the git log and devir.md: persona, dialog core, read tools for the brain, long-term memory, phone resilience.

**Urgent finding that changes an open owner decision:** the SmartThings API route in test report §6 is **no longer free**.
- Developer Plan from 4 Nov 2026. API keys of accounts without a plan are deactivated from 15 Dec. ([SmartThings blog](https://blog.smartthings.com/smartthings-updates/smartthings-api-additional-details-for-developers-and-business-partners/))
- About $4.99/month (June post and [Android Authority](https://www.androidauthority.com/smarthings-api-paid-tiers-3681929/); the later post says details may change).
- New personal access tokens live 24 h. Long-lived ones created before 30 Dec 2024 still work for now ([community notice](https://community.smartthings.com/t/update-on-long-lived-personal-access-tokens-pats-expiration-delayed-new-features-coming/314618)).

## 1. Comparison
Y = yes, ~ = partial, N = no, ? = not confirmed. Cells marked * are from general knowledge, not checked this session.

| Feature | Jarvis | Home Assistant Assist 2026.12 | OpenVoiceOS | Leon 2.0 (dev preview) | Pipecat | LiveKit Agents | Open Interpreter (Rust) |
|---|---|---|---|---|---|---|---|
| Wake word | ~ (name found in Whisper text, HUD only) | Y (Okay Nabu, Hey Jarvis, Mycroft; second check in Labs) | Y* | ? | plugin* | plugin* | N (no voice mentioned) |
| Barge-in | **N** | ? | ? | ? | Y | Y | N |
| Semantic end-of-turn | N (0.8 s silence) | ~ (improved detection) | N* | ? | Y (Smart Turn) | Y | N |
| Timers that survive restart | N (in memory) | Y (new Timer list) | Y* | ? | DIY | DIY | N |
| Long-term memory | N | ? (satellites do not know who speaks) | ? | ~* | not found | not found | ? |
| LLM tools / MCP | ~ (no brain tools) | Y (MCP server) | ~* | Y (agentic) | Y | Y | Y |
| PC computer use | **Y** | N | N | ? | N | N | Y (QA skill) |
| Smart home breadth | ~ (1 light) | **Y** | ~* | ~* | N | N | N |
| Satellites / multi-room | ~ (PC + phone) | Y | Y* | ? | transport | SIP/WebRTC | N |
| Speaker ID | N | N | ? | ? | ? | ? | N |
| Turkish school, deadlines, phone approval | **Y** | N | N | N | N | N | N |

Jarvis is ahead on PC control and his own life context. It is behind on conversation mechanics (barge-in, turn end, wake), persistence and memory. Do not migrate to any of these; borrow parts.

## 2. Technology picks, one per topic

**a) Features to borrow: Home Assistant's patterns, not the platform.**
- Borrow: persistent timer list, wake word plus command in one breath, second-stage wake verification, read-only tool exposure by default.
- Licence Apache-2.0*. Adopting HA itself means another always-on server on a gaming laptop.
- Source: [2026.12 release](https://www.home-assistant.io/blog/2026/12/02/release-202612/). Only the first 100k characters were read.
- Open Interpreter is now a Rust coding agent forked from Codex ([repo](https://github.com/openinterpreter/open-interpreter)); not useful here.

**b) Turn end: Smart Turn v3.2.** (The one pick for this group; companions listed below.)
- BSD-2. Turkish is among 23 languages. 8 MB int8 ONNX, about 10-100 ms on CPU, up to 8 s of 16 kHz audio ([README](https://raw.githubusercontent.com/pipecat-ai/smart-turn/main/README.md)).
- Risk: accuracy on his Turkish short commands is unmeasured.
- Companions:
  - **Silero VAD**: MIT, under 1 ms per 30 ms chunk ([repo](https://github.com/snakers4/silero-vad); one badge says CC BY-NC, so check the LICENSE file).
  - **Wake word**: openWakeWord `hey_jarvis`. Code Apache-2.0, pretrained models **CC BY-NC-SA** (fine for personal use), English only, v0.6.0 from Feb 2024, onnxruntime on Windows ([repo](https://github.com/dscripka/openWakeWord)). Bare "Jarvis" stays with `voice/wake.py`.
  - **[livekit-wakeword](https://github.com/livekit/livekit-wakeword)** (Apache-2.0) can train any language, but its synthetic speech comes from LiveKit cloud TTS, so it may not be free; Windows support is unstated.
  - **Echo cancellation**: first try the browser's own `echoCancellation` in the HUD (no package). Later, for a Python front end, [aec-audio-processing](https://pypi.org/project/aec-audio-processing/) 1.0.1, BSD-3, Windows wheels for CPython 3.11-3.13.

**c) Voice: trial FreyaTTS-small as local TTS; keep large-v3-turbo for STT.**
- [FreyaTTS-small](https://huggingface.co/freyavoice/Freya-TTS): Apache-2.0, Turkish only, one voice, 183M parameters, about 1.5 GB VRAM. Real-time factor 0.1 and first audio about 0.5 s **on an RTX 4090**; expect slower on a 5060 laptop (not measured). Self-reported WER 8.0%. Streaming API not documented. Young project.
- [Piper](https://pypi.org/project/piper-tts/) 1.9.2 (GPL-3): the [tr_TR folder](https://huggingface.co/rhasspy/piper-voices/tree/main/tr/tr_TR) now shows only `dfki`, which is [CC BY-NC-SA](https://huggingface.co/rhasspy/piper-voices/blob/main/tr/tr_TR/dfki/medium/MODEL_CARD). Offline CPU fallback only.
- [Chatterbox](https://github.com/resemble-ai/chatterbox) has Turkish (MIT) but has been retired since Aug 2026. Do not start on it.
- EMA Lightning (Apache) showed up in search; its page returned 401, so unconfirmed.
- STT: no Turkish alternative has a comparable independent benchmark. A [turbo Turkish fine-tune](https://huggingface.co/selimc/whisper-large-v3-turbo-turkish) reports 18.9% WER on Common Voice, with no baseline shown. Measure on his own audio first (idea 7). `stt.py` already passes `hotwords`; make that list dynamic.

**d) Intent classification: multilingual-e5-small, embeddings plus nearest example, no local LLM.**
- MIT, Turkish listed ([card](https://huggingface.co/intfloat/multilingual-e5-small/raw/main/README.md)).
- From general knowledge, not confirmed: 118M parameters, 384 dimensions, needs the `query: ` prefix, about 5-20 ms per short sentence on CPU. No Turkish latency benchmark found.
- Risks: negation ("kapatma") lands near "kapat". Never use it for power, agent, send or publish.
- A 4B local LLM would compete with Whisper and games for VRAM.

**e) Speaker verification: sherpa-onnx with a CAM++ embedding.**
- 2.0.4 (9 Dec 2026), Apache, Windows wheels ([PyPI](https://pypi.org/project/sherpa-onnx/)). Models about 26 MB and up ([mirror](https://huggingface.co/csukuangfj/speaker-embedding-models/tree/main)).
- Lighter than SpeechBrain plus torch, which the test report proposed.
- Risks: 1 s commands are unreliable; check each model card's licence (not confirmed). Treat it as a filter, never as authentication. Phone confirmation stays.

**f) Lights: keep the UI automation; move to local Matter only if the bulb supports it.**
- First step: read the bulb model in the SmartThings app.
- If Matter: share it to a second controller (multi-admin*). [python-matter-server](https://github.com/matter-js/python-matter-server) is archived; the replacement is matter.js based ([HA post](https://home-assistant.io/blog/2026/06/23/the-matter-upgrade-youve-been-waiting-for)), Apache-2.0*. Running it standalone on Windows is unconfirmed (mDNS/IPv6 risk).
- The SmartThings API costs money now (see top).

**g) Android: ROLE_ASSISTANT plus a Quick Settings tile first.**
- The role exists since API 29 and is user-granted ([RoleManager](https://developer.android.com/reference/android/app/role/RoleManager#ROLE_ASSISTANT)). Samsung lets the side-button long press be changed to another assistant ([support](https://www.samsung.com/uk/support/mobile-devices/how-to-customise-the-side-button-with-new-features-on-your-galaxy-phone-and-tablet/)). Whether a sideloaded app appears in that list on One UI is **unconfirmed**.
- [Tile](https://developer.android.com/develop/ui/views/quicksettings-tiles): `requestAddTileService` from Android 13.
- [Live Updates](https://developer.android.com/develop/ui/views/notifications/live-update): only ongoing, user-started, time-sensitive work (agent task, timer, publish countdown), not upcoming deadlines.
- On-device tr-TR: call `isOnDeviceRecognitionAvailable`, `checkRecognitionSupport`, `triggerModelDownload` ([docs](https://developer.android.com/reference/android/speech/SpeechRecognizer)). Turkish on the S24 FE is unconfirmed; test on the device.

**h) Memory: one plain SQLite `fact` table with FTS5, no vectors yet.**
- A few hundred facts fit a keyword search plus an "always include" set.
- Columns: subject, predicate, value, source message, confidence, confirmed_at, expires_at, sensitive.
- [sqlite-vec](https://github.com/asg017/sqlite-vec/releases) (stable 0.1.9, still pre-1.0) can come later, reusing the e5 vectors.
- Risk: Turkish I/İ and suffixes in FTS; normalise with `tr_lower` and use prefix or trigram search.

## 3. Ideas
Format: value 1-5 / effort / dependency / D = needs Deniz's decision. ★ = top 10.

**Conversation and voice**
1. ★ Smart Turn instead of fixed silence: 5 / M / onnxruntime, model / D (download)
2. ★ Barge-in in the HUD via browser echo cancellation: 5 / M / none / no
3. Send audio to STT at 0.3 s pause and discard if speech resumes: 4 / S / with 1 / no
4. Build Whisper hotwords from installed apps, Steam games, playlists, course names: 4 / S / none / no
5. "Onu demedim, X dedim" saves a mishearing alias: 4 / S / alias table / no
6. "Tekrar et", "yavaş söyle", "ekrana yaz": 3 / S / none / no
7. ★ His own utterance test set (audio, expected text, intent): 5 / S / recording / D
8. ★ Semantic router in shadow mode, log only: 4 / M / e5-small / D
9. "Neden öyle yaptın?" reads the last route, timing and source: 3 / S / timing log / no
10. Sunday digest of failed or slow utterances with proposed patterns: 4 / S / `message` table / no
11. Speaker check only on the follow-up window: 3 / M / sherpa-onnx / D
12. ElevenLabs budgeter: monthly pace decides ElevenLabs or edge per reply: 3 / S / quota API / no
13. Overnight pre-render of the most repeated replies: 3 / S / TTS cache / no
14. Blind A/B of FreyaTTS against ElevenLabs on 20 of his sentences: 3 / M / model / D

**PC**
15. ★ Claude Code bridge: "Claude bitirdi / onay bekliyor" by voice and phone: 5 / S / Claude Code hooks / D (settings change)
16. ★ Game and VRAM governor: 5 / M / nvidia-smi, fullscreen detection / no
17. Jarvis yields Claude quota while he is coding (Haiku for chit-chat): 3 / S / usage signal / D
18. Battery and thermal policy: unload Whisper or use CPU int8 on battery: 3 / S / none / no
19. ★ Privacy gate: guest mode and headphone-aware speech: 5 / S / audio device check / no
20. Global mute hotkey with visible mic state: 3 / S / none / no
21. Study session: Quiet profile, light, Discord closed, timer, minutes logged per course: 4 / S / modes / no
22. Local "how long did I study or game today" from foreground window samples: 3 / M / none / D (privacy)
23. Dev voice commands: repo status, last commit, run tests: 3 / S / fixed allowlist / no
24. Nightly read-only canary for UIA selectors (Spotify, SmartThings, Control Center): 4 / S / scheduler / no
25. HUD result cards (deadline table, absence bars) beside the spoken short answer: 4 / M / SSE or poll / no

**Phone**
26. ★ Side button and Quick Settings tile open push-to-talk: 5 / M / APK / D (assistant role)
27. ★ Home screen widget from a cached snapshot, works with PC off: 5 / M / Glance / D (library)
28. ★ Share or photograph to Jarvis: becomes a deadline, note or reminder: 5 / M / Gemini free tier / D (data to Google)
29. Persisted timers, plus a phone alarm through `AlarmClock` intents so they ring with the PC off: 4 / S-M / APK / no
30. Bedtime check: first event tomorrow, propose an alarm: 4 / S / calendar, 29 / no
31. Live Update for a running agent task and the publish countdown: 2 / S / Android 16 / no
32. Clipboard and link hand-off both ways ("bunu telefona gönder"): 4 / S / FCM / no
33. "Ödev dosyamı telefona gönder" from an allowlisted folder: 3 / M / download endpoint / D
34. Encrypted nightly DB copy to the phone, with a restore drill: 3 / M / storage / D
35. Arrive-home greeting or lock PC on leaving, from phone Wi-Fi state: 2 / M / permissions / D

**Student**
36. Syllabus PDF to exam and assignment dates, shown as a summary before adding: 5 / M / calendar write, approval / D
37. Backplanner: fits study blocks into free calendar slots before each deadline: 4 / M / calendar / D
38. "Sıradaki dersim hangi sınıfta, ne zaman?": 4 / S / calendar location / no
39. New course material on IEULearn: notify, then download into a course folder: 4 / M / learn.py / D (downloads)
40. IEULearn announcements watcher (cancelled class, room change): 5 / S-M / learn.py / no
41. Voice quiz from his own notes with spaced repetition: 4 / M / Claude quota / D
42. Lecture recording to transcript and summary: 4 / M / large storage / D (consent rules)
43. Term GPA what-if from weights: 3 / S / grade pages, syllabus / no
44. Cafeteria menu in the morning brief: 2 / S / public page, unverified / no
45. İzmir bus or İZBAN next departures: 3 / M / city open data, unverified / D
46. "Not al" capture with time and foreground window, reviewed in the evening: 4 / S / table / no
47. "Dün ne yaptım" digest from Jarvis actions, git and calendar: 3 / M / logs / D

### Design of the top 10

**1. Smart Turn**
- Files: `hud/index.html`, new `voice/turn.py`, `api/app.py` (`/api/voice/listen`).
- Flow: after 0.3 s silence the HUD posts the buffer; the server scores it. Complete goes to Whisper. Otherwise return `{incomplete:true}` and the HUD keeps appending, with a 1.5 s hard cap.
- Failure: model missing or slow falls back to the 0.8 s rule. Log early cuts (a follow-up within 1 s) to tune the threshold.

**2. Barge-in**
- Files: `hud/index.html`, `voice/wake.py`.
- Flow: `getUserMedia({echoCancellation:true})`, noise suppression still off. Keep VAD running during TTS. Sustained speech ducks playback to 20%. STT then accepts only "Jarvis" or "dur"; a match stops audio and follows the normal path, else volume returns.
- Failure: echo leaks on laptop speakers, so auto-disable when the transcript overlaps the text being spoken. Check that turning AEC on does not hurt the weak Realtek mic.

**7. Own-voice test set**
- Files: new `tests/eval_voice.py`, `voice/stt.py`, data under `%LOCALAPPDATA%\Jarvis\eval` (never in git).
- Flow: a "bunu test için sakla" command stores the last audio; he confirms text and intent once. The script reports WER, intent accuracy and p50/p95.
- This is the gate for any STT model, hotword, VAD or router change. Failure: the set drifts to easy sentences, so add every real miss.

**8. Shadow router**
- Files: new `router/semantic.py`, call in `router/intents.py` miss path, examples generated from `tests/test_router.py`.
- Flow: on a miss, log top intent, score and margin next to what Claude chose. Enable per intent only after a week with zero wrong high-margin hits, and only for read-only intents.
- Failure: negation and suffixes; block any utterance containing a negative verb form.

**15. Claude Code bridge**
- Files: new `POST /api/local/event` in `api/app.py` (loopback token), `scripts/claude-hook.ps1`, user Claude `settings.json` (his approval).
- Flow: Stop and Notification hooks send project folder and event type only, never prompt text. Jarvis speaks it if he is away from the terminal, or pushes FCM.
- Failure: the hook must time out in about 1 s and ignore errors so it never blocks Claude Code. Exclude Jarvis's own `claude -p` workspace to avoid loops.

**16. Game and VRAM governor**
- Files: new `modules/resources.py`, `voice/stt.py`, `notify`, `modules/selfcheck.py`.
- Flow: every 30 s check for a fullscreen app and free VRAM. In game: unload Whisper or switch to CPU int8 small, stop continuous listening, send speech to the phone or a short chime.
- Failure: reload delay after the game, so reload on the first idle minute. False positive on fullscreen video, so also require a Steam appid or high GPU use.

**19. Privacy gate**
- Files: `voice/speech_text.py`, `router/intents.py`, `modules/watch.py`, `modules/briefing.py`.
- Flow: each reply is tagged sensitive or not (grades, attendance, partner's name, messages). If "misafir var" is on, or output is speakers with another app in a call, say "ekrana yazdım" and show text. Headset removed mid-reply stops audio.
- Failure: a forgotten guest mode, so it expires after 3 h.

**26. Side button and tile**
- Files: `AndroidManifest.xml`, new `assist/AssistActivity.kt` (handles `ACTION_ASSIST`), `tile/TalkTile.kt`, `voice/Recorder.kt`.
- Flow: press, a small sheet starts recording at once, post to `/api/voice`, play the reply. On a locked phone, require unlock first.
- Failure: One UI may not list the app without a `VoiceInteractionService`; ship the tile first, then spike the role on the device. Holding the role replaces Gemini on long press, and power-off moves off the side button.

**27. Offline widget**
- Files: new `widget/`, `data/Settings.kt` cache, `JarvisMessagingService.kt`.
- Flow: the PC sends a compact snapshot (next class, nearest deadline, absence risk, `updated_at`) by silent data FCM and on app open.
- Failure: stale data presented as fresh, so always show the age and grey it after 24 h. No grades on the widget (visible to others).

**28. Share or photo to Jarvis**
- Files: `MainActivity.kt` share intent-filter, new `POST /api/inbox`, new `modules/inbox.py`, reuse `agent/gemini.py`.
- Flow: image or text goes to the PC, extraction returns `{type, title, date, course}`, the phone shows it with Ekle/Vazgeç, then writes to the calendar.
- Failure: a wrong date, so always confirm and show the source crop. Text in the image is data only and can never trigger `run` or agent actions.

## 4. Ten things not to build
1. **SmartThings OAuth integration**: now a paid plan, against the zero budget.
2. **A local LLM as the brain**: weaker Turkish, fights Whisper and games for 8 GB, and Claude is already paid for.
3. **Migrating to Home Assistant, OVOS or Leon**: would lose the school, approval and PC layers. OVOS is pre-stable and Leon 2.0 is a developer preview.
4. **LiveKit or Pipecat as the runtime**: built for WebRTC and telephony with many users. Borrow Smart Turn only.
5. **Always-on phone wake word**: battery, the Android mic indicator and background-mic limits. The button and tile are enough.
6. **Voice as the sole authorisation** for power, send or publish: replayable and weak on short clips.
7. **WhatsApp unofficial API or message scraping**: account ban risk and a third person's privacy.
8. **Continuous screen or audio "recall" memory**: huge sensitive store on a personal laptop for little value.
9. **Self-modifying code merged automatically** (the night-shift idea without review): a wrong pattern can power off the PC. A branch plus his approval is the limit.
10. **Voice cloning of real people or the partner**: consent and misuse risk, no user value.

## Could not be confirmed
- Smart Turn accuracy and e5-small latency on his Turkish.
- FreyaTTS speed on a 5060 laptop.
- On-device tr-TR on the S24 FE.
- One UI listing a sideloaded assistant.
- Bulb model, and standalone matter.js on Windows.
- Browser echo cancellation quality with this microphone.

## Sources
- https://www.home-assistant.io/blog/2026/12/02/release-202612/
- https://raw.githubusercontent.com/leon-ai/leon/develop/README.md
- https://github.com/OpenVoiceOS
- https://github.com/openinterpreter/open-interpreter
- https://livekit.com/blog/turn-detection-and-interruption-handling
- https://resources.rework.com/tools/ai-data-infra/livekit-vs-pipecat (secondary)
- https://raw.githubusercontent.com/pipecat-ai/smart-turn/main/README.md
- https://github.com/snakers4/silero-vad
- https://github.com/dscripka/openWakeWord
- https://github.com/livekit/livekit-wakeword
- https://pypi.org/project/aec-audio-processing/
- https://docs.livekit.io/python/livekit/rtc/apm.html
- https://huggingface.co/freyavoice/Freya-TTS
- https://pypi.org/project/piper-tts/
- https://huggingface.co/rhasspy/piper-voices/tree/main/tr/tr_TR
- https://huggingface.co/rhasspy/piper-voices/blob/main/tr/tr_TR/dfki/medium/MODEL_CARD
- https://github.com/resemble-ai/chatterbox
- https://huggingface.co/selimc/whisper-large-v3-turbo-turkish
- https://huggingface.co/intfloat/multilingual-e5-small/raw/main/README.md
- https://pypi.org/project/sherpa-onnx/
- https://huggingface.co/csukuangfj/speaker-embedding-models/tree/main
- https://blog.smartthings.com/category/developers/
- https://blog.smartthings.com/smartthings-updates/smartthings-api-additional-details-for-developers-and-business-partners/
- https://www.androidauthority.com/smarthings-api-paid-tiers-3681929/
- https://community.smartthings.com/t/update-on-long-lived-personal-access-tokens-pats-expiration-delayed-new-features-coming/314618
- https://home-assistant.io/blog/2026/06/23/the-matter-upgrade-youve-been-waiting-for
- https://github.com/matter-js/python-matter-server
- https://developer.android.com/reference/android/speech/SpeechRecognizer
- https://developer.android.com/reference/android/app/role/RoleManager
- https://developer.android.com/develop/ui/views/notifications/live-update
- https://developer.android.com/develop/ui/views/quicksettings-tiles
- https://www.samsung.com/uk/support/mobile-devices/how-to-customise-the-side-button-with-new-features-on-your-galaxy-phone-and-tablet/
- https://github.com/asg017/sqlite-vec/releases