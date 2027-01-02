package nl.ied.ax25chat

import android.content.Context
import android.os.Handler
import android.os.Looper
import org.json.JSONObject

/** Eén bericht, zoals AX25Chat het geeft (tabel berichten in berichten.db). */
data class Bericht(
    val id: Long, val tijd: Double, val richting: String, val van: String, val aan: String,
    val tekst: String, val nummer: String?, val status: String,
    /** Hoe het bericht binnenkwam: '' (rechtstreeks), 'via PI1APA' of 'via internet (iGate PD0XYZ)'. */
    val via: String = "",
) {
    /** Het gesprek waar dit bericht bij hoort: 'CQ' of de roepnaam van het tegenstation. */
    val gesprek: String get() = if (aan == "CQ") "CQ" else if (richting == "uit") aan else van

    companion object {
        fun van(j: JSONObject) = Bericht(
            j.optLong("id"), j.optDouble("tijd"), j.optString("richting"), j.optString("van"), j.optString("aan"),
            j.optString("tekst"), if (j.isNull("nummer")) null else j.optString("nummer"), j.optString("status"),
            j.optString("via"),
        )
    }
}

/**
 * De berichten in het geheugen van de app, bijgehouden door LiveService (live) en MainActivity (bij het openen).
 * Luisteraars worden op de hoofdthread aangeroepen.
 */
object Chat {
    const val MONITOR = "MONITOR"

    val berichten = LinkedHashMap<Long, Bericht>()
    val monitor = ArrayList<String>()
    var mij = ""
    var laatst = 0.0
    @Volatile var verbonden = false
    @Volatile var zichtbaar = false          // MainActivity staat op het scherm: dan geen melding nodig
    /** MainActivity zet hier 'venster dicht' neer; de dienst roept het aan als hij stopt (ook als de app op de achtergrond staat). */
    @Volatile var sluitVenster: (() -> Unit)? = null
    var actief = "CQ"
    @Volatile var frequentie = ""            // bijv. '144,925 · FM-D · 1200 Bd', van /api/frequenties

    /** Frequentie, mode en snelheid voor de kop; een oudere Pi/PC kent 'kort' nog niet en geeft alleen de frequentie. */
    fun standVan(d: JSONObject): String = d.optString("kort").ifEmpty { d.optString("tekst") }
    @Volatile var gpsStand = ""              // wat de GPS van de telefoon doet (Instellingen)
    @Volatile var verbindingFout = ""        // waarom er geen verbinding is, en wanneer de volgende poging is

    private val hoofd = Handler(Looper.getMainLooper())
    private val luisteraars = ArrayList<() -> Unit>()

    fun luister(f: () -> Unit) { luisteraars.add(f) }
    fun stopLuisteren(f: () -> Unit) { luisteraars.remove(f) }
    private fun meld() = hoofd.post { luisteraars.toList().forEach { it() } }

    @Synchronized
    fun voegToe(b: Bericht) {
        berichten[b.id] = b
        meld()
    }

    @Synchronized
    fun haalWeg(ids: List<Long>) {
        ids.forEach { berichten.remove(it) }
        meld()
    }

    @Synchronized
    fun monitorRegel(j: JSONObject, melden: Boolean = true) {
        val pad = j.optString("pad")
        monitor.add(j.optString("van") + ">" + j.optString("aan") + (if (pad.isNotEmpty()) ",$pad" else "") +
            ": " + j.optString("info").replace("\r", "\n").trim())
        while (monitor.size > 300) monitor.removeAt(0)
        if (melden) meld()
    }

    @Synchronized
    fun zetFrequentie(tekst: String) {
        frequentie = tekst
        meld()
    }

    @Synchronized
    fun zetFout(tekst: String) {
        if (verbindingFout != tekst) {
            verbindingFout = tekst
            meld()
        }
    }

    @Synchronized
    fun zetVerbonden(v: Boolean) {
        if (verbonden != v) {
            verbonden = v
            meld()
        }
    }

