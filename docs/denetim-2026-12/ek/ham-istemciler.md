CLIENT AUDIT (Android 0.5.4 + HUD). Repo untouched, no build, no calls to the live service. Harness (real HUD script, stubbed DOM/audio): C:\Users\deniz\AppData\Local\Temp\claude\s\739759906719\scratchpad\clients\hud_test.js. Its last case (6) crashes on a stub error; cases 1-5 ran and are the proof cited below. Everything about Android is code reading unless stated.
Paths: A = android/app/src/main/java/com/deniz/jarvis/

## 1. FCM answer ("Bildirim alacak cihaz yok")

Path: A/push/FcmRegistrar.kt:21-23 gets the token and POSTs it ONLY if `force || token != settings.sentFcmToken` (a phone-local cache) → server/jarvis/api/app.py:512 writes device.fcm_token → notify/fcm.py:95 is the only code that sets it to None (on UnregisteredError), silently: no log line, and `removed` is ignored by every caller except the `jarvis-notify` CLI.

Why it never comes back: the client never asks whether the server still has the token. Once the server drops it (or the DB is restored or replaced, or server_url changes), a phone whose token equals its cache never resends. Only the manual "Bildirim kaydını yenile" button (or unpair and pair) recovers.

Evidence (read-only DB and log):
- backups 12-16 and 12-17: token present (length 142). Backups 12-18 to 12-22 and live DB: NULL. The 12-18 backup was taken 18:35.
- phone's last request: 12-17 17:15:08 (service.log:4061). Nothing since, not even /health. `tailscale status` now: phone offline, last seen 3 days ago.
- so it was removed between 12-17 17:15 and 12-18 18:35. The first "cihaz yok" is 12-18 18:45. Probable trigger (inference): the calendar_sync send_data at 12-17 21:02, which produced no warning.
- the whole service.log (from 11-13 17:54) has ZERO `POST /api/devices/fcm`. The one registration predates the log (pairing), and no APK update since ever resent it.
- why FCM said Unregistered (uninstall, cleared data, invalidated token) cannot be determined from the PC. Deniz should open the app with Tailscale on and tap "Bildirim kaydını yenile". If FCM keeps returning the same dead token, it needs `FirebaseMessaging.deleteToken()` first; today's button does not do that.

Contributing defects:
- JarvisMessagingService.kt:19-22,44: onNewToken launches a coroutine and returns; onDestroy cancels the scope, so the POST can be cancelled. A failure (PC off, the usual case) is swallowed with no retry until a new ViewModel.
- MainViewModel.kt:91: syncPush runs only in `init`, not onResume or on reconnect.
- unpair() (:301) does not tell the server: the old device row and token stay, and re-pairing adds a second row.
- school.py:73-78 swallows send failure after the snapshot advanced, so the notification is lost for good.

Fix:
1. Client: POST the token on every app start, on the offline→online transition, and after onNewToken (runBlocking with timeout, as calendar_sync already does). The POST is idempotent; drop the cache condition. Or have /api/status return `push_registered:false` and on that do deleteToken() + getToken() + POST.
2. Server: log every removal. selfcheck "Bildirim" should check that a token exists, not only the Firebase key.
3. Server: keep an outbox for failed notifications and flush it on the next registration.
4. Add WorkManager (daily) so registration does not depend on opening the app.

## 2. Findings by severity

