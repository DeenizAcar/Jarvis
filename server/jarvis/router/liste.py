"""Komut listesi (25 Ara): Jarvis'in yapabildikleri TEK yerde. Claude serbest cümle yazmak yerine buradan ad + a + n seçer; her adın yönlendiricide
kesin çalıştığı test edilmiş bir cümlesi var (tests/test_liste.py hepsini dener). Yeni özellik eklenince buraya bir satır ekle, talimat kendiliğinden güncellenir.

Ölçüm (scripts/olcum/yaris): yeni söylenen 76 komuttan kalıplar yalnız 24'ünü anlıyordu."""

from __future__ import annotations

import json
import logging
import re
import threading
import time

log = logging.getLogger("jarvis.liste")

# ad: (açıklama, cümle, deneme değeri).  {a} metin, {n} sayı
K: dict[str, tuple[str, str, str]] = {
    "isik_ac": ("odanın ışığını aç", "ışığı aç", ""),
    "isik_kapat": ("odanın ışığını kapat", "ışığı kapat", ""),
    "isik_yuzde": ("ışığı n yüzdesine getir; en parlak 100, loş 30", "ışığı yüzde {n} yap", ""),
    "isik_kis": ("ışığı biraz azalt", "ışığı kıs", ""),
    "isik_artir": ("ışığı biraz artır", "ışığı artır", ""),
    "isik_durum": ("ışık açık mı, yüzde kaç", "ışık açık mı", ""),
    "muzik_cal": ("a: şarkı ya da sanatçı, Spotify'da çal", "{a} çal", "duman"),
    "muzik_liste": ("a: çalma listesinin adı", "{a} listemi çal", "gece"),
    "muzik_devam": ("ne çalacağı söylenmeden müzik aç ya da sürdür", "müziği devam ettir", ""),
    "muzik_dur": ("müziği durdur", "müziği durdur", ""),
    "muzik_gec": ("sonraki şarkı, bunu beğenmedim", "sonraki şarkı", ""),
    "muzik_onceki": ("önceki şarkı", "önceki şarkı", ""),
    "muzik_ne": ("çalan şarkının adı", "ne çalıyor", ""),
    "ses_kis": ("sesi n kadar azalt, söylenmediyse 20. Çıplak 'ses' = Spotify'ın kendi sesi", "spotify sesini yüzde {n} azalt", ""),
    "ses_ac": ("sesi n kadar artır, söylenmediyse 20", "spotify sesini yüzde {n} arttır", ""),
    "ses_yuzde": ("sesi tam n yap", "sesi yüzde {n} yap", ""),
    "windows_ses": ("YALNIZ 'bilgisayarın/Windows'un sesi' denirse: tam n yap", "bilgisayarın sesini yüzde {n} yap", ""),
    "sessiz": ("bilgisayarı sessize al", "sessize al", ""),
    "sessiz_kapat": ("sessizden çıkar", "sessizden çıkar", ""),
    "sarki_yorumla": ("çalan şarkı hakkında yorumun", "bu şarkı nasıl", ""),
    "muzik_zevki": ("müzik zevkini puanla", "müzik zevkimi puanla", ""),
    "kapisin": ("Jarvis ile Ultron şarkı için atışsın", "şarkı için kapışın", ""),
    "laf_atma": ("şarkılara kendiliğinden yorum yapma", "şarkılara laf atma", ""),
    "laf_at": ("şarkılara arada yorum yap", "şarkılara laf at", ""),
    "uygulama_ac": ("a: program adı", "{a} aç", "discord"),
    "uygulama_kapat": ("a: program adı", "{a} kapat", "discord"),
    "pencereye_gec": ("a programının açık penceresine geç, geri dön, geri gel (yeri değişmez)", "{a} penceresine geç", "discord"),
    "ana_monitor": ("a penceresini ana/ön monitöre, önüme, karşıma getir (kapalıysa açar)", "{a} ana monitöre taşı", "discord"),
    "yan_monitor": ("a penceresini yan/ikinci/öbür monitöre, yanıma taşı (kapalıysa açar)", "{a} yan monitöre taşı", "discord"),
    "monitor_degistir": ("a penceresini şu an olmadığı monitöre at", "{a}'in monitörünü değiştir", "discord"),
    "youtube_ara": ("YouTube'da a", "youtube'da {a} ara", "kedi"),
    "google_ara": ("tarayıcıda a araması aç, yalnız 'google'la/ara' denirse", "google'da {a} ara", "kedi"),
    "site_ac": ("a: site (youtube, gmail, whatsapp, learn, obs, github, netflix…) ya da alan adı", "{a} aç", "gmail"),
    "adres_ac": ("belli bir sayfa ya da bir sitenin İÇİNDE arama (Trendyol'da kulaklık, Maps'te yol, GitHub deposu): a = tam https adresi, arama sonuç sayfasını kendin kur", "", "https://www.trendyol.com/sr?q=kulaklik"),
    "ekranda_tikla": ("ekranda GÖRÜNEN, adı söylenen videoyu/bağlantıyı aç ya da düğmeye tıkla (computer_task yerine); a: yalnız üstündeki yazı, YouTube videosunun açıklaması için 'açıklama'", "ekrandaki {a} yazısına tıkla", "abone"),
    "sekme_kapat": ("tarayıcıda sekmeyi kapat", "sekmeyi kapat", ""),
    "sekme_geri_ac": ("kapanan sekmeyi geri aç", "kapanan sekmeyi aç", ""),
    "sekme_yeni": ("yeni sekme", "yeni sekme aç", ""),
    "sekme_sonraki": ("sonraki sekmeye geç", "sonraki sekme", ""),
    "sekme_onceki": ("önceki sekmeye geç", "önceki sekme", ""),
    "sayfa_yenile": ("sayfayı yenile", "sayfayı yenile", ""),
    "sayfa_geri": ("tarayıcıda önceki sayfaya dön", "önceki sayfa", ""),
    "kaydir_asagi": ("sayfayı aşağı kaydır", "aşağı kaydır", ""),
    "kaydir_surekli": ("durdurulana kadar yavaş yavaş aşağı kaydır", "sürekli aşağı kaydır", ""),
    "kaydir_dur": ("süren kaydırmayı durdur", "kaydırmayı durdur", ""),
    "ayni_sekmede": ("a sitesini yeni sekme açmadan, şu anki sekmede aç", "aynı sekmede {a} aç", "youtube"),
    "goreve_ekle": ("YALNIZ sana 'bilgisayar görevi sürüyor' denmişse ve söz o göreve düzeltme/ekse; a: ek", "göreve ekle {a}", "yeni sekmede aç"),
    "kaydir_yukari": ("sayfayı yukarı kaydır", "yukarı kaydır", ""),
    "pencere_buyut": ("öndeki pencereyi büyüt, tam ekran", "pencereyi büyüt", ""),
    "pencere_kucult": ("öndeki pencereyi simge durumuna küçült", "pencereyi küçült", ""),
    "esc": ("Esc tuşuna bas (söyle değil, 'bas' denirse)", "esc bas", ""),
    "oyun_ac": ("a: Steam oyunu", "{a} oyna", "balatro"),
    "oyunlar": ("hangi oyunları var", "hangi oyunlarım var", ""),
    "oyun_modu": ("oyun moduna geç", "oyun modu", ""),
    "klasor_ac": ("a: indirilenler, belgeler, resimler, masaüstü", "{a} klasörünü aç", "indirilenler"),
    "ayar_ac": ("a: Windows ayarı (bluetooth, ses, ekran…)", "{a} ayarlarını aç", "bluetooth"),
    "ekran_goruntusu": ("ekran görüntüsü al", "ekran görüntüsü al", ""),
    "masaustu": ("pencereleri indir, masaüstünü göster", "masaüstünü göster", ""),
    "ekran_kapat": ("yalnız monitörleri karart", "ekranı kapat", ""),
    "pc_durum": ("bilgisayarın ısısı, belleği, diski", "bilgisayar ne durumda", ""),
    "pc_kilitle": ("bilgisayarı kilitle", "bilgisayarı kilitle", ""),
    "pc_uyut": ("bilgisayarı uyut", "bilgisayarı uyut", ""),
    "pc_kapat": ("bilgisayarı tamamen kapat", "bilgisayarı kapat", ""),
    "pc_yeniden": ("bilgisayarı yeniden başlat", "bilgisayarı yeniden başlat", ""),
    "saat": ("saat kaç", "saat kaç", ""),
    "tarih": ("bugün ayın kaçı, günlerden ne", "bugün günlerden ne", ""),
    "hava_bugun": ("bugünkü hava, dışarısı nasıl", "hava nasıl", ""),
    "hava_yarin": ("yarınki hava", "yarın hava nasıl", ""),
    "takvim_bugun": ("bugünkü ders ve etkinlikler", "bugün ne var", ""),
    "takvim_yarin": ("yarınki ders ve etkinlikler", "yarın ne var", ""),
    "takvim_sil": ("takvimden sil; a: etkinliğin adı ve varsa günü, Deniz'in dediği gibi", "takvimden {a} sil", "dişçi"),
    "takvim_geri": ("takvimden silineni geri koy", "takvimi geri al", ""),
    "odev": ("bekleyen ödevler, teslimler", "ödevim var mı", ""),
    "odev_ac": ("ödev sayfalarını tarayıcıda aç", "ödevlerimi aç", ""),
    "notlar": ("sınav sonuçları, okul notları", "notlarım ne durumda", ""),
    "devamsizlik": ("devamsızlık hakkı", "devamsızlıklarım ne durumda", ""),
    "ozet": ("günün özeti", "günaydın", ""),
    "iyi_geceler": ("iyi geceler, yatıyorum", "iyi geceler", ""),
    "hatirlat": ("n dakika sonra a'yı hatırlat; a: 'fırına bakmayı' gibi", "{n} dakika sonra {a} hatırlat", "fırına bakmayı"),
    "zamanlayici": ("n dakikalık zamanlayıcı ya da alarm", "{n} dakikalık zamanlayıcı kur", ""),
    "pano": ("Jarvis'in kendi panosunu/HUD ekranını aç (renkler, işlemci, program)", "panoyu aç", ""),
    "zamanlayici_durum": ("kurulu zamanlayıcı/hatırlatma var mı, kaç dakika kaldı", "zamanlayıcı ne durumda", ""),
    "zamanlayici_iptal": ("kurulu zamanlayıcıyı iptal et", "zamanlayıcıyı iptal et", ""),
    "haberler": ("günün haberleri", "haberler", ""),
    "haber": ("a konusunun haberleri", "{a} haberleri", "uzay"),
    "arastir": ("güncel bilgi, fiyat, skor, son sürüm: a sorusunu internette araştır (tahmin etme)", "internette araştır {a}", "dolar kaç lira"),
    "ekrana_bak": ("YALNIZ ekranında görünen bir şeyi soruyorsa; a: soru", "ekranıma bak {a}", "bu hata ne"),
    "mail_liste": ("yeni mail var mı", "yeni mailim var mı", ""),
    "mail_kimden": ("a kişisi mail attı mı", "{a} mail attı mı", "ahmet"),
    "mail_oku": ("listedeki n. maili oku", "{n}. maili oku", ""),
    "kurul": ("Kurul için doğrudan ‘kurula sor’ komutunu anlat, kendin soru gönderme", "kurula sor", ""),
    "bekci_mail": ("son okunan maili yerelde denetle", "bu mail güvenli mi", ""),
    "bekci_pano": ("PC panosundaki mesajı yerelde denetle", "panodaki mesaj güvenli mi", ""),
    "bekci_sonuc": ("bağlantıyı açmadan olası sonuçları açıkla", "tıklasaydım ne olurdu", ""),
    "ders_notu_sor": ("Deniz'in kendi ders notu ve PDF'lerinde a", "notlarımda {a}", "türev nedir"),
    "slayt_bul": ("a konusu hangi slaytta", "{a} hangi slaytta", "türev"),
    "sina": ("beni a konusundan sına", "beni {a} konusundan sına", "türev"),
    "ders_ozeti": ("son dersin özeti", "ders özeti ne", ""),
    "takip": ("a konusunu takip et, yenilik olunca haber ver", "{a} takip et", "gta 6"),
    "indirilen_duzenle": ("İndirilenler klasörünü türlerine göre klasörle", "indirilenleri düzenle", ""),
    "secili_tasi": ("Dosya Gezgini'nde seçili dosyayı a klasörüne taşı", "bunu {a} klasörüne taşı", "ödevler"),
    "dosya_bul": ("a adlı dosyayı bul", "{a} dosyasını bul", "rapor"),
    "masaustu_sil": ("masaüstündeki a dosyasını, kısayolunu ya da klasörünü sil", "masaüstündeki {a} dosyasını sil", "eski rapor"),
    "indirilen_sil": ("indirilenlerdeki a dosyasını sil", "indirilenlerdeki {a} dosyasını sil", "eski rapor"),
    "dosya_geri": ("silinen dosyayı geri getir", "sildiğini geri getir", ""),
    "geri_al": ("az önce yaptığını geri al, yanlış oldu, eskisi gibi olsun", "geri al", ""),
    "kontrol": ("Jarvis kendini kontrol etsin, her şey çalışıyor mu", "kendini kontrol et", ""),
    "kendini_goster": ("Jarvis kendini tanıtan bir dakikalık gösteri yapsın (yanındaki birine göstermek için)", "kendini göster", ""),
    "yardim": ("neler yapabiliyorsun", "neler yapabiliyorsun", ""),
}
# Deniz'in o anki sözüne bağlı ya da sonucu ağır olanlar: ezberlenmez
_EZBERSIZ = {"takvim_sil", "takvim_geri", "masaustu_sil", "indirilen_sil", "dosya_geri", "geri_al", "secili_tasi", "pc_kapat", "pc_yeniden", "pc_uyut", "pc_kilitle",
             "ekrana_bak", "ekranda_tikla", "mail_oku", "arastir", "ders_notu_sor",
             "kurul", "bekci_mail", "bekci_pano", "bekci_sonuc"}
