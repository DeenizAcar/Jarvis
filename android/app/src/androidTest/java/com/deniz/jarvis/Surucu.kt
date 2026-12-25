package com.deniz.jarvis

import android.app.Activity
import android.app.Instrumentation
import android.content.Intent
import android.os.Bundle
import android.util.Base64
import androidx.lifecycle.ViewModelProvider
import com.deniz.jarvis.ui.MainViewModel

/**
 * Emülatörde cümle denemek için (adb Türkçe harf yazamıyor). UiAutomation kullanmaz: o, Pilot'un servisini susturur.
 * -e url <adres> -e kod <eşleşme kodu>: deneme sunucusuna bağlar. "bekle 25" satırı 25 sn bekler.
 * am instrument -w -e c <base64, satır başına bir cümle> -e sn <cümle başına en çok saniye> com.deniz.jarvis.test/com.deniz.jarvis.Surucu
 */
class Surucu : Instrumentation() {
    private lateinit var args: Bundle
    override fun onCreate(a: Bundle) { args = a; start() }
    /** -e takvim 1: takvimdeki "deneme" etkinliğini siler ve geri alır (yalnız emülatör). */
    private fun takvim(): String {
        val c = targetContext
        fun var_() = com.deniz.jarvis.data.CalendarSync.read(c)!!.events.filter { it.title == "deneme" }
        val e = var_().first()
        val n = com.deniz.jarvis.data.TakvimSil.sil(c, listOf(e.id)); val sonra = var_().size
        val g = com.deniz.jarvis.data.TakvimSil.geri(c); val y = var_()
        return "silindi=$n kalan=$sonra geri=$g simdi=${y.size} ayniSaat=${y.firstOrNull()?.begin == e.begin}"
    }

    override fun onStart() {
        if (args.containsKey("takvim")) { finish(Activity.RESULT_OK, Bundle().apply { putString("sonuc", takvim()) }); return }
        val ac = Intent(targetContext, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        val vm = ViewModelProvider(startActivitySync(ac) as MainActivity)[MainViewModel::class.java]
        Thread.sleep(args.getString("bekle", "4000").toLong())
        args.getString("url")?.let { u -> runOnMainSync { vm.urlDraft = u; vm.saveServerUrl(); args.getString("kod")?.let(vm::pair) }; Thread.sleep(6000); sendStatus(0, Bundle().apply { putString("sonuc", "eşleşme: ${vm.pairStatus} ${vm.serverUrl} online=${vm.online} ders=${vm.dersDurum.value}") }) }
        for (c in String(Base64.decode(args.getString("c"), 0)).lines().filter { it.isNotBlank() }) {
            if (c.startsWith("bekle ")) { Thread.sleep(c.removePrefix("bekle ").toLong() * 1000); continue }
            sendStatus(0, Bundle().apply { putString("sonuc", "başladı: $c") })
            var once = 0; var gitti = false
            runOnMainSync { once = vm.items.size; gitti = vm.send(c) }
            val son = System.currentTimeMillis() + args.getString("sn", "15").toLong() * 1000
            val pilot = c.startsWith("telefonda ") && args.containsKey("pilot")
            var yeni = emptyList<String>()
            while (gitti && System.currentTimeMillis() < son) {
                Thread.sleep(200)
                var dolu = false
                runOnMainSync { yeni = vm.items.drop(once).map { (if (it.fromUser) "> " else "< ") + it.text + " [" + it.source + "]" }; dolu = vm.sending }
                if (!dolu && yeni.size >= if (pilot) 3 else 2) break
            }
            sendStatus(0, Bundle().apply { putString("sonuc", "$c => gitti=$gitti ${yeni.drop(1)} kamera=${vm.kameraIste}") })
        }
        finish(Activity.RESULT_OK, Bundle())
    }
}
