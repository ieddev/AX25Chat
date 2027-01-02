package nl.ied.ax25chat

import android.Manifest
import android.app.Activity
import android.content.Intent
import android.content.pm.PackageManager
import android.content.res.Configuration
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.text.Editable
import android.text.Html
import android.text.InputFilter
import android.text.InputType
import android.text.TextWatcher
import android.text.method.LinkMovementMethod
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.view.inputmethod.EditorInfo
import android.webkit.CookieManager
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Button
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.HorizontalScrollView
import android.widget.LinearLayout
import android.widget.RadioButton
import android.widget.RadioGroup
import android.widget.ScrollView
import android.widget.Switch
import android.widget.TextView
import android.widget.Toast
import org.json.JSONObject
import java.text.SimpleDateFormat
import java.util.Date
import kotlin.concurrent.thread

/**
 * Het hoofdscherm: tabbladen Chat (in de app zelf), Kaart en BBS (de pagina's van AX25Chat op de Pi of PC) en Instellingen.
 * De schermen worden in code opgebouwd, zonder layoutbestanden of extra bibliotheken.
 */
class MainActivity : Activity() {
    companion object {
        const val GESPREK = "gesprek"
        const val TAB = "tab"
        // Kleuren: licht of donker (Instellingen → Weergave; standaard volgt de app het systeem). Gelijk aan de webpagina.
        private var KOP: Int = 0xFF1D4F91.toInt()
        private var BLAUW: Int = 0xFF1D4F91.toInt()
        private var BLAUW_Z: Int = 0xFFE8EEF8.toInt()
        private var GRIJS: Int = 0xFF5B6470.toInt()
        private var LIJN: Int = 0xFFDDE1E6.toInt()
        private var ACHTER: Int = 0xFFF6F7F9.toInt()
        private var VLAK: Int = Color.WHITE
        private var TEKST: Int = 0xFF1B1F24.toInt()
        private var ROOD: Int = 0xFFB3261E.toInt()
        private var GROEN: Int = 0xFF1E7A3A.toInt()

        // Accentkleur (Instellingen → Weergave), zoals op de webpagina: kop, accent en accent zacht, licht en donker
        private val KLEUREN = listOf("blauw" to M("Blauw"), "groen" to M("Groen"), "oranje" to M("Oranje"), "paars" to M("Paars"),
            "antraciet" to M("Antraciet"))
        private val KLEUR_LICHT = mapOf(
            "blauw" to longArrayOf(0xFF1D4F91, 0xFF1D4F91, 0xFFE8EEF8), "groen" to longArrayOf(0xFF1E6B45, 0xFF1E6B45, 0xFFE4F2EA),
            "oranje" to longArrayOf(0xFFA34E0C, 0xFFA34E0C, 0xFFFCEDE1), "paars" to longArrayOf(0xFF5B3EA6, 0xFF5B3EA6, 0xFFEFEBF8),
            "antraciet" to longArrayOf(0xFF3B434D, 0xFF3B434D, 0xFFECEEF1))
        private val KLEUR_DONKER = mapOf(
            "blauw" to longArrayOf(0xFF173A6B, 0xFF8AB4F8, 0xFF1C2A40), "groen" to longArrayOf(0xFF17402C, 0xFF7FD1A3, 0xFF15301F),
            "oranje" to longArrayOf(0xFF6B3510, 0xFFF5A86A, 0xFF3A2414), "paars" to longArrayOf(0xFF35246B, 0xFFB9A6F2, 0xFF272040),
            "antraciet" to longArrayOf(0xFF2A3038, 0xFFC3CAD3, 0xFF2A2F36))

        private fun zetKleuren(donker: Boolean, kleur: String) {
            val k = (if (donker) KLEUR_DONKER else KLEUR_LICHT).let { it[kleur] ?: it.getValue("blauw") }
            KOP = k[0].toInt()
            BLAUW = k[1].toInt()
            BLAUW_Z = k[2].toInt()
            GRIJS = if (donker) 0xFFA0A8B3.toInt() else 0xFF5B6470.toInt()
            LIJN = if (donker) 0xFF30353C.toInt() else 0xFFDDE1E6.toInt()
            ACHTER = if (donker) 0xFF14171B.toInt() else 0xFFF6F7F9.toInt()
            VLAK = if (donker) 0xFF1D2126.toInt() else Color.WHITE
            TEKST = if (donker) 0xFFE8EAED.toInt() else 0xFF1B1F24.toInt()
            ROOD = if (donker) 0xFFF28B82.toInt() else 0xFFB3261E.toInt()
            GROEN = if (donker) 0xFF81C995.toInt() else 0xFF1E7A3A.toInt()
        }
        private val STAND = mapOf(
            "wacht" to M("wacht op zenden"), "verzonden" to M("verzonden, wacht op bevestiging"),
            "bevestigd" to M("bevestigd ✓✓"), "mislukt" to M("niet bevestigd"), "gestopt" to M("gestopt, niet bevestigd"),
            "geweigerd" to M("geweigerd"), "cq" to M("verzonden"),
        )
    }

    private lateinit var inhoud: FrameLayout
    private lateinit var tabs: LinearLayout
    private lateinit var kopStand: TextView
    private var verbindingStand: TextView? = null          // regel onder het adres in Instellingen
    private var tab = "chat"

    // chat
    private lateinit var chatScherm: LinearLayout
    private lateinit var gesprekBalk: LinearLayout
    private lateinit var gesprekKop: TextView
    private lateinit var lijst: LinearLayout
    private lateinit var lijstScroll: ScrollView
    private lateinit var aanVeld: EditText
    private lateinit var tekstVeld: EditText
    private lateinit var typen: LinearLayout