BEKCI = {c: ad for ad, (_, c, _) in K.items() if ad.startswith("bekci_")}
_BAGLI = re.compile(r"\b(?:bu|şu|o|bunu|şunu|onu|bunlar\w*|onlar\w*|şunlar\w*|öbür\w*|diğer\w*|aynı\w*|tekrar|yine|yeniden|gene|az önce\w*|demin\w*|dediğim\w*)\b")
EZBER, EN_COK = "komut_ezber", 300
_kilit = threading.Lock()
_son: list = ["", 0.0]


def talimat() -> str:
    return "\n".join(f"- {ad}{'(a, n)' if '{a}' in c and '{n}' in c else '(a)' if '{a}' in c or not c else '(n)' if '{n}' in c else ''}: {ac}" for ad, (ac, c, _) in K.items())


SEMA = {"type": "array", "maxItems": 5, "items": {"type": "object", "additionalProperties": False, "required": ["ad"], "properties": {
    "ad": {"type": "string", "enum": list(K)}, "a": {"type": "string"}, "n": {"type": "integer"},
    "dk": {"type": "integer"}, "saat": {"type": "string"}}}}


def temiz(v) -> list[dict]:
    """Claude'un `isler` alanı → geçerli işler. Eksik metin/sayı isteyen iş atılmaz, None döner ki uydurulmasın."""
    out = []
    for x in v if isinstance(v, list) else []:
        if not isinstance(x, dict) or x.get("ad") not in K:
            continue
        c, i = K[x["ad"]][1], {"ad": x["ad"]}
        if "{a}" in c or x["ad"] == "adres_ac":
            a = re.sub(r"\s+", " ", str(x.get("a") or "")).strip(" .,;:\"“”'’")[:200]
            if not a:
                return []
            i["a"] = a
        if "{n}" in c:
            n = x.get("n")
            if not isinstance(n, int) or n < 0:
                if x["ad"] not in ("ses_kis", "ses_ac"):
                    return []
                n = 20
            i["n"] = n
        if x["ad"] == "adres_ac":  # ileri zamana kurulamaz
            if x.get("dk") or x.get("saat"):
                return []
        elif isinstance(x.get("dk"), int) and x["dk"] > 0:
            i["dk"] = x["dk"]
        elif re.fullmatch(r"(?:[01]?\d|2[0-3])[:.][0-5]\d", str(x.get("saat") or "")):
            i["saat"] = x["saat"].replace(".", ":")
        out.append(i)
    return out[:5]