| Sev | Title | Where | Scenario / proof | Fix |
|---|---|---|---|---|
| Crit | FCM token lost permanently | see §1 | log + DB | see §1 |
| High | Mistyped PC address gives a crash loop | A/data/JarvisApi.kt:316, ui/MainViewModel.kt:310, :456, :538 | updateServerUrl validates nothing. `Request.Builder().url("100.119.168.10:8765")` (no http) throws IllegalArgumentException; syncCalendar/syncPush/send catch only ApiException. Each launch with calendar permission crashes, and Settings is hard to reach to fix it. Code reading | validate with `toHttpUrlOrNull()` before saving; wrap url() in raw() |
| High | Connection drop mid-response crashes the app | JarvisApi.kt:327-328 | only execute() is inside try; `body.bytes()` IOException (Tailscale switch, read timeout) escapes as non-ApiException into viewModelScope. Same class as the earlier item 17, not covered by that fix. Code reading | catch IOException around the whole `use` block |
| High | Minimised HUD goes deaf, music loops forever | hud/index.html:326-334, 364, 430 | music is stopped only by a rAF-driven fade. rAF does not run in a hidden/occluded window, so `music` stays non-null, onFrames returns forever and the looping track keeps playing. Code reading | fade with setInterval, or stop immediately if document.hidden; add a safety timeout |
| High | Steady noise freezes the VAD floor | hud:436-452 | floor adapts only below threshold. Harness 2: quiet room then steady rms 0.03 for 10 min gives 39 uploads (15 s each, back to back), floor stuck at 0.0030. A real command is buried in a chunk and the GPU stays busy | track a rolling minimum / percentile, also during segments; if a segment hits 15 s, set floor = that segment's low percentile |
| High | Duplicate mic/VAD start; leaked mic streams | hud:259-276, 405-422, 511-516 | no in-flight guard: prewarm() and startListen() both pass `!micStream`. Harness 1 (load + one key): 3 getUserMedia calls, 2 worklet nodes, 0 tracks stopped. Extra streams are never released. Two nodes would double every frame (in a real browser that depends on whether the second addModule rejects: not verified) | cache the openMic and startListen promises |
| High | Device change or sleep leaves HUD deaf but saying "Dinliyorum" | hud:259-266, 405-424 | no `track.onended`, `devicechange` or `audioCtx.onstatechange`; a dead stream is non-null, so it is never reopened (JBL connect/disconnect, resume from sleep). addModule rejection is also unhandled. Code reading | on ended/devicechange/state!=running: tear down lsNode and micStream, restart; watchdog "no frames for 5 s" |
| High | Android exit confirmation missing (owner rule) | no BackHandler anywhere (grep) | back on any page closes the app at once | BackHandler + "Programdan çıkmak istiyor musunuz?" |
| Med-High | Any installed app can approve a risky agent step | A/MainActivity.kt:49-66, manifest exported launcher; agent/core.py:179-182 | explicit intent with action=agent_confirm, answer=true and no confirm_id: the server accepts None as "whatever is pending". publish_cancel likewise. Code reading | send notification actions to a non-exported receiver/activity; require confirm_id from the phone |
| Med | Phone TTS "X yazdı" on every notification update when the PC is unreachable | A/push/MessageWatcher.kt:40-48 | no local cooldown, no DND/ringer check; also fires on 401/500. A chat with a sleeping PC (night) talks repeatedly | local cooldown per sender; skip in DND/silent/night |
| Med | Greet fallback broke after the item-14 fix | hud:364-366 vs 537-541 | speak() now swallows the play() rejection, so the NotAllowedError branch ("Enter'a bas") is dead. Harness 5: hint says a key will open it, but no handler replays the summary | have speak() return false or rethrow; keep the Enter retry |
| Med | Interrupted replies leak memory | hud:253-256, 347-362 | stopAudio never runs done(); MediaElementSource + analyser are never disconnected, even on normal end. Harness 4: 20 interrupts, 20 URLs, 0 revoked. Grows over days | one reusable Audio element + one source node; revoke in stopAudio |
| Med | Rotation or process of leaving the screen while holding mic leaves it recording | A/ui/ChatScreen.kt:145-164 | pointerInput coroutine is cancelled, finishRecording never runs, ViewModel survives with recording=true; next press sends the whole long clip. No onStop release, no max duration. Code reading | `try/finally` around tryAwaitRelease; stop on ON_STOP; setMaxDuration |
| Med | "Güncelleme hazır" tap does not update | MainViewModel.kt:513-514 | update==null on cold start (check not finished) or in a long-running app: it only checks; user must press again | await latestApk() inside startUpdate, then continue |
| Med | Update can stick at "Kuruluyor…" | A/update/Updater.kt:29-66 | STATUS_PENDING_USER_ACTION starts an activity from a receiver (blocked if app is in background); failure posts a notification but the banner keeps the status; session not abandoned on exception; no size check | notification with the confirm intent; report result back to VM; abandonSession |
| Med | History not reloaded after offline start; can wipe fresh bubbles | MainViewModel.kt:76-105 | loadHistory runs once; if the PC was off it stays empty. A late result does items.clear() over an optimistic bubble. Briefings/replies from elsewhere never appear | reload on offline→online and onResume; merge by id |
| Med | Permissions have no recovery path | SettingsScreen.kt:80-91, ChatScreen.kt:145-157 | notification denied: text only, no button, no refresh on resume; mic permanently denied: press does nothing; calendar rationale is only in Panel | "İzni aç" buttons opening app settings; recheck ON_RESUME |
| Med | Polling continues in background | MainViewModel.kt:76-87 | known from 16 Dec, still open: 5 s when offline; MessageWatcher keeps the process alive; HUD WebView is also composed on adjacent pages (JarvisRoot.kt:69) | repeatOnLifecycle(STARTED) + backoff |
| Med | TalkBack cannot use push-to-talk; status is colour-only | ChatScreen.kt:145, HudScreen.kt:49, JarvisRoot.kt:164-178 | pointerInput without onClick semantics on mic and HUD overlay; ConnectionDot and PageDots have no contentDescription | semantics{onClick} toggle record; descriptions "PC bağlı/bağlı değil" |
| Low-Med | Follow-up window measured at segment END | hud:474 | a follow-up started within 8 s but longer than the remainder (+0.8 s silence) needs "Jarvis" again | capture follow when the segment starts |
| Low-Med | "M: off" keeps the mic open | hud:499-502, 269-280 | lsNode stays connected, closeMic returns early; Windows mic indicator stays on | disconnect node and stop tracks |
| Low | Old history intent can replay an action | MainActivity.kt:31 | activity finished then reopened from Recents redelivers extras (briefing, obs_login) | ignore FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY |
| Low | voiceHint sticks and hides the HUD reply | HudScreen.kt:60-64 | cleared only by startRecording; `hint ?: reply` | clear on new reply / time out |
| Low | Phone waits for the envelope before playing | MainViewModel.kt:215 | adds latency to every spoken reply | fetch in parallel |
| Low | Audio focus has no listener or result check | Player.kt:28-42 | a call does not stop speech or music | OnAudioFocusChangeListener |
| Low | Calendar: non-ApiException uncaught, null cursor sends empty list, double POST | CalendarSync.kt:61, MainViewModel.kt:456 | null query wipes the PC snapshot; log shows two calendar/sync at 12-17 12:30:09 | catch, return null on null cursor, mutex |
| Low | SecureStore.encrypt failure in pair() crashes after the code is consumed | MainViewModel.kt:289 | only ApiException caught | catch and show |
| Low | No onRenderProcessGone | HudScreen.kt:40 | a killed WebView renderer takes the app down | override, recreate |
| Low | Fixed widths / long captions | PanelScreen.kt:83,172; hud:22 | clips at large font scale; long HUD replies push up with no scroll or clamp | widthIn; max-height + clamp |
| Low | /api/devices/fcm with the loopback token is a 500 | app.py:512-518 | row is None | 400 |

