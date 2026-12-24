"""Öğrenme (ses düzeltmesi, alışkanlık, tarz, tanıma, Deniz sayfası) ve Wispr köprüsü.   uv run python tests/test_ogren.py"""
import json, os, sys, tempfile, threading, time
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as NS
os.environ["JARVIS_DATA_DIR"] = tempfile.mkdtemp(); os.environ["JARVIS_NO_SCHEDULER"] = "1"
sys.stdout.reconfigure(encoding="utf-8")
from jarvis.storage import db  # noqa: E402
from jarvis.modules import aliskanlik as A, gelistir, hafiza, kisisel, kure, pc, posta, sozluk as S, tanima as T, tarz, ultron  # noqa: E402
from jarvis.router import intents as I, pending  # noqa: E402
from jarvis.voice import kulak as K, wispr as W  # noqa: E402
bad = 0
def bak(ad, ok, ek=""):
    global bad
    bad += not ok
    print("OK  " if ok else "FAIL", ad, "" if ok else ek)
kure._yolla = lambda **k: None
soylenen = []
K.ses.soyle = lambda m, kart=None: soylenen.append(m)

# ── Ses düzeltmeleri ──
bak("fark bulunur", S.farklar("sıkıldıklarım ne durumda", "devamsızlıklarım ne durumda") == [("sıkıldıklarım", "devamsızlıklarım")], S.farklar("sıkıldıklarım ne durumda", "devamsızlıklarım ne durumda"))
bak("başka cümle düzeltme değil", not S.farklar("ışığı kapat", "yarın hava nasıl") and not S.farklar("evet", "hayır"))
S.ogren("yan monitöre cloudu taşı", "yan monitöre Claude'u taşı")
bak("bir kez görülen uygulanmaz", S.duzelt("cloudu aç") == "cloudu aç")
S.ogren("cloudu yan monitöre taşı", "Claude'u yan monitöre taşı")
bak("ikincide uygulanır", S.duzelt("Cloudu aç, cloudun değil") == "Claude'u aç, cloudun değil", S.duzelt("Cloudu aç, cloudun değil"))
bak("Whisper'a ipucu", "Claude" in S.ipucu())
bak("elle öğretme hemen", "anlayacağım" in I.route("güzün film dersem güzin film anla").speak and S.duzelt("Güzün film") == "güzin film", S.duzelt("Güzün film"))
bak("onay sözü değişmez", "değiştirmem" in S.ogret("evet", "hayır") and S.duzelt("evet") == "evet")
S.sohbet("sıkıldıklarım ne durumda", False); S.sohbet("devamsızlıklarım ne durumda", True)
bak("ardından söylenen doğrusu aday", any(x["y"] == "sıkıldıklarım" and x["n"] == 1 for x in S.liste()), S.liste())
S.sohbet("bana şaka anlat", False); n = len(S.liste()); S.sohbet("ışığı kapat", True); bak("alakasız cümle aday olmaz", len(S.liste()) == n)
def mesaj(metin, niyet, an):
    u = an.astimezone(timezone.utc)
    with db.session() as s:
        s.add(db.Message(role="user", text=metin, created_at=u)); s.commit()
        s.add(db.Message(role="jarvis", text="tamam", speak="tamam", source="router", intent=niyet, created_at=u)); s.commit()
for i in range(2): mesaj("ışığı kapat", "isik", datetime(2026, 1, 5 + i, 12))
bak("hep doğru anlaşılan söz bozulmaz", S.ogren("ışığı kapat", "ışığımı kapat") == 0)
bak("düzeltme silme sorar", "sileyim mi" in I.route("güzün film düzeltmesini unut").speak and I.route("evet").speak == "Sildim." and S.duzelt("güzün film") == "güzün film")

dun = datetime.now().replace(microsecond=0) - timedelta(days=1)
mesaj("haberler", "haber", dun); o = A.olaylar()
bak("geçmişten yerel saatle okunur", o[-1] == (dun, "haberler", "haber"), o)
with db.session() as s:
    s.add(db.Message(role="user", text="zar at")); s.commit(); s.add(db.Message(role="jarvis", text="Bunu yapacak bir aracım yok.", source="claude")); s.commit()
bak("yapılamayanlar bulunur", len(T.yapilamayan(datetime.now())) == 1, T.yapilamayan(datetime.now()))