def cumle(i: dict) -> str:
    if i["ad"] == "adres_ac":
        return f"{i.get('a', '')} adresini aç"
    c = K[i["ad"]][1].format(a=i.get("a", ""), n=i.get("n", 0))
    if i.get("dk"):
        return f"{i['dk']} dakika sonra {c}"
    return f"saat {i['saat']} de {c}" if i.get("saat") else c


def _adres(url: str):
    from jarvis.modules import kisayol
    from jarvis.router.intents import _say

    return _say("site", kisayol.adres(url))


def yap(isler: list[dict], phone: bool = False):
    """İşleri sırayla yapar → RouterReply | None (hiçbiri tanınmadı). Onay isteyen iş en sona kalır: soru tek."""
    from jarvis.router import intents as I
    from jarvis.router import pending

    pending.clear()
    r, sonra = [], []
    for i in isler:
        (sonra if i["ad"] in ("pc_kapat", "pc_yeniden", "pc_uyut", "pc_kilitle", "takvim_sil", "masaustu_sil", "indirilen_sil") else r).append(i)
    cevap = []
    for i in r + sonra:
        if pending.peek():  # önceki iş Deniz'e soru sordu: üstüne ikinci soru yazma
            cevap.append(I._say("olmadi", "Kalanı için cevabını bekliyorum."))
            break
        c = cumle(i)
        # Zamanlı cümleyi yalnız `route` kurar; gerisi bölünmeden tek komut olarak çalışır ("Simge Üzülmedin mi" iki iş sanılmasın)
        x = _adres(i["a"]) if i["ad"] == "adres_ac" else I.route(c, phone, True) if i["ad"] == "kurul" or i.get("dk") or i.get("saat") else I.tek_komut(c, phone)
        log.info("iş %s: %s", i["ad"], x.intent if x else "olmadı")
        cevap.append(x or I._say("olmadi", f"Şunu yapamadım: {c}."))
    if not cevap or all(x.intent == "olmadi" for x in cevap):
        return None
    if len(cevap) == 1:
        return cevap[0]
    return I.RouterReply(cevap[0].intent, " ".join(x.speak for x in cevap), "\n".join(x.display for x in cevap),
                         next((x.action for x in cevap if x.action), None), [u for x in cevap for u in (x.urls or [])] or None)