    /** Alle berichten (opnieuw) ophalen. Op een achtergrondthread aanroepen. */
    fun laad(ctx: Context) {
        val d = Pi.haal(ctx, "/api/berichten?sinds=0")
        synchronized(this) {
            mij = d.optString("mij")
            Pi.zetToestel(ctx, d.optString("toestel"))
            laatst = d.optDouble("nu", 0.0)
            berichten.clear()
            val lijst = d.optJSONArray("berichten")
            if (lijst != null) for (i in 0 until lijst.length()) {
                val b = Bericht.van(lijst.getJSONObject(i))
                berichten[b.id] = b
            }
        }
        try {
            frequentie = standVan(Pi.haal(ctx, "/api/frequenties"))
        } catch (_: Exception) {
        }
        val m = try { Pi.haalLijst(ctx, "/api/monitor") } catch (_: Exception) { null }
        synchronized(this) {
            monitor.clear()
            if (m != null) for (i in 0 until m.length()) monitorRegel(m.getJSONObject(i), false)
        }
        meld()
    }

    @Synchronized
    fun gesprekken(): List<String> {
        val laatste = HashMap<String, Double>()
        laatste["CQ"] = 0.0
        for (b in berichten.values) laatste[b.gesprek] = maxOf(laatste[b.gesprek] ?: 0.0, b.tijd)
        if (actief != MONITOR && actief !in laatste) laatste[actief] = Double.MAX_VALUE
        val lijst = laatste.keys.sortedWith(compareBy<String> { it != "CQ" }.thenByDescending { laatste[it] })
        return lijst + MONITOR
    }

    /** Het nieuwste bericht van elk gesprek (zonder Monitor), nieuwste gesprek eerst; voor de lijst Gesprekken. */
    @Synchronized
    fun overzicht(): List<Bericht> = berichten.values.groupBy { it.gesprek }
        .map { (_, l) -> l.maxByOrNull { it.tijd }!! }.sortedByDescending { it.tijd }

    // ---------------------------------------------------------------- gelezen / ongelezen
    // Per gesprek onthoudt de app tot welk tijdstip je het gelezen hebt (SharedPreferences, alleen op deze telefoon).
    private var gezien: JSONObject? = null
    private var gezienBasis = 0.0          // berichten van vóór de eerste keer openen van deze versie tellen als gelezen

    private fun gezien(ctx: Context): JSONObject {
        gezien?.let { return it }
        val p = ctx.getSharedPreferences("ax25chat", Context.MODE_PRIVATE)
        gezienBasis = p.getFloat("gezien_basis", 0f).toDouble()
        if (gezienBasis == 0.0) {
            gezienBasis = System.currentTimeMillis() / 1000.0
            p.edit().putFloat("gezien_basis", gezienBasis.toFloat()).apply()
        }
        return (try { JSONObject(p.getString("gezien", "{}") ?: "{}") } catch (_: Exception) { JSONObject() }).also { gezien = it }
    }

    /** Ongelezen: een binnengekomen bericht in dit gesprek dat nieuwer is dan wat je er het laatst van zag. */
    @Synchronized
    fun ongelezen(ctx: Context, g: String): Boolean {
        val tot = maxOf(gezien(ctx).optDouble(g, 0.0), gezienBasis)
        return berichten.values.any { it.gesprek == g && it.richting != "uit" && it.tijd > tot }
    }

    @Synchronized
    fun markeerGelezen(ctx: Context, g: String) {
        val laatste = berichten.values.filter { it.gesprek == g }.maxOfOrNull { it.tijd } ?: return
        val z = gezien(ctx)
        if (z.optDouble(g, 0.0) >= laatste) return
        z.put(g, laatste)
        ctx.getSharedPreferences("ax25chat", Context.MODE_PRIVATE).edit().putString("gezien", z.toString()).apply()
    }

    @Synchronized
    fun vanGesprek(g: String): List<Bericht> = berichten.values.filter { it.gesprek == g }.sortedBy { it.id }

    @Synchronized
    fun wisLokaal(g: String) {
        if (g == MONITOR) monitor.clear()
        else berichten.values.removeAll { it.gesprek == g && !(it.richting == "uit" && it.status in setOf("wacht", "verzonden")) }
        meld()
    }
}
