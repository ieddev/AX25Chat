package nl.ied.ax25chat

import android.content.Context
import org.json.JSONObject
import java.util.Locale

/**
 * De taal van de app: Nederlands, Engels of Duits. Werkt zoals gemeenschappelijk/ax25chat_taal.py: de Nederlandse tekst
 * in de code is de sleutel, de vertalingen staan in assets/taal/en.json en de.json. Ontbreekt er een, dan blijft de tekst
 * Nederlands; tests/test_app_taal.py keurt dat af.
 *
 * Standaard volgt de app de taal van de telefoon (geen Nederlands of Duits: Engels). Kiezen kan bij Instellingen → Taal.
 * Kaart en BBS zijn pagina's van AX25Chat zelf en staan in de taal die daar gekozen is.
 */
object Taal {
    val TALEN = listOf("systeem" to "Systeem volgen", "nl" to "Nederlands", "en" to "English", "de" to "Deutsch")

    @Volatile private var geladen = ""
    @Volatile private var teksten: Map<String, String> = emptyMap()

    /** Aan het begin van een scherm of dienst: de gekozen taal klaarzetten. */
    @Synchronized
    fun laad(ctx: Context) {
        val keus = Pi.taal(ctx)
        val taal = if (keus in setOf("nl", "en", "de")) keus else when (Locale.getDefault().language) {
            "nl" -> "nl"
            "de" -> "de"
            else -> "en"
        }
        if (taal == geladen) return
        teksten = if (taal == "nl") emptyMap() else try {
            val j = JSONObject(ctx.assets.open("taal/$taal.json").bufferedReader(Charsets.UTF_8).use { it.readText() })
            j.keys().asSequence().associateWith { j.getString(it) }
        } catch (_: Exception) {
            emptyMap()
        }
        geladen = taal
    }

    /** Voor datum en tijd. */
    val locale: Locale get() = when (geladen) {
        "en" -> Locale.UK
        "de" -> Locale.GERMANY
        else -> Locale("nl", "NL")
    }

    fun vertaal(tekst: String): String = teksten[tekst] ?: tekst
}

/** Een tekst in de gekozen taal; {0}, {1} … worden de waarden. */
fun T(tekst: String, vararg waarden: Any): String {
    val t = Taal.vertaal(tekst)
    if (waarden.isEmpty()) return t
    return Regex("\\{(\\d)\\}").replace(t) { m -> waarden.getOrNull(m.groupValues[1].toInt())?.toString() ?: m.value }
}

/** Markeert een tekst die pas later met T(...) in beeld komt. */
fun M(tekst: String): String = tekst