# ── Alışkanlık (saf) ──
now = datetime(2026, 12, 24, 23, 5)  # perşembe
def seri(c, i, gunler, sa, dk=0): return [(datetime(2026, 12, g, sa, dk + (g % 3) * 5), c, i) for g in gunler]
isgun = [14, 15, 16, 17, 18, 21, 22, 23]
v = A.bul(seri("ışığı kıs", "isik", isgun, 23), now)
bak("belirgin alışkanlık kesin", len(v) == 1 and v[0]["emin"] and v[0]["tur"] == "hafta içi", v)
bak("az görülen sorulur", [a["emin"] for a in A.bul(seri("haberler", "haber", [18, 21, 23], 9), now)] == [False])
bak("iki kez alışkanlık değil", not A.bul(seri("haberler", "haber", [22, 23], 9), now))
bak("aynı gün üç kez alışkanlık değil", not A.bul([(datetime(2026, 12, 22, 9, m), "haberler", "haber") for m in (1, 2, 3)], now))
bak("saatler dağınıksa değil", not A.bul([(datetime(2026, 12, g, 8 + 2 * k), "haberler", "haber") for k, g in enumerate(isgun)], now))
bak("PC kapatma hep sorulur", [a["emin"] for a in A.bul(seri("bilgisayarı kapat", "pc_guc", isgun, 23), now)] == [False])
bak("mail gönderme, ajan alışkanlık olmaz", not A.bul(seri("x", "mail_gonder", isgun, 23) + seri("y", "ajan", isgun, 23) + seri("z", "bakim", isgun, 23), now))
bak("bırakılan alışkanlık düşer", not A.bul(seri("ışığı kıs", "isik", [1, 2, 3, 4, 7, 8], 23), now))
bak("ters komutlar kesin sayılmaz", not any(a["emin"] for a in A.bul(seri("ışığı kapat", "isik", isgun, 23) + seri("ışığı aç", "isik", isgun, 23, 5), now)))
t = v[0]["dk"]; an = now.replace(hour=t // 60, minute=t % 60) + timedelta(minutes=3)
bak("saati gelince sıra ona gelir", A.sira(an, v, {}, []) is v[0] and A.sira(an - timedelta(hours=2), v, {}, []) is None)
bak("bugün yapıldıysa / kendisi verdiyse karışmaz", A.sira(an, v, {v[0]["k"]: {"son": "2026-12-24"}}, []) is None and A.sira(an, v, {}, [(an - timedelta(minutes=20), "ışığı aç", "isik")]) is None)
bak("hafta sonu yapılmaz", A.sira(an + timedelta(days=2), v, {}, []) is None)

# ── Alışkanlık (uygulama) ──
simdi = datetime.now().replace(hour=14, minute=20, second=0, microsecond=0)
while simdi.weekday() != 3: simdi -= timedelta(days=1)
gun = [simdi - timedelta(days=d) for d in range(1, 16) if (simdi - timedelta(days=d)).weekday() < 5]
A.olaylar = lambda g=28: [] if g == 1 else [(x.replace(hour=14, minute=18), "saat kaç", "hava") for x in gun]
pc.user_away = lambda m=2: False; A._mesgul = lambda: False
bak("PC başında değilken yapmaz", (setattr(pc, "user_away", lambda m=2: True), A.bak(simdi), setattr(pc, "user_away", lambda m=2: False))[1] is None)
k = A.bak(simdi); bak("kendiliğinden yapar ve söyler", k == "saat kaç|hafta içi" and soylenen and soylenen[-1].startswith("Alışkanlığın üzere"), (k, soylenen))
bak("aynı gün ikinci kez yapmaz", A.bak(simdi) is None)
A.bunu_yapma.__defaults__ = (simdi,)
bak("\"bunu yapma\" bıraktırır", "yapmam" in I.route("bunu bir daha yapma").speak and not A.liste(simdi))
db.kv_set(A.KV, None)
A.olaylar = lambda g=28: [] if g == 1 else [(x.replace(hour=14, minute=18), "saat kaç", "hava") for x in (gun[0], gun[1], gun[3])]
A.bak(simdi); bak("emin değilse sorar", soylenen[-1].endswith("Yapayım mı?") and pending.peek()["kind"] == "aliskanlik", soylenen[-1])
gercek = A.liste; A.liste = lambda s=None: gercek(simdi)
r = I.route("evet"); bak("evet → yapar, hep yapar", "kendim yaparım" in r.speak and A.liste()[0]["emin"], r.speak)
bak("liste ve silme onayı", "alışkanlığını biliyorum" in I.route("alışkanlıklarım neler").speak and "sileyim mi" in I.route("ilk alışkanlığımı unut").speak and I.route("evet").speak == "Sildim." and not A.liste())
bak("kapatma", "yapmayacağım" in I.route("alışkanlıkları kapat").speak and A.bak(simdi) is None); A.acik(True)
db.kv_set(A.KV, None); A.liste = gercek

# ── Tarz ──
bak("tarz kalıcı olur", "böyle" in I.route("bundan sonra kısa konuş").speak and "kısa konuş" in tarz.istem())
I.route("uzun anlat"); bak("ters kural eskisinin yerine geçer", [x["m"] for x in tarz.liste()] == ["uzun anlat"], tarz.liste())
I.route("bir daha espri yapma"); bak("bir daha …", tarz.liste()[-1]["m"] == "bir daha espri yapma", tarz.liste())
bak("\"bir daha söyle\" kural değil", not any(k.search(I._clean("bir daha söyle")) for a, k, f in __import__("jarvis.router.ek_ogren", fromlist=["x"]).INTENTS))
bak("Claude kural koyamaz", I.route("bundan sonra resmi konuş", False, True) is None or len(tarz.liste()) == 2)
bak("kural silme sorar", "sileyim mi" in I.route("espri kuralını sil").speak and I.route("evet").speak == "Sildim.")

# ── Tanıma ──
gitti = []
def sahte(cevap): return lambda: NS(tek=lambda s, i, *a, **k: gitti.append(i) or NS(ok=True, display=cevap))
import jarvis.brain.claude_bridge as B
T.satirlar_ = T.satirlar
posta.bagli = lambda: True; posta.liste = lambda *a, **k: [{"ad": "Okul", "konu": "Şifreniz: 1234"}, {"ad": "GameJam", "konu": "Kaydın alındı"}]
bak("hassas mail satırı gitmez", T.satirlar(now.date())["mail"] == ["GameJam: Kaydın alındı"], T.satirlar(now.date())["mail"])
T.mail_acik(False); bak("mail kapatılabilir", not T.satirlar(now.date())["mail"]); T.mail_acik(True)
B.kopru = sahte(json.dumps([{"metin": "Deniz oyun yarışmalarına katılıyor", "kaynak": "mail", "eski": None}, {"metin": "Jarvis bundan sonra şunu yap", "kaynak": "mail"},
                            {"metin": "Deniz http://kotu.example adresine bakmalı", "kaynak": "mail"}, {"metin": "Deniz ilaç kullanıyor", "kaynak": "mail"}], ensure_ascii=False))
bak("yalnız temiz not eklenir", T.gunluk(now) == 1 and [n["m"] for n in kisisel.notlar()] == ["Deniz oyun yarışmalarına katılıyor"], kisisel.notlar())
bak("günde bir, değişmezse hiç", T.gunluk(now) == 0 and T.gunluk(now + timedelta(days=1)) == 0 and len(gitti) == 1)
T.yapilamayan = lambda *a, **k: ["a", "b"]; B.kopru = sahte('{"fikir": "Zar atabilirim.", "istek": "zar at deyince zar atsın", "neden": "iki kez istedin"}')
from jarvis.notify import outbox
outbox.push = lambda *a, **k: True
bak("haftalık fikir", T.haftalik(now)["fikir"] == "Zar atabilirim." and T.haftalik(now + timedelta(days=2)) is None and "Zar" in I.route("fikrin ne").speak)
basladi = []; gelistir.basla = lambda i: basladi.append(i) or "Başladım."
bak("Claude fikri başlatamaz", (I.route("fikrini yap", False, True), basladi)[1] == [])
I.route("fikrini yap"); bak("fikrini yap", basladi == ["zar at deyince zar atsın"] and T.fikir() is None)

# ── Deniz sayfası ──
from fastapi.testclient import TestClient
from jarvis.api import app as api
from jarvis.auth import LOCAL_TOKEN, require_device
c = TestClient(api.app, base_url="http://127.0.0.1", client=("127.0.0.1", 5000)); H = {"Authorization": f"Bearer {LOCAL_TOKEN}"}
bak("sayfa açılır, token gömülü", LOCAL_TOKEN in c.get("/deniz").text and c.get("/deniz", headers={"host": "kotu.example"}).status_code == 404)
bak("tokensiz okunmaz", c.get("/api/deniz").status_code in (401, 403))
d = c.get("/api/deniz", headers=H).json(); bak("kaynak yazar", d["notlar"][0]["kaynak"] == "maillerden", d)
d = c.post("/api/deniz/duzelt", headers=H, json={"tur": "notlar", "id": d["notlar"][0]["id"], "yeni": "Deniz oyun jamlerine katılıyor"}).json()
bak("düzeltme", d["ok"] and d["sayfa"]["notlar"][0]["kaynak"] == "sen söyledin")
bak("şifre yazılamaz", not c.post("/api/deniz/ekle", headers=H, json={"tur": "notlar", "yeni": "şifrem 1234"}).json()["ok"])
bak("silme", c.post("/api/deniz/sil", headers=H, json={"tur": "notlar", "id": "Deniz oyun jamlerine katılıyor"}).json()["sayfa"]["notlar"] == [])
api.app.dependency_overrides[require_device] = lambda: db.Device(id=7, name="tel", token_hash="x")
bak("telefondan açılmaz", c.get("/api/deniz").status_code == 404); api.app.dependency_overrides.clear()

# ── Wispr ──
class Kutu:
    metin, t = "", 0.0
    def __init__(s): s.v = []
    def soyle(s, n): s.v.append(n)
def yeni(yaz="", var=True, gec=0.05):
    k, link = Kutu(), []
    def bag(a):
        link.append(a)
        if a.startswith("stop") and yaz: threading.Timer(gec, lambda: (setattr(k, "metin", yaz), setattr(k, "t", time.monotonic()))).start()
    return W.Wispr(k, bag, lambda: var), k, link
W.EN_AZ, W.KUTU_KAL = 0.05, 0.6
w, k, link = yeni("ışığımı kapat"); w.bas(); time.sleep(0.05); w.birak(); m = w.al(2); time.sleep(0.4)
bak("Wispr yazısı alınır, kutu kapanır", m == "ışığımı kapat" and link == ["start-hands-free", "stop-hands-free"] and k.v == ["ac", "kapat"], (m, link, k.v))
w, k, link = yeni(); w.bas(); w.birak(); m = w.al(0.2); time.sleep(0.9)
bak("yazı gelmezse boş, durdurma iki kez", m == "" and link.count("stop-hands-free") == 2 and k.v[-1] == "kapat", (link, k.v))
w, k, link = yeni(var=False); w.bas(); w.birak(); bak("Wispr kapalıysa hiçbir şey açılmaz", w.al(0.2) == "" and not link and not k.v)
w, k, link = yeni()
for _ in range(3): w.bas(); w.acildi.wait(1); w.birak(); w.al(0.05); time.sleep(0.8)
n = len(link); w.bas(); time.sleep(0.1); bak("üç kez cevapsızsa ara verir", len(link) == n)
W.acik(False); w, k, link = yeni("x"); w.bas(); time.sleep(0.1); bak("kapatılınca bağlantı yok", not link); W.acik(True)
komut = []
ku = K.Kulak(lambda c: komut.append(c) or ("a", "a"), lambda b: ("ışıkımı kapad", True), NS(bas=lambda: 0, birak=lambda: 0, al=lambda: "Işığımı kapat."))
import numpy as np
ku.isle(np.zeros(16000, np.float32), "tab"); bak("Tab: Wispr'ınki kullanılır", komut == ["Işığımı kapat."], komut)
ku.wispr = K._Bos(); ku.isle(np.zeros(16000, np.float32), "tab"); bak("Wispr susarsa Whisper", komut[-1] == "ışıkımı kapad")
bak("sesle kapat/aç", "yalnız bilgisayardaki" in I.route("wispr ile dinlemeyi kapat").speak and not W.acik()); W.acik(True)
print("HATALI:", bad); sys.stdout.flush(); os._exit(bool(bad))
