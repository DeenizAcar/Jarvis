// HUD testi: gerçek hud/index.html betiği sahte tarayıcıda çalışır (ses, mikrofon, ağ yok).
//   node server/tests/hud_test.js     (ya da: uv run python tests/test_hud.py)
const fs = require("fs"), vm = require("vm"), path = require("path");
const html = fs.readFileSync(path.join(__dirname, "..", "..", "hud", "index.html"), "utf8");
const EXPORT = `
 globalThis.T = { onFrames, speak, stopAudio, startListen, startRec, stopRec, toggleListen, chat, ask, hud,
   get: () => ({ floor, seg: !!seg, music: !!music, playing: !!playing, lsNode: !!lsNode, busy, state, listenFails, TOKEN, mic: !!micStream }) };
})();`;
const code = html.slice(html.indexOf('"use strict";'), html.lastIndexOf("</script>"))
  .replace(/requestAnimationFrame\(frame\);\s*\}\)\(\);\s*$/, () => "requestAnimationFrame(frame);" + EXPORT);
if (!code.includes("globalThis.T")) { console.log("FAIL betiğin sonu bulunamadı"); process.exit(1); }

const SCALE = 60;   // sahte saat: 1 gerçek ms = 60 HUD ms'si
function env(o = {}) {
  const t0 = Date.now(), log = { sent: [], gum: 0, stopped: 0, nodes: 0, urls: 0, revoked: 0, els: {}, win: {}, extra: 1e6,
    aborted: 0, tracks: [], plays: 0, reload: 0, dev: [], timers: [] };
  const now = () => log.extra + (Date.now() - t0) * SCALE;
  const g2d = new Proxy({}, { get: () => () => ({ addColorStop() {} }), set: () => true });
  const el = () => ({ textContent: "", addEventListener() {}, setPointerCapture() {}, getContext: () => g2d, style: {} });
  class Node { connect() {} disconnect() {} }
  class Ctx { constructor() { this.sampleRate = 48000; this.state = "running"; this.destination = {}; this.audioWorklet = { addModule: async () => {} }; }
    resume() { return Promise.resolve(); } createMediaStreamSource() { return new Node(); }
    createGain() { return Object.assign(new Node(), { gain: {} }); }
    createAnalyser() { return Object.assign(new Node(), { getByteTimeDomainData() {} }); } createMediaElementSource() { return new Node(); } }
  class AWN extends Node { constructor() { super(); log.nodes++; this.port = {}; log.node = this; } }
  class Audio { constructor(u) { this.volume = 1; this.src = u; log.audio = this; }
    play() { log.plays++; return o.reject && o.reject() ? Promise.reject(Object.assign(new Error("x"), { name: "NotAllowedError" })) : Promise.resolve(); }
    pause() { this.paused = true; } }
  const g = { console, setTimeout: (f, ms) => { const t = setTimeout(f, (ms || 0) / SCALE); log.timers.push(t); return t; }, clearTimeout,
    setInterval: (f, ms) => { const t = setInterval(f, Math.max(1, ms / SCALE)); log.timers.push(t); return t; }, clearInterval,
    AbortController, TypeError, performance: { now }, requestAnimationFrame: () => {},
    document: { body: { classList: { toggle() {}, add() {}, contains: () => false } }, getElementById: id => log.els[id] || (log.els[id] = el()), createElement: el },
    window: { innerWidth: 800, innerHeight: 600, JARVIS_TOKEN: "eski", addEventListener: (n, f) => (log.win[n] = log.win[n] || []).push(f) },
    location: { hash: o.hash || "", pathname: "/hud", reload() { log.reload++; } }, history: { replaceState() {} },
    localStorage: { getItem: () => o.listen || null, setItem(k, v) { log.saved = v; } },
    navigator: { permissions: { query: async () => ({ state: "granted" }) },
      mediaDevices: { addEventListener: (n, f) => log.dev.push(f), getUserMedia: async () => { log.gum++; await null; await null;
        const tr = { label: "m", stop() { log.stopped++; } }; log.tracks.push(tr); return { getAudioTracks: () => [tr], getTracks: () => [tr] }; } } },
    AudioContext: Ctx, AudioWorkletNode: AWN, Audio,
    MediaRecorder: class { constructor() { this.state = "inactive"; } start() { this.state = "recording"; } stop() { this.state = "inactive"; this.onstop(); } },
    URL: { createObjectURL: () => "u" + (++log.urls), revokeObjectURL: () => log.revoked++ }, Blob: class { constructor(p) { this.p = p; } },
    fetch: async (p, q = {}) => {
      const auth = (q.headers || {}).Authorization || "";
      log.sent.push(p + (auth ? " " + auth.slice(7) : ""));
      if (o.net && o.net()) throw new TypeError("Failed to fetch");
      if (p === "/hud") return { ok: true, status: 200, text: async () => 'window.JARVIS_TOKEN = "yeni";' };
      if (o.token && !auth.endsWith(o.token)) return { ok: false, status: 401, json: async () => ({ detail: "yok" }) };
      const wait = o.wait && o.wait(p);
      if (wait) await new Promise((res, rej) => { const t = setTimeout(res, wait);
        if (q.signal) q.signal.addEventListener("abort", () => { clearTimeout(t); log.aborted++; rej(Object.assign(new Error("a"), { name: "AbortError" })); }); });
      return { ok: true, status: 200, blob: async () => ({}), json: async () => p === "/api/briefing" ? { id: 5, speak: "özet", intent: "x" }
        : p.startsWith("/api/kulak?") ? (o.kulak ? o.kulak() : {}) : p.startsWith("/api/voice/listen") ? (o.listenReply || { addressed: false }) : { id: 7, speak: "cevap", intent: "saat" } };
    } };
  g.globalThis = g; vm.createContext(g); vm.runInContext(code, g);
  return { g, log, T: g.T, key: c => (log.win.keydown || []).forEach(f => f({ code: c, preventDefault() {} })), close() { log.timers.forEach(t => { clearTimeout(t); clearInterval(t); }); } };
}
const flush = async (ms = 0) => { const end = Date.now() + ms; do { for (let i = 0; i < 30; i++) await new Promise(r => setImmediate(r)); } while (Date.now() < end); };
const FR = 2048 / 48000 * 1000;
const frame = amp => Float32Array.from({ length: 2048 }, (_, i) => i % 2 ? amp : -amp);
const feed = (e, amp, ms) => { for (let i = 0; i < Math.round(ms / FR); i++) { e.log.extra += FR; e.T.onFrames(frame(amp * (0.9 + Math.random() * 0.2))); } };
const listens = e => e.log.sent.filter(x => x.startsWith("/api/voice/listen")).length;
let bad = 0;
const check = (name, ok, info = "") => { bad += !ok; console.log(ok ? "OK  " : "FAIL", name, info); };

