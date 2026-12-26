"""Doğal söyleyişler (router/ek_dogal.py): Claude'a gitmeden cevaplananlar ve yanlışlıkla eşleşmemesi gerekenler (yan etki yok).   uv run --no-sync python tests/test_dogal.py"""
import os, sys, tempfile
from pathlib import Path

os.environ["JARVIS_DATA_DIR"], os.environ["JARVIS_NO_SCHEDULER"] = tempfile.mkdtemp(), "1"
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "olcum"))
import harness as H  # noqa: E402
from jarvis.modules import commands, ultron  # noqa: E402
from jarvis.router import benzer, ek_dogal, intents as I, pending  # noqa: E402

bad = 0
commands.giyim_asil, gunler = commands.giyim, []
commands.giyim = lambda d=0: gunler.append(d) or "Mont giy."


def ok(ad, k, *ek):
    global bad
    bad += not k
    print("OK  " if k else "FAIL", ad, *(() if k else ek))


def yerel(c, niyet, cagri=None):
    H.reset(); ultron.gec(False)
    r = I.route(c)
    ok(f"{niyet}: {c}", r is not None and r.intent == niyet and (cagri is None or cagri in H.calls), r, H.calls)
    return r


for c in ("Yarın dersim var mı?", "Bugün kaçta dersim var?", "Yarın ilk dersim kaçta?", "Pazartesi günü dersim var mı", "Jarvis, yarın okul var mı?", "bugün hangi derslerim var"):
    yerel(c, "takvim")
for c in ("Bugün beni neler bekliyor?", "beni bugün ne bekliyor"):
    yerel(c, "ozet")
for c in ("Learn'da ne ödevim var?", "Hani ödev var mıydı?", "Teslim etmem gereken bir şey kaldı mı?", "Ultron, Learn'da ne ödevim var?", "en yakın teslim ne zaman", "hangi ödevlerim kaldı"):
    yerel(c, "odev")
for c in ("Sınav sonuçlarım açıklanmış mı?", "notlar girildi mi", "notlarım açıklandı mı"):
    yerel(c, "notlar")
for c in ("Kaç saat devamsızlık yaptım?", "Devamsızlıktan kalır mıyım?", "Devamsızlıklar ne durumda?", "ne kadar devamsızlık hakkım kaldı"):
    yerel(c, "devamsizlik")
for c, g in (("Yarın hava nasıl? Mont giyeyim mi?", 1), ("Mont giyeyim mi?", 0), ("yarın dışarıda üşür müyüm sence", 1), ("Yarın ne giyeyim?", 1), ("bugün ceket alayım mı", 0)):
    gunler.clear(); yerel(c, "hava"); ok(f"  gün {g}", gunler == [g], gunler)
yerel("İzmir'de hava nasıl?", "hava", ("weather", 0)); yerel("İzmir'de yarın hava nasıl", "hava", ("weather", 1))
yerel("Ben yatıyorum, iyi geceler.", "iyi_geceler", ("mode", "iyi_geceler")); yerel("Yatıyorum.", "iyi_geceler")
yerel("Işığı yüzde ona al", "isik", ("light", 10)); yerel("Ultron, ışık seviyesini yüzde ona kadar düşürür müsün?", "isik", ("light", 10)); yerel("ışığı yüzde kırka çek", "isik", ("light", 40))
yerel("Ses çok yüksek, kıs şunu", "ses", ("vol", None, -20)); yerel("ses çok kısık", "ses", ("vol", None, 20)); yerel("müzik çok yüksek", "ses", ("vol", None, -20))
yerel("Chrome'u yan pencereye taşı", "yerlesim", ("place", "chromeu", "yan"))
yerel("Ultron, ben duyuyor musun?", "ping"); yerel("duyuyor musun beni", "ping")

# Gün sonu + bilgisayar: kapatma her zamanki gibi sorulur, "evet" yapar; Deniz 14 Kasım'da böyle demişti
r = yerel("İyi geceler. Yatıyorum. PC'yi kapat.", "pc_guc_onay"); ok("kapatma sorulmadan yapılmaz", not any(c[0] == "power" for c in H.calls), H.calls)
ok("iyi geceler de der", r.speak.startswith("İyi geceler"), r.speak)
I.route("evet"); ok("evet deyince kapatır", ("power", "kapat") in H.calls, H.calls)
yerel("İyi geceler, PC'yi kapat.", "pc_guc_onay" if I.route("İyi geceler, PC'yi kapat.").intent == "pc_guc_onay" else "iyi_geceler")
H.reset(); I.route("iyi geceler bilgisayarı kapat"); I.route("saat kaç"); I.route("evet"); ok("araya söz girince kapatmaz", not any(c[0] == "power" for c in H.calls), H.calls)

# ── Bunlar yerel sayılmamalı ──
YOK = """Ankara'da hava nasıl?|Moda'da hava nasıl|havada kaldı|ders çalışmayı sevmiyorum|bugün ders çalışayım mı|ders nasıl çalışılır|okulu bıraksam mı|bana ders ver
yarın dersim var mı diye sordu|dersim çok zor geçti|ödevim var diye gelmedi|ödev yapmama yardım et|ödev yapmak neden sıkıcı|sınav sonuçlarım kötü gelirse ne yapayım|notlar neden önemli
devamsızlık yapmak kötü mü|devamsızlıktan kalan arkadaşım ne yapmalı|mont markaları neler|mont nasıl yıkanır|hangi mont güzel|mont giymeyi sevmiyorum|kutupta üşür müyüm|düğüne ne giyeyim
iyi geceler hikayesi anlat|iyi geceler mesajı yaz|iyi geceler ne demek|ben yatıyorum diyen adam|yatıyorum da uyuyamıyorum|ışık hızı yüzde kaç|ışığı yüzde ona bölersek ne olur
ses çok yüksek aç|ses çok yüksek çıktı konserde|sesi çok yüksekti|müzik çok güzel|taşınma işini yan tarafa al|çantayı yan tarafa al|ben duyuyorum|beni duyuyor musun demiş
bugün beni neler bekliyor diye korkuyorum|hayatta beni ne bekliyor|teslim etmem gereken paket vardı|en yakın eczane ne zaman kapanıyor""".replace("\n", "|").split("|")
for c in YOK:
    t = I._clean(c)
    hit = [n for v in (t, *I._variants(t)) for n, p, f in ek_dogal.INTENTS if p.search(v) and (n not in ("hava_sehir", "gece_guc", "ses", "pencere_tasi") or f(v) is not None)]
    ok(f"eşleşmez: {c}", not hit, hit)

# ── Giyim cevabı: karar havaya uyar ──
def hava(hi, lo, y): return {"current": {}, "daily": {"temperature_2m_max": [hi, hi], "temperature_2m_min": [lo, lo], "precipitation_probability_max": [y, y]}}
for hi, lo, y, bas, sem in ((5, -2, 0, "Kalın mont", False), (15, 10, 53, "Mont giy", True), (22, 14, 10, "Ceket", False), (28, 18, 0, "Mont gerekmez", False), (36, 25, None, "Mont gerekmez, ince", False)):
    commands._hava_al = lambda c, h=hava(hi, lo, y): h
    s = commands.giyim_asil(1); ok(f"giyim {hi}/{lo}", s.startswith(bas) and ("şemsiye" in s) == sem and "Yarın" in s, s)

print("\nHATALI:", bad)
sys.exit(bool(bad))