# ── Ezber: Claude'un bir kez çevirdiği söz ikinci seferde beklemeden yapılır ──
def _anahtar(metin: str) -> str:
    from jarvis.router.intents import _clean

    return re.sub(r"^\s*ultron\s+", "", _clean(metin))


def _oku() -> dict:
    from jarvis.storage.db import kv_get

    try:
        v = json.loads(kv_get(EZBER) or "{}")
        return v if isinstance(v, dict) else {}
    except ValueError:
        return {}


def _yaz(v: dict) -> None:
    from jarvis.storage.db import kv_set

    kv_set(EZBER, json.dumps(dict(list(v.items())[-EN_COK:]), ensure_ascii=False) if v else None)


def ezberle(metin: str, isler: list[dict]) -> bool:
    k = _anahtar(metin)
    if not 2 <= len(k.split()) <= 14 or _BAGLI.search(k) or any(i["ad"] in _EZBERSIZ or i.get("saat") for i in isler):
        return False
    with _kilit:
        v = _oku()
        v.pop(k, None)
        v[k] = isler
        _yaz(v)
        _son[:] = [k, time.monotonic()]
    return True


def hatirla(metin: str) -> list[dict] | None:
    k = _anahtar(metin)
    v = temiz(_oku().get(k))
    if v:
        _son[:] = [k, time.monotonic()]
    return v or None


def unut_son(sure: float = 120) -> None:
    """Deniz az önceki işi geri aldı: o sözü yanlış öğrenmiş olabilirim."""
    if _son[0] and time.monotonic() - _son[1] < sure:
        with _kilit:
            v = _oku()
            if v.pop(_son[0], None) is not None:
                _yaz(v)
        _son[0] = ""