(async () => {
  // Tek kulak: servis dinliyorsa HUD mikrofon açmaz, durumunu gösterir; konuşmayı ve bas-konuşu ona bırakır
  let kd = { canli: true, acik: true, durum: "speaking", sen: "Jarvis, saat kaç?", ben: "Saat 5.", seviye: 0.5 };
  let u = env({ kulak: () => kd }); await flush(30);
  check("kulak varken HUD mikrofon açmaz", u.log.gum === 0 && u.log.nodes === 0, `gum=${u.log.gum}`);
  check("kulağın durumu HUD'da", u.T.get().state === "speaking", u.T.get().state);
  u.key("Space"); u.T.stopRec(); await flush(20);
  check("BOŞLUK kulağın bas-konuşu", ["bas", "birak"].every(x => u.log.sent.some(s => s.startsWith("/api/kulak/" + x))) && u.log.gum === 0);
  await u.T.ask("saat kaç", u.T.chat("saat kaç")); await flush();
  check("cevabı kulak okur, HUD ses çalmaz", u.log.sent.some(s => s.startsWith("/api/kulak/soyle?id=7")) && !u.log.plays);
  u.key("KeyM"); await flush();
  check("M kulağı kapatır", u.log.sent.some(s => s.startsWith("/api/kulak/kapat")));
  u.key("KeyM"); await flush();
  kd = { canli: false, acik: true, durum: "idle", sen: "", ben: "", seviye: 0 }; u.log.extra += 20000; await flush(120);
  check("kulak ölürse HUD kendisi dinler", u.log.gum === 1, `gum=${u.log.gum}`);
  u.close();
  let e = env(); e.key("KeyA"); e.key("KeyB"); await flush();
  check("açılış + tuşlar: tek mikrofon, tek dinleyici", e.log.gum === 1 && e.log.nodes === 1, `gum=${e.log.gum} node=${e.log.nodes}`);
  // sessiz oda, sonra 10 dakika sürekli gürültü
  feed(e, 0.003, 8000); feed(e, 0.03, 600000); await flush();
  check("sürekli gürültü Whisper'ı doldurmuyor", listens(e) <= 2, `10 dk'da ${listens(e)} parça, taban=${e.T.get().floor.toFixed(4)}`);
  feed(e, 0.003, 8000); const n0 = listens(e);
  feed(e, 0.2, 1500); feed(e, 0.003, 500); await flush();
  check("cümle bitince önden gönderilir (800 ms beklenmez)", listens(e) === n0 + 1);
  feed(e, 0.003, 600); await flush();
  check("ön gönderim tekrar edilmez", listens(e) === n0 + 1); e.close();

  e = env({ wait: p => p.startsWith("/api/voice/listen") ? 30 : 0 }); await flush(); feed(e, 0.003, 5000);
  feed(e, 0.2, 1000); feed(e, 0.003, 450); await flush(); feed(e, 0.2, 1000); await flush(5);
  check("duraklayıp devam edince eksik parça atılır", e.log.aborted === 1 && e.T.get().seg, `iptal=${e.log.aborted}`); e.close();

  e = env({ listenReply: { addressed: true, heard: "Jarvis saat kaç", command: "saat kaç" } }); await flush(); feed(e, 0.003, 5000);
  feed(e, 0.2, 1200); feed(e, 0.003, 1000); await flush(20);
  check("Jarvis'e söylenen komut gider ve okunur", e.log.sent.some(x => x.startsWith("/api/chat")) && e.T.get().playing && e.log.els.reply.textContent === "cevap");
  e.log.audio.onended(); await flush();
  check("ses bitince yeniden dinler", !e.T.get().playing && !e.T.get().busy && e.T.get().state === "idle");
  e.log.extra += 7000; const f0 = e.log.sent.length;   // takip penceresinin sonunda BAŞLAYAN uzun cümle
  feed(e, 0.2, 2500); feed(e, 0.003, 900); await flush();
  check("takip penceresi cümlenin başında ölçülür", e.log.sent.slice(f0).some(x => x.includes("follow=1")), e.log.sent.slice(f0)[0]); e.close();

  e = env({ listen: "0" }); await flush(); const u0 = e.log.urls, r0 = e.log.revoked;
  for (let i = 0; i < 20; i++) { await e.T.speak(i); e.T.stopAudio(); }
  check("kesilen 20 cevap bellek sızdırmaz", e.log.urls - u0 === 20 && e.log.revoked - r0 === 20, `açılan=${e.log.urls - u0} bırakılan=${e.log.revoked - r0}`);
  await e.T.speak(1, true); const on = e.T.get().music; e.log.audio.volume = 0.18; e.T.get();
  const main = e.T.get().playing; check("özet müzikle başlar", on && main); e.close();

  e = env({ listen: "0" }); await flush(); const mk = []; const A = e.g.Audio; e.g.Audio = class extends A { constructor(u) { super(u); mk.push(this); } };
  await e.T.speak(1, true); await flush(40); mk[0].onended(); await flush(120);
  check("pencere küçükken müzik kısılıp biter (rAF yok)", !e.T.get().music); e.close();

  let rejectNow = true;
  e = env({ hash: "#greet", listen: "0", reject: () => rejectNow }); await flush(60);
  check("otomatik ses engelinde özet yazılı kalır", e.log.els.reply.textContent === "özet" && /bir tuşa bas/.test(e.log.els.hint.textContent), e.log.els.hint.textContent);
  rejectNow = false; const p0 = e.log.plays; e.key("Enter"); await flush(60);
  check("ilk tuşta özet okunur", e.log.plays > p0 && e.T.get().playing); e.close();

  e = env({ listen: "0", token: "yeni" }); await flush(); e.log.sent.length = 0;
  await e.T.ask("saat kaç", e.T.chat("saat kaç")); await flush();
  check("servis yeniden başlayınca komut kaybolmaz", e.log.els.reply.textContent === "cevap" && e.log.reload === 0 && e.T.get().TOKEN === "yeni", e.log.sent.join(" | ")); e.close();

  e = env({ listen: "0", wait: p => p === "/api/chat" ? 400 : 0 }); await flush();
  const run = e.T.ask("uzun soru", e.T.chat("uzun soru")); await flush(3); e.key("Escape"); await run;
  check("Esc düşünürken vazgeçirir", !e.T.get().busy && e.T.get().state === "idle" && e.log.els.reply.textContent === "Vazgeçildi.", e.log.els.reply.textContent); e.close();

  e = env({ listen: "0", net: () => true }); await flush(); await e.T.ask("x", e.T.chat("x"));
  check("ağ hatası Türkçe", /ulaşamıyorum/.test(e.log.els.reply.textContent), e.log.els.reply.textContent); e.close();

  e = env(); await flush(); e.log.tracks[0].onended(); await flush(40);
  check("kulaklık çıkınca yeni mikrofona geçer", e.log.gum === 2 && e.T.get().lsNode, `gum=${e.log.gum}`);
  const s0 = e.log.stopped; e.key("KeyM"); await flush();
  check("M: mikrofon gerçekten kapanır", !e.T.get().mic && !e.T.get().lsNode && e.log.stopped > s0 && e.log.saved === "0");
  e.key("KeyM"); await flush(); check("M: yeniden dinler", e.T.get().lsNode && e.T.get().mic);
  e.log.extra += 8000; await flush(120);
  check("bekçi: ses akışı ölürse baştan kurar", e.log.nodes >= 3 && e.T.get().lsNode, `node=${e.log.nodes}`);
  let asked = false; e.log.win.beforeunload[0]({ preventDefault() { asked = true; } }); check("çıkış onayı", asked); e.close();

  console.log("HATALI:", bad); process.exit(bad ? 1 : 0);
})();