    private var web: WebView? = null
    private val ververs: () -> Unit = { tekenChat() }

    private fun dp(v: Int) = TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v.toFloat(), resources.displayMetrics).toInt()

    private fun rond(kleur: Int, rand: Int = 0, straal: Int = 12) = GradientDrawable().apply {
        setColor(kleur); cornerRadius = dp(straal).toFloat(); if (rand != 0) setStroke(dp(1), rand)
    }

    /** Donker als de gebruiker dat koos, of bij 'Systeem volgen' als Android in de donkere modus staat. */
    private fun donker(): Boolean = when (Pi.thema(this)) {
        "donker" -> true
        "licht" -> false
        else -> (resources.configuration.uiMode and Configuration.UI_MODE_NIGHT_MASK) == Configuration.UI_MODE_NIGHT_YES
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        val donker = donker()
        zetKleuren(donker, Pi.kleur(this))
        setTheme(if (donker) android.R.style.Theme_Material_NoActionBar else android.R.style.Theme_Material_Light_NoActionBar)
        super.onCreate(savedInstanceState)
        Taal.laad(this)
        Pi.volgWifi(this)
        window.statusBarColor = KOP
        window.navigationBarColor = VLAK
        if (Build.VERSION.SDK_INT >= 27 && !donker) {
            window.decorView.systemUiVisibility = View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR   // donkere knopjes op lichte balk
        }

        val wortel = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setBackgroundColor(ACHTER) }
        val kop = LinearLayout(this).apply {
            setBackgroundColor(KOP); setPadding(dp(16), dp(12), dp(16), dp(12)); gravity = Gravity.CENTER_VERTICAL
        }
        kop.addView(TextView(this).apply {
            text = "AX25Chat"; setTextColor(Color.WHITE); textSize = 19f; typeface = Typeface.DEFAULT_BOLD
            setOnClickListener { toonOver() }                                   // tik op de naam: Over AX25Chat
        })
        kopStand = TextView(this).apply { setTextColor(0xD9FFFFFF.toInt()); textSize = 14f; setPadding(dp(10), 0, 0, 0) }
        kop.addView(kopStand, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
        kop.addView(Button(this).apply {                                       // frequentie wisselen
            text = T("Frequentie"); isAllCaps = false; textSize = 13f; setTextColor(Color.WHITE)
            background = rond(0x33FFFFFF, 0x66FFFFFF, 8); minHeight = 0; minimumHeight = 0
            setPadding(dp(10), dp(4), dp(10), dp(4))
            setOnClickListener { kiesFrequentie() }
        })
        wortel.addView(kop)

        inhoud = FrameLayout(this)
        wortel.addView(inhoud, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f))

        tabs = LinearLayout(this).apply { setBackgroundColor(VLAK); setPadding(dp(4), dp(4), dp(4), dp(4)) }
        for ((k, t) in listOf("chat" to "Chat", "kaart" to T("Kaart"), "bbs" to "BBS", "instellingen" to T("Instellingen"))) {
            tabs.addView(Button(this).apply {
                text = t; tag = k; isAllCaps = false; textSize = 14f
                setOnClickListener { kiesTab(k) }
            }, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
        }
        wortel.addView(tabs)
        setContentView(wortel)

        bouwChat()
        if (Build.VERSION.SDK_INT >= 33 &&
            checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 1)
        }
        val vorig = savedInstanceState?.getString("tab")     // na wisselen licht/donker: terug naar hetzelfde tabblad
        if (vorig != null) kiesTab(vorig) else { openGesprek(intent); kiesTab(tab) }
    }

    override fun onSaveInstanceState(uit: Bundle) {
        super.onSaveInstanceState(uit)
        uit.putString("tab", tab)
    }

    override fun onRequestPermissionsResult(code: Int, permissions: Array<out String>, uitslag: IntArray) {
        super.onRequestPermissionsResult(code, permissions, uitslag)
        if (code == 2) {
            if (uitslag.isNotEmpty() && uitslag[0] == PackageManager.PERMISSION_GRANTED) LiveService.start(this)
            else {
                Pi.zetGps(this, false)
                Toast.makeText(this, T("Zonder toestemming voor de locatie kan de app je positie niet sturen"), Toast.LENGTH_LONG).show()
                if (tab == "instellingen") kiesTab("instellingen")
            }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        openGesprek(intent)
    }

    private fun openGesprek(i: Intent?) {
        i?.getStringExtra(TAB)?.let { kiesTab(it); return }
        val g = i?.getStringExtra(GESPREK) ?: return
        Chat.actief = g
        kiesTab("chat")
    }

    override fun onResume() {
        super.onResume()
        Chat.zichtbaar = true
        Chat.sluitVenster = { runOnUiThread { finishAndRemoveTask() } }
        LiveService.start(this)             // ook na 'zelf gestopt zonder verbinding': app openen = weer luisteren
        Chat.luister(ververs)
        tekenChat()
    }

    override fun onPause() {
        Chat.zichtbaar = false
        Chat.stopLuisteren(ververs)
        super.onPause()
    }

    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        val w = web
        if (tab != "chat" && w != null && w.canGoBack()) w.goBack()
        else if (tab != "chat") kiesTab("chat")
        else super.onBackPressed()
    }

    // ------------------------------------------------------------------ tabbladen

    private fun kiesTab(k: String) {
        tab = k
        for (i in 0 until tabs.childCount) {
            val b = tabs.getChildAt(i) as Button
            val aan = b.tag == k
            b.setTextColor(if (aan) BLAUW else TEKST)
            b.background = rond(if (aan) BLAUW_Z else Color.TRANSPARENT, straal = 8)
        }
        inhoud.removeAllViews()
        when (k) {
            "chat" -> { inhoud.addView(chatScherm); tekenChat() }
            "kaart" -> inhoud.addView(webScherm("/kaart"))
            "bbs" -> inhoud.addView(webScherm("/bbs"))
            else -> inhoud.addView(instellingenScherm())
        }
    }

    /** De pagina's Kaart en BBS van AX25Chat (Pi of PC), zonder de kop en de tabbladen van de webpagina. */
    private fun webScherm(pad: String): View {
        val w = web ?: WebView(this).also { nieuw ->
            nieuw.settings.javaScriptEnabled = true
            nieuw.settings.domStorageEnabled = true
            nieuw.webViewClient = object : WebViewClient() {
                override fun shouldOverrideUrlLoading(view: WebView, req: WebResourceRequest): Boolean {
                    val u = req.url
                    if (u.host == Pi.adres(this@MainActivity).substringBefore(':') && (u.path ?: "/") in setOf("", "/", "/chat")) {
                        val aan = u.getQueryParameter("aan")                  // 'Bericht sturen' op de kaart
                        if (!aan.isNullOrBlank()) Chat.actief = aan.uppercase()
                        kiesTab("chat")
                        return true
                    }
                    return false
                }

                override fun onPageFinished(view: WebView, url: String) {
                    view.evaluateJavascript(
                        "(function(){var h=document.querySelector('header'),n=document.querySelector('nav');" +
                            "if(h)h.style.display='none';if(n)n.style.display='none';})()", null)
                }
            }
            web = nieuw
        }
        (w.parent as? ViewGroup)?.removeView(w)
        w.setBackgroundColor(ACHTER)
        // Kaart en BBS in hetzelfde thema als de app (de webpagina leest de keuze uit deze cookie)
        CookieManager.getInstance().setCookie(Pi.basis(this),
            "ax25chat-thema=" + (if (donker()) "donker" else "licht") + "; path=/; max-age=315360000")
        CookieManager.getInstance().setCookie(Pi.basis(this), "ax25chat-kleur=" + Pi.kleur(this) + "; path=/; max-age=315360000")
        w.loadUrl(Pi.basis(this) + pad)
        return w
    }

    private fun instellingenScherm(): View {
        val s = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(16), dp(16), dp(16), dp(16)) }
        fun label(t: String) = TextView(this).apply { text = t; typeface = Typeface.DEFAULT_BOLD; setPadding(0, dp(14), 0, dp(4)) }
        fun uitleg(t: String) = TextView(this).apply { text = t; setTextColor(GRIJS); textSize = 13f }

        s.addView(label(T("Adres van AX25Chat (Pi of PC)")))
        val adres = EditText(this).apply {
            setText(Pi.adres(this@MainActivity)); inputType = InputType.TYPE_TEXT_VARIATION_URI; setSingleLine()
        }
        s.addView(adres)
        verbindingStand = uitleg("").also { s.addView(it) }
        tekenChat()
        s.addView(uitleg(T("Pi onderweg, via de hotspot van de Pi: 10.42.0.1. Pi thuis op je eigen wifi: het adres dat je router " +
            "de Pi geeft (bijv. 192.168.1.50). PC (Linux of Windows): het adres met poort dat op de PC staat onder " +
            "Status → Telefoon en app (bijv. 192.168.1.20:8080).")))
        s.addView(Button(this).apply {
            text = T("Opslaan en opnieuw verbinden"); isAllCaps = false
            setOnClickListener {
                Pi.zetAdres(this@MainActivity, adres.text.toString())
                LiveService.stop(this@MainActivity)
                postDelayed({ LiveService.start(this@MainActivity) }, 500)
                Toast.makeText(this@MainActivity, T("Opgeslagen"), Toast.LENGTH_SHORT).show()
            }
        })

        s.addView(label(T("Meldingen")))
        s.addView(Switch(this).apply {
            text = T("Melding bij een nieuw bericht"); isChecked = Pi.meldingenAan(this@MainActivity)
            setOnCheckedChangeListener { _, aan -> Pi.zetMeldingen(this@MainActivity, aan) }
        })
        s.addView(uitleg(T("De app blijft op de achtergrond verbonden met AX25Chat. Android toont daarvoor een vaste melding " +
            "'AX25Chat luistert'; die kun je bij de meldingsinstellingen van Android verbergen.")))

        s.addView(label(T("Weergave")))
        val keuzes = listOf("systeem" to T("Systeem volgen"), "licht" to T("Licht"), "donker" to T("Donker"))
        s.addView(RadioGroup(this).apply {
            orientation = RadioGroup.HORIZONTAL
            for ((k, t) in keuzes) addView(RadioButton(this@MainActivity).apply {
                id = View.generateViewId(); text = t; tag = k; isChecked = Pi.thema(this@MainActivity) == k
                setPadding(0, 0, dp(12), 0)
            })
            setOnCheckedChangeListener { g, id ->
                val k = g.findViewById<RadioButton>(id)?.tag as? String ?: return@setOnCheckedChangeListener
                if (k != Pi.thema(this@MainActivity)) {
                    Pi.zetThema(this@MainActivity, k)
                    recreate()                                               // scherm opnieuw opbouwen in de nieuwe kleuren
                }
            }
        })
        s.addView(TextView(this).apply { text = T("Kleur"); setPadding(0, dp(8), 0, 0) })
        val kleurKeuze = RadioGroup(this).apply { orientation = RadioGroup.VERTICAL }
        for ((k, t) in KLEUREN) kleurKeuze.addView(RadioButton(this).apply {
            id = View.generateViewId(); tag = k; isChecked = Pi.kleur(this@MainActivity) == k
            // gekleurd bolletje voor de naam, in de kleur van de balk
            text = android.text.SpannableString("●  " + T(t)).apply {
                setSpan(android.text.style.ForegroundColorSpan(KLEUR_LICHT.getValue(k)[0].toInt()), 0, 1,
                    android.text.Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
            }
        })
        kleurKeuze.setOnCheckedChangeListener { g, id ->
            val k = g.findViewById<RadioButton>(id)?.tag as? String ?: return@setOnCheckedChangeListener
            if (k != Pi.kleur(this@MainActivity)) {
                Pi.zetKleur(this@MainActivity, k)
                recreate()
            }
        }
        s.addView(kleurKeuze)
        s.addView(uitleg(T("Systeem volgen: licht of donker zoals de rest van je telefoon. De kleur geldt voor de balk, " +
            "knoppen en het gekozen gesprek. Beide gelden ook voor Kaart en BBS in de app.")))

        s.addView(label(T("Taal")))
        val taalKeuze = RadioGroup(this).apply { orientation = RadioGroup.VERTICAL }
        for ((k, t) in Taal.TALEN) taalKeuze.addView(RadioButton(this).apply {
            id = View.generateViewId(); text = if (k == "systeem") T("Systeem volgen") else t; tag = k
            isChecked = Pi.taal(this@MainActivity) == k
        })
        taalKeuze.setOnCheckedChangeListener { g, id ->
            val k = g.findViewById<RadioButton>(id)?.tag as? String ?: return@setOnCheckedChangeListener
            if (k != Pi.taal(this@MainActivity)) {
                Pi.zetTaal(this@MainActivity, k)
                Taal.laad(this@MainActivity)
                LiveService.start(this@MainActivity)                         // ook de vaste melding in de nieuwe taal
                recreate()
            }
        }
        s.addView(taalKeuze)
        s.addView(uitleg(T("Kaart en BBS zijn pagina's van AX25Chat zelf. Die taal kies je op de webpagina of op de PC, " +
            "rechts in de balk (NL, EN of DE).")))

        s.addView(label(T("GPS van de telefoon")))
        val gpsStand = uitleg(Chat.gpsStand)
        s.addView(Switch(this).apply {
            text = T("Mijn positie naar AX25Chat sturen (voor het APRS-baken en de kaart)"); isChecked = Pi.gpsAan(this@MainActivity)
            setOnCheckedChangeListener { _, aan ->
                Pi.zetGps(this@MainActivity, aan)
                if (aan && checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) != PackageManager.PERMISSION_GRANTED) {
                    requestPermissions(arrayOf(Manifest.permission.ACCESS_FINE_LOCATION,
                        Manifest.permission.ACCESS_COARSE_LOCATION), 2)
                } else {
                    LiveService.start(this@MainActivity)
                }
                postDelayed({ gpsStand.text = Chat.gpsStand }, 1500)
            }
        })
        s.addView(gpsStand)
        s.addView(uitleg(T("Zet in AX25Chat bij het APRS-baken (tabblad Radio) 'Positie uit' op 'GPS van de telefoon' en het " +
            "baken aan. De app stuurt elke 10 seconden je positie, ook met het scherm uit. Dan heb je geen GPS-stickje nodig.")))

        s.addView(label(T("AX25Chat instellen")))
        s.addView(uitleg(T("Set, roepnaam, Mijn frequenties, de BBS-lijst, het baken en de offline kaart stel je eenmalig in op " +
            "de webpagina van de Pi (tabblad Radio, gebruiker beheer) of in het AX25Chat-venster op de PC.")))
        s.addView(Button(this).apply {
            text = T("Webpagina van AX25Chat openen"); isAllCaps = false
            setOnClickListener { startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(Pi.basis(this@MainActivity) + "/radio"))) }
        })

        s.addView(label(T("Over")))
        s.addView(Button(this).apply {
            text = T("Over AX25Chat…"); isAllCaps = false
            setOnClickListener { toonOver() }
        })

        s.addView(label(T("Stoppen")))
        s.addView(TextView(this).apply { text = T("Zelf stoppen als er zo lang geen verbinding is:"); textSize = 14f })
        val stopKeuzes = listOf(5 to "5 min", 10 to "10 min", 30 to "30 min", 0 to T("Nooit"))
        s.addView(RadioGroup(this).apply {
            orientation = RadioGroup.HORIZONTAL
            for ((m, t) in stopKeuzes) addView(RadioButton(this@MainActivity).apply {
                id = View.generateViewId(); text = t; tag = m; isChecked = Pi.stopNa(this@MainActivity) == m
                setPadding(0, 0, dp(12), 0)
            })
            setOnCheckedChangeListener { g, id ->
                val m = g.findViewById<RadioButton>(id)?.tag as? Int ?: return@setOnCheckedChangeListener
                Pi.zetStopNa(this@MainActivity, m)
            }
        })
        s.addView(uitleg(T("Staat de Pi of PC uit, of ben je buiten bereik, dan stopt de app na deze tijd vanzelf met " +
            "luisteren om de accu te sparen. Zolang de app op het scherm staat, telt de tijd niet. Open de app om weer te verbinden.")))
        s.addView(Button(this).apply {
            text = T("Stoppen met luisteren en app sluiten"); isAllCaps = false
            setOnClickListener { LiveService.stop(this@MainActivity); finishAndRemoveTask() }
        })
        s.addView(uitleg(T("Stopt het luisteren en de GPS, haalt alle meldingen van AX25Chat weg (de berichten zelf blijven " +
            "bewaard) en sluit de app. Open de app om weer te verbinden.")))
        s.addView(uitleg(T("Versie {0}", packageManager.getPackageInfo(packageName, 0).versionName ?: "")))
        return ScrollView(this).apply { addView(s) }
    }

    // ------------------------------------------------------------------ over

    /** Venstertje Over AX25Chat, met dezelfde gegevens als de knop Over… op de webpagina (ax25chat_over.py). */
    private fun toonOver() {
        val versie = try { packageManager.getPackageInfo(packageName, 0).versionName ?: "" } catch (_: Exception) { "" }
        val met = when (Pi.toestel(this)) {
            "Pi" -> "Raspberry Pi"
            "PC" -> T("PC (Linux of Windows)")
            else -> T("nog niet bekend")
        }
        val onderdelen = Over.ONDERDELEN.joinToString("") { (n, wat, lic, url) ->
            "&#8226; <a href=\"$url\">${Html.escapeHtml(n)}</a>: ${Html.escapeHtml(T(wat))} (${Html.escapeHtml(lic)})<br>"
        }
        val tekst = "${Html.escapeHtml(T(Over.OMSCHRIJVING))}<br><br>" +
            "<b>${T("Versie app")}:</b> ${Html.escapeHtml(versie.ifEmpty { T("onbekend") })}<br>" +
            "<b>${T("Verbonden met")}:</b> ${Html.escapeHtml(met)} (${Html.escapeHtml(Pi.adres(this))})<br>" +
            "<b>${T("Gemaakt door")}:</b> ${Html.escapeHtml(T(Over.MAKERS))}<br>" +
            "<b>${T("Contact")}:</b> <a href=\"mailto:${Over.EMAIL}\">${Over.EMAIL}</a><br>" +
            "<b>${T("Broncode")}:</b> <a href=\"${Over.GITHUB}\">${Over.GITHUB.removePrefix("https://")}</a><br>" +
            (if (Over.DONATIE.isEmpty()) "" else
                "<b>${T("Doneren")}:</b> <a href=\"${Over.DONATIE}\">${T("Doneren via PayPal")}</a>. ${Html.escapeHtml(T(Over.DONATIE_TEKST))}<br>") +
            "<b>${T("Licentie")}:</b> ${Html.escapeHtml(Over.LICENTIE)}<br><br>" +
            "<b>${T("Met dank aan")}</b><br>$onderdelen"
        val inhoud = TextView(this).apply {
            text = Html.fromHtml(tekst, Html.FROM_HTML_MODE_LEGACY)
            movementMethod = LinkMovementMethod.getInstance()
            textSize = 14f; setPadding(dp(22), dp(12), dp(22), dp(4))
        }
        android.app.AlertDialog.Builder(this)
            .setTitle(Over.NAAM)
            .setView(ScrollView(this).apply { addView(inhoud) })
            .setPositiveButton(T("Sluiten"), null)
            .show()
    }

    // ------------------------------------------------------------------ chat

    private fun bouwChat() {
        chatScherm = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        gesprekBalk = LinearLayout(this).apply { setPadding(dp(8), dp(8), dp(8), dp(4)) }
        chatScherm.addView(HorizontalScrollView(this).apply { isHorizontalScrollBarEnabled = false; addView(gesprekBalk) })

        val kop = LinearLayout(this).apply { gravity = Gravity.CENTER_VERTICAL; setPadding(dp(14), dp(4), dp(8), dp(4)) }
        gesprekKop = TextView(this).apply { typeface = Typeface.DEFAULT_BOLD; textSize = 15f }
        kop.addView(gesprekKop, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
        kop.addView(Button(this).apply {
            text = T("Wissen"); isAllCaps = false; textSize = 13f
            setOnClickListener { wis() }
        })
        chatScherm.addView(kop)

        lijst = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(12), dp(8), dp(12), dp(8)) }
        lijstScroll = ScrollView(this).apply { addView(lijst); isFillViewport = true }
        chatScherm.addView(lijstScroll, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f))

        typen = LinearLayout(this).apply {
            setBackgroundColor(VLAK); setPadding(dp(8), dp(6), dp(8), dp(6)); gravity = Gravity.CENTER_VERTICAL
        }
        aanVeld = EditText(this).apply {
            hint = T("Aan"); setSingleLine(); filters = arrayOf(InputFilter.AllCaps(), InputFilter.LengthFilter(9))
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_CAP_CHARACTERS
        }
        typen.addView(aanVeld, LinearLayout.LayoutParams(dp(104), ViewGroup.LayoutParams.WRAP_CONTENT))
        tekstVeld = EditText(this).apply {
            hint = T("Bericht"); setSingleLine(); imeOptions = EditorInfo.IME_ACTION_SEND
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_CAP_SENTENCES
            setOnEditorActionListener { _, actie, _ -> if (actie == EditorInfo.IME_ACTION_SEND) { verstuur(); true } else false }
        }
        typen.addView(tekstVeld, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
        val teller = TextView(this).apply { setTextColor(GRIJS); textSize = 12f; setPadding(dp(4), 0, dp(4), 0) }
        tekstVeld.addTextChangedListener(object : TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) {}
            override fun onTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) {}
            override fun afterTextChanged(s: Editable?) {
                val n = s?.length ?: 0
                teller.text = if (n > 67) T("{0} delen", (n + 66) / 67) else if (n > 50) "$n/67" else ""
            }
        })
        typen.addView(teller)
        typen.addView(Button(this).apply { text = T("Stuur"); isAllCaps = false; setOnClickListener { verstuur() } })
        chatScherm.addView(typen)
    }

    private fun tijd(t: Double) = SimpleDateFormat("HH:mm", Taal.locale).format(Date((t * 1000).toLong()))

    private fun tekenChat() {
        if (!::chatScherm.isInitialized) return
        // Regel 1: roepnaam en verbinding; regel 2: frequentie · mode · snelheid (past zo ook op een smal scherm)
        kopStand.text = (Chat.mij.ifEmpty { "" }) + (if (Chat.verbonden) "  ●" else "  ○ " + T("geen verbinding met {0}", Pi.naam(this))) +
            if (Chat.verbonden && Chat.frequentie.isNotEmpty()) "\n" + Chat.frequentie else ""
        verbindingStand?.text = if (Chat.verbonden) T("Verbonden met {0} ({1})", Pi.naam(this), Pi.adres(this))
            else Chat.verbindingFout.ifEmpty { T("Verbinden met {0}…", Pi.adres(this)) }

        // Vaste knoppen: CQ, Monitor, het open gesprek en 'Gesprekken (n)'. De rest zit in de lijst Gesprekken,
        // zodat de rij niet volloopt als je veel stations gewerkt hebt.
        if (tab == "chat" && Chat.zichtbaar && Chat.actief != Chat.MONITOR) Chat.markeerGelezen(this, Chat.actief)
        val alle = Chat.gesprekken().filter { it != "CQ" && it != Chat.MONITOR }
        val elders = alle.any { it != Chat.actief && Chat.ongelezen(this, it) }
        val knoppen = mutableListOf("CQ", Chat.MONITOR)
        if (Chat.actief != "CQ" && Chat.actief != Chat.MONITOR) knoppen.add(Chat.actief)
        knoppen.add("+")
        gesprekBalk.removeAllViews()
        for (g in knoppen) {
            gesprekBalk.addView(Button(this).apply {
                val stip = if (g == "+") elders else g != Chat.actief && g != Chat.MONITOR && Chat.ongelezen(this@MainActivity, g)
                text = when (g) {
                    "+" -> T("Gesprekken") + (if (alle.isNotEmpty()) " (${alle.size})" else "") + " ▾"
                    Chat.MONITOR -> "Monitor"; else -> g
                } + if (stip) "  ●" else ""
                isAllCaps = false; textSize = 14f
                val aan = g == Chat.actief
                setTextColor(if (stip) ROOD else if (aan) BLAUW else TEKST)
                background = rond(if (aan) BLAUW_Z else VLAK, if (aan) BLAUW else LIJN, 8)
                setPadding(dp(12), 0, dp(12), 0)
                setOnClickListener {
                    if (g == "+") toonGesprekken() else { Chat.actief = g; tekenChat() }
                }
            }, LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, dp(44)).apply { marginEnd = dp(6) })
        }

        val a = Chat.actief
        gesprekKop.text = when (a) {
            Chat.MONITOR -> T("Monitor · alles wat {0} hoort", Pi.naam(this))
            "CQ" -> T("CQ · aan iedereen, zonder bevestiging")
            else -> T("{0} · bericht met bevestiging", a)
        }
        typen.visibility = if (a == Chat.MONITOR) View.GONE else View.VISIBLE
        if (!aanVeld.hasFocus()) aanVeld.setText(if (a == Chat.MONITOR) "" else a)

        val onderaan = lijstScroll.scrollY + lijstScroll.height >= lijst.height - dp(40)
        lijst.removeAllViews()
        if (a == Chat.MONITOR) {
            val regels = synchronized(Chat) { Chat.monitor.toList() }
            if (regels.isEmpty()) lijst.addView(leeg(T("Nog niets gehoord.")))
            for (r in regels) lijst.addView(TextView(this).apply {
                text = r; typeface = Typeface.MONOSPACE; textSize = 12f; setPadding(0, dp(3), 0, dp(3))
            })
        } else {
            val berichten = Chat.vanGesprek(a)
            if (berichten.isEmpty()) lijst.addView(leeg(if (Chat.verbonden) T("Nog geen berichten.") else
                T("Geen verbinding met {0} ({1}). Pi onderweg: ben je verbonden met de wifi van de Pi? " +
                    "Kies bij de melding 'geen internet' voor Verbonden blijven. PC: staat 'Bereikbaar vanaf telefoon' aan " +
                    "en zitten telefoon en PC op dezelfde wifi?", Pi.naam(this), Pi.adres(this))))
            for (b in berichten) lijst.addView(bel(b))
        }
        if (onderaan) lijstScroll.post { lijstScroll.fullScroll(View.FOCUS_DOWN) }
    }

    private fun leeg(t: String) = TextView(this).apply {
        text = t; setTextColor(GRIJS); gravity = Gravity.CENTER; setPadding(dp(20), dp(40), dp(20), dp(20))
    }

    private fun bel(b: Bericht): View {
        val uit = b.richting == "uit"
        val vak = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL; setPadding(dp(12), dp(8), dp(12), dp(8))
            background = rond(if (uit) BLAUW_Z else VLAK, if (b.status == "mislukt") ROOD else if (uit) 0 else LIJN)
        }
        if (!uit && b.aan == "CQ") vak.addView(TextView(this).apply {
            text = b.van; setTextColor(BLAUW); textSize = 12f; typeface = Typeface.DEFAULT_BOLD
        })
        vak.addView(TextView(this).apply { text = b.tekst; textSize = 16f; setTextColor(TEKST) })
        val meta = LinearLayout(this).apply { gravity = Gravity.CENTER_VERTICAL }
        val st = STAND[b.status]?.let { T(it) } ?: ""
        meta.addView(TextView(this).apply {
            text = tijd(b.tijd) + (if (st.isNotEmpty()) " · $st" else "") + (if (b.via.isNotEmpty()) " · ${b.via}" else "")
            textSize = 12f; setTextColor(if (b.status == "bevestigd") GROEN else GRIJS)
        })
        fun knop(t: String, pad: String) = Button(this).apply {
            text = t; isAllCaps = false; textSize = 12f; minHeight = 0; minimumHeight = 0; setPadding(dp(8), dp(2), dp(8), dp(2))
            setOnClickListener { actie(pad, JSONObject().put("id", b.id)) }
        }
        if (b.status == "mislukt" || b.status == "gestopt") meta.addView(knop(T("Opnieuw"), "/api/opnieuw"))
        if (uit && b.nummer != null && (b.status == "wacht" || b.status == "verzonden")) meta.addView(knop(T("Stop"), "/api/stop"))
        vak.addView(meta)
        val rij = LinearLayout(this).apply { gravity = if (uit) Gravity.END else Gravity.START; setPadding(0, dp(4), 0, dp(4)) }
        rij.addView(vak, LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
            if (uit) marginStart = dp(48) else marginEnd = dp(48)
        })
        return rij
    }

    /** Frequentie kiezen uit Mijn frequenties en de 2 m-kanalen (zoals bij Station op de webpagina). */
    private fun kiesFrequentie() {
        thread {
            val d = try { Pi.haal(this, "/api/frequenties") } catch (_: Exception) { null }
            runOnUiThread {
                if (d == null) {
                    Toast.makeText(this, T("Geen verbinding met {0}", Pi.naam(this)), Toast.LENGTH_SHORT).show(); return@runOnUiThread
                }
                val lijst = d.optJSONArray("keuzes") ?: return@runOnUiThread
                val huidig = d.optLong("huidig")
                val teksten = Array(lijst.length()) { i ->
                    val k = lijst.getJSONObject(i)
                    (if (k.optBoolean("eigen")) "★ " else "") + k.optString("tekst")
                }
                val gekozen = (0 until lijst.length()).firstOrNull { lijst.getJSONObject(it).optLong("hz") == huidig } ?: -1
                android.app.AlertDialog.Builder(this)
                    .setTitle(if (d.optBoolean("cat")) T("Frequentie ({0} zet de set erop)", Pi.naam(this))
                        else T("Frequentie (zet de set zelf goed: geen CAT)"))
                    .setSingleChoiceItems(teksten, gekozen) { dlg, i ->
                        dlg.dismiss()
                        zetFrequentie(lijst.getJSONObject(i).optLong("hz"))
                    }
                    .setNegativeButton(T("Annuleren"), null)
                    .show()
            }
        }
    }

    private fun zetFrequentie(hz: Long) {
        thread {
            val melding = try {
                val a = Pi.stuur(this, "/api/frequentie", JSONObject().put("hz", hz))
                if (!a.has("fout") || a.has("kort")) Chat.zetFrequentie(Chat.standVan(a).ifEmpty { Chat.frequentie })
                if (a.has("fout")) a.optString("fout") else T("Frequentie: {0}", Chat.standVan(a))
            } catch (_: Exception) {
                T("Geen verbinding met {0}", Pi.naam(this))
            }
            runOnUiThread { Toast.makeText(this, melding, Toast.LENGTH_LONG).show() }
        }
    }

    /**
     * De lijst Gesprekken: bovenaan 'Nieuw gesprek', daaronder elk tegenstation met tijd en het laatste bericht,
     * nieuwste eerst; ● = ongelezen. Tik opent het gesprek, ✕ verwijdert het (na een vraag).
     */
    private fun toonGesprekken() {
        val vak = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(8), dp(4), dp(8), dp(8)) }
        val scherm = android.app.AlertDialog.Builder(this)
            .setTitle(T("Gesprekken"))
            .setView(ScrollView(this).apply { addView(vak) })
            .setNegativeButton(T("Sluiten"), null)
            .create()
        vak.addView(Button(this).apply {
            text = T("+ Nieuw gesprek"); isAllCaps = false; textSize = 15f
            setTextColor(BLAUW); background = rond(BLAUW_Z, BLAUW, 8)
            setOnClickListener { scherm.dismiss(); nieuwGesprek() }
        }, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(48)).apply { bottomMargin = dp(8) })
        val laatste = Chat.overzicht().filter { it.gesprek != "CQ" }
        if (laatste.isEmpty()) vak.addView(leeg(T("Nog geen gesprekken. Start er een met Nieuw gesprek, of typ een roepnaam bij Aan.")))
        val vandaag = SimpleDateFormat("yyyyMMdd", Taal.locale).format(Date())
        for (b in laatste) {
            val g = b.gesprek
            val nieuw = Chat.ongelezen(this, g)
            val rij = LinearLayout(this).apply {
                gravity = Gravity.CENTER_VERTICAL; setPadding(dp(12), dp(10), dp(4), dp(10))
                background = rond(if (g == Chat.actief) BLAUW_Z else VLAK, LIJN, 8)
                setOnClickListener { scherm.dismiss(); Chat.actief = g; tekenChat() }
            }
            val tekst = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
            val boven = LinearLayout(this).apply { gravity = Gravity.CENTER_VERTICAL }
            boven.addView(TextView(this).apply {
                text = g + if (nieuw) "  ●" else ""; textSize = 16f; typeface = Typeface.DEFAULT_BOLD
                setTextColor(if (nieuw) ROOD else TEKST)
            }, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
            val wanneer = Date((b.tijd * 1000).toLong())
            boven.addView(TextView(this).apply {
                text = if (SimpleDateFormat("yyyyMMdd", Taal.locale).format(wanneer) == vandaag) tijd(b.tijd)
                    else SimpleDateFormat("d MMM", Taal.locale).format(wanneer)
                textSize = 12f; setTextColor(GRIJS)
            })
            tekst.addView(boven)
            tekst.addView(TextView(this).apply {
                text = (if (b.richting == "uit") T("Jij:") + " " else "") + b.tekst
                textSize = 13f; setTextColor(GRIJS); setSingleLine(); ellipsize = android.text.TextUtils.TruncateAt.END
            })
            rij.addView(tekst, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
            rij.addView(Button(this).apply {
                text = "✕"; textSize = 16f; setTextColor(GRIJS); background = null
                contentDescription = T("Gesprek met {0} verwijderen", g)
                setOnClickListener { scherm.dismiss(); wis(g, verwijderen = true) }
            }, LinearLayout.LayoutParams(dp(48), dp(48)))
            vak.addView(rij, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
                .apply { bottomMargin = dp(6) })
        }
        scherm.show()
    }

    private fun nieuwGesprek() {
        val veld = EditText(this).apply {
            hint = T("bijv. PA1ABC-9"); filters = arrayOf(InputFilter.AllCaps(), InputFilter.LengthFilter(9)); setSingleLine()
        }
        android.app.AlertDialog.Builder(this)
            .setTitle(T("Roepnaam van het tegenstation"))
            .setView(veld)
            .setPositiveButton("OK") { _, _ ->
                val c = veld.text.toString().trim().uppercase()
                if (c.isNotEmpty()) { Chat.actief = c; tekenChat() }
            }
            .setNegativeButton(T("Annuleren"), null)
            .show()
    }

    private fun verstuur() {
        val aan = aanVeld.text.toString().trim().uppercase().ifEmpty { Chat.actief }
        val tekst = tekstVeld.text.toString().trim()
        if (tekst.isEmpty()) return
        thread {
            try {
                val d = Pi.stuur(this, "/api/berichten", JSONObject().put("aan", aan).put("tekst", tekst))
                val fouten = d.optJSONArray("fouten")
                if (fouten != null && fouten.length() > 0) {
                    runOnUiThread { Toast.makeText(this, fouten.join("; ").replace("\"", ""), Toast.LENGTH_LONG).show() }
                    return@thread
                }
                val uit = d.optJSONArray("berichten")
                if (uit != null) for (i in 0 until uit.length()) Chat.voegToe(Bericht.van(uit.getJSONObject(i)))
                runOnUiThread {
                    tekstVeld.setText("")
                    Chat.actief = if (aan == "CQ") "CQ" else aan
                    tekenChat()
                    lijstScroll.post { lijstScroll.fullScroll(View.FOCUS_DOWN) }
                }
            } catch (e: Exception) {
                runOnUiThread { Toast.makeText(this, T("Niet verstuurd: geen verbinding met {0}", Pi.naam(this)), Toast.LENGTH_LONG).show() }
            }
        }
    }

    private fun actie(pad: String, data: JSONObject) {
        thread {
            try {
                Pi.stuur(this, pad, data)
            } catch (_: Exception) {
                runOnUiThread { Toast.makeText(this, T("Geen verbinding met {0}", Pi.naam(this)), Toast.LENGTH_SHORT).show() }
            }
        }
    }

    private fun wis(g: String = Chat.actief, verwijderen: Boolean = false) {
        android.app.AlertDialog.Builder(this)
            .setMessage(when {
                verwijderen -> T("Gesprek met {0} verwijderen? De berichten worden ook op {1} gewist.", g, Pi.naam(this))
                g == Chat.MONITOR -> T("Berichten van de Monitor wissen? Ook op {0}.", Pi.naam(this))
                g == "CQ" -> T("Berichten van CQ (iedereen) wissen? Ook op {0}.", Pi.naam(this))
                else -> T("Berichten van het gesprek met {0} wissen? Ook op {1}.", g, Pi.naam(this))
            })
            .setPositiveButton(if (verwijderen) T("Verwijderen") else T("Wissen")) { _, _ ->
                thread {
                    try {
                        Pi.stuur(this, "/api/wis", JSONObject().put("gesprek", g))
                        Chat.wisLokaal(g)
                        if (verwijderen && Chat.actief == g) runOnUiThread { Chat.actief = "CQ"; tekenChat() }
                    } catch (_: Exception) {
                        runOnUiThread { Toast.makeText(this, T("Geen verbinding met {0}", Pi.naam(this)), Toast.LENGTH_SHORT).show() }
                    }
                }
            }
            .setNegativeButton(T("Annuleren"), null)
            .show()
    }
}