Checked and fine: no XSS (captions use textContent, no links; Android uses JSONObject.quote); WebView has file/content access off and no JS interface; tokens not logged. LOCAL_TOKEN changes on each restart, but an open HUD is not dead: 401 → location.reload() (hud:244). It only notices on its next request, so the first command after a restart is lost (a /health or boot-id poll would fix that). The reload also shows nothing useful if the service is down at that moment.

## 3. Confirmation rules

| Rule | Android | HUD (PC) |
|---|---|---|
| Exit confirmation | MISSING (no BackHandler) | n/a |
| Page/window close confirmation | n/a | MISSING (no beforeunload; if added, disable it before the 401 reload) |
| Delete confirmation | OK: unpair, names what is deleted, "Sil"/"Vazgeç" (the only delete action) | nothing deletable |
| "Kaydetmeden çıkılsın mı?" | MISSING: OBS code dialog (outside tap/back/"İptal" drops the typed code, and `remember` loses it on rotation), PC address field, unsent chat draft on exit, typed pairing code | none needed |
| Bulk/irreversible summary | unpair covered; publish "İptal" is one tap (cancels, retry exists) | n/a |

## 4. Earlier fixes

Confirmed: 14 (play() rejection no longer deafens; but see the greet regression), 15 (listen errors shown), 16 (401 keeps the pairing), 17 (SerializationException handled; IOException/IAE still crash), 18 (Tailscale banner; it treats any VPN as Tailscale), 19 (weak-peak gate present; steady noise still floods, see VAD finding), filler sound, unpair confirmation.
Still open from the low list: background health loop, no focus listener, Bluetooth mic, stale confirm notification (cancelled only when its own button is used), Güzin `contains` match.

## 5. UX improvements (value/effort order)

1. Push status in the app and Panel ("bildirimler bağlı" / red banner + one-tap fix).
2. Keep the typed text and offer "Tekrar dene" when send fails.
3. Show a clear HUD state for mic dead / listening off / PC unreachable (ring colour, not 12 px hint).
4. Exit confirmation and a visible mute-listening button on the HUD (M key is hidden once the hint changes).
5. Esc during "thinking" cancels the pending reply (today Esc only stops audio already playing).
6. Turkish network errors in HUD (today "Failed to fetch" reaches the caption).
7. Tap-to-toggle recording as an alternative to hold (also fixes TalkBack).
8. Play the filler sound on the phone too.
9. Pull-to-refresh and auto-refresh of Panel when returning or reconnecting.
10. Offline cache of the last Panel and history, with "son güncelleme" time.
11. Restrict the address field to what cleartext policy allows (100.119.168.10 or ts.net) with a clear message; today another IP shows "PC'ye ulaşılamıyor".
12. Quick-settings tile or home widget for push-to-talk.