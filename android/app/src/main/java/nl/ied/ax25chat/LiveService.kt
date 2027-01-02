package nl.ied.ax25chat

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder
import android.Manifest
import android.content.pm.PackageManager
import android.location.Location
import android.location.LocationListener
import android.location.LocationManager
import android.os.Bundle
import android.os.Looper
import org.json.JSONObject
import java.net.ConnectException
import java.net.NoRouteToHostException
import java.net.SocketTimeoutException
import java.net.UnknownHostException
import java.text.SimpleDateFormat
import java.util.Date

/**
 * Houdt de verbinding met AX25Chat (Pi of PC) open (/api/live), ook als de app op de achtergrond staat of het scherm uit is.
 * Een nieuw bericht aan jou of aan CQ geeft een melding. Valt de verbinding weg (buiten bereik van de hotspot,
 * AX25Chat herstart), dan probeert de service het na 3 seconden opnieuw, na vijf mislukte pogingen elke 10 seconden en
 * na 2 minuten zonder verbinding elke 30 seconden. Komt de wifi terug, dan meteen. De reden staat in Chat.verbindingFout
 * (Instellingen en de vaste melding).
 *
 * Is er een tijd lang (Instellingen, standaard 10 minuten) geen verbinding terwijl de app niet op het scherm staat, dan
 * stopt de dienst zelf, om de accu te sparen (Pi of PC staat uit, of je bent ver buiten bereik), en gaat de app
 * helemaal dicht. De app openen start het luisteren weer.
 *
 * Staat 'GPS van de telefoon' aan, dan stuurt de dienst ook elke 10 seconden de positie naar AX25Chat (/api/positie),
 * voor het APRS-baken (bron 'GPS van de telefoon' in AX25Chat) en de kaart.
 *
 * Android eist bij zo'n achtergronddienst een vaste melding ("AX25Chat luistert"); die kun je in de
 * instellingen van Android verbergen.
 */
class LiveService : Service() {
    @Volatile private var stoppen = false
    @Volatile private var verbinding: java.net.HttpURLConnection? = null    // de open /api/live van deze dienst
    private var draad: Thread? = null
    private var volgendeId = 100
    private var gpsLuisteraar: LocationListener? = null
    @Volatile private var laatstVerstuurd = 0L

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        Taal.laad(this)
        if (intent?.action == STOP) {
            // Met de hand gestopt: alles weg, ook de meldingen van berichten (die staan nog in de app en op de Pi of PC)
            helemaalStoppen()
            getSystemService(NotificationManager::class.java).cancelAll()
            Chat.zetFout(T("Gestopt met luisteren. Open de app om weer te verbinden."))
            appDicht()
            return START_NOT_STICKY
        }
        kanalen(this)
        val vast = vasteMelding(T("Verbinden met {0}…", Pi.naam(this)))
        var gps = gpsMag(this)
        if (Build.VERSION.SDK_INT >= 34) {
            try {
                startForeground(VAST_ID, vast, ServiceInfo.FOREGROUND_SERVICE_TYPE_REMOTE_MESSAGING or
                    (if (gps) ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION else 0))
            } catch (e: SecurityException) {
                // Locatie mag niet vanaf de achtergrond starten (bijv. na een herstart): zonder GPS verder
                gps = false
                startForeground(VAST_ID, vast, ServiceInfo.FOREGROUND_SERVICE_TYPE_REMOTE_MESSAGING)
                Chat.gpsStand = T("GPS start weer als je de app opent")
            }
        } else {
            startForeground(VAST_ID, vast)
        }
        if (gps) startGps() else stopGps()
        if (draad?.isAlive != true || stoppen) {        // ook na een STOP vlak hiervoor (zelfde dienst)
            stoppen = false
            val gen = ++generatie
            draad = Thread({ lus(gen) }, "ax25chat-live").also { it.start() }
        }
        return START_STICKY
    }

    override fun onDestroy() {
        stopDraad()
        stopGps()
        super.onDestroy()
    }

    /** Draad, GPS en de vaste melding stoppen en de dienst afsluiten. */
    private fun helemaalStoppen() {
        stopDraad()
        stopGps()
        Chat.zetVerbonden(false)
        stopForeground(STOP_FOREGROUND_REMOVE)
        stopSelf()
    }

    /**
     * Te lang geen verbinding: zelf stoppen, zonder melding achter te laten (een melding houdt een icoon in de
     * statusbalk, en dan lijkt de app nog te draaien). Berichtmeldingen blijven staan (ongelezen berichten). App
     * openen verbindt weer.
     */
    private fun stopZonderVerbinding(minuten: Int) {
        helemaalStoppen()
        Chat.zetFout(T("Gestopt: {0} minuten geen verbinding. Open de app om opnieuw te verbinden.", minuten))
        appDicht()
    }

    /**
     * De hele app dicht: het venster uit de lijst met recente apps en daarna het proces zelf, zodat er echt niets meer
     * draait (ook de wifi-volger niet). Staat de app op dat moment op het scherm, dan blijft hij open; hij verbindt dan
     * gewoon opnieuw.
     */
    private fun appDicht() {
        if (Chat.zichtbaar) return
        Chat.sluitVenster?.invoke()
        android.os.Handler(Looper.getMainLooper()).postDelayed({
            if (!Chat.zichtbaar) android.os.Process.killProcess(android.os.Process.myPid())
        }, 1500)
    }

    /**
     * De draad van deze dienst stoppen. Ook de open verbinding meteen dichtdoen: anders blijft de oude draad tot de
     * volgende hartslag (20 s) hangen en zet hij daarna "geen verbinding", terwijl de nieuwe dienst (na Opslaan en
     * opnieuw verbinden in Instellingen) al lang verbonden is.
     */
    private fun stopDraad() {
        stoppen = true
        generatie++
        wekker.wek()
        verbinding?.let { c -> Thread { try { c.disconnect() } catch (_: Exception) {} }.start() }
        verbinding = null
    }

    /** Deze draad is nog de huidige (niet gestopt, en geen nieuwere draad gestart). */
    private fun actief(gen: Long) = !stoppen && gen == generatie

    private fun lus(gen: Long) {
        var mislukt = 0
        var weg = 0L                                    // sinds wanneer er geen verbinding is (0 = verbonden)
        val wek = { wekker.wek() }
        Pi.bijWifi = wek
        while (actief(gen)) {
            var reden: String
            try {
                Chat.laad(this)
                if (!actief(gen)) break
                stuurTijd()
                mislukt = 0
                weg = 0L
                Chat.zetFout("")
                Chat.zetVerbonden(true)
                werkVastBij(T("Verbonden met {0} ({1})", Pi.naam(this), Pi.adres(this)))
                Pi.luister(this, { !actief(gen) }, { verbinding = it }) { soort, data -> if (actief(gen)) gebeurtenis(soort, data) }
                reden = T("{0} heeft de verbinding verbroken (herstart AX25Chat?)", Pi.naamHoofd(this))
            } catch (e: Exception) {
                reden = reden(e)
            }
            if (!actief(gen)) break                 // gestopt: de stand is nu van de nieuwe draad, niet aankomen
            Chat.zetVerbonden(false)
            mislukt++
            val nu = System.currentTimeMillis()
            if (weg == 0L || Chat.zichtbaar) weg = nu     // met de app op het scherm telt de tijd niet
            val stopNa = Pi.stopNa(this)
            if (stopNa > 0 && nu - weg >= stopNa * 60_000L) {
                android.os.Handler(Looper.getMainLooper()).post { if (actief(gen)) stopZonderVerbinding(stopNa) }
                break
            }
            val wacht = when {
                mislukt <= 5 -> 3
                nu - weg < 120_000L -> 10
                else -> 30
            }
            Chat.zetFout(T("{0}. Opnieuw proberen om {1}.", reden, SimpleDateFormat("HH:mm:ss", Taal.locale)
                .format(Date(System.currentTimeMillis() + wacht * 1000L))))
            werkVastBij(T("Geen verbinding met {0}: {1}", Pi.adres(this), reden))
            wekker.slaap(wacht * 1000L)
        }
        if (Pi.bijWifi === wek) Pi.bijWifi = null
    }

    /**
     * Tijd van de telefoon naar AX25Chat. Een Pi zonder internet (hotspot) heeft geen goede klok; hij zet zich
     * hiermee gelijk. Heeft de Pi internettijd, of is het een PC, dan doet AX25Chat er niets mee.
     */
    private fun stuurTijd() {
        try {
            Pi.stuur(this, "/api/tijd", JSONObject().put("ms", System.currentTimeMillis()).put("bron", "app"))
        } catch (_: Exception) {
            // oudere AX25Chat zonder /api/tijd, of even geen verbinding: niet erg
        }
    }

    /** Een foutmelding van Java in gewone woorden. */
    private fun reden(e: Exception): String = when (e) {
        is SocketTimeoutException -> T("{0} reageert niet op tijd", Pi.naamHoofd(this))
        is ConnectException -> if (Pi.wifi == null) T("Geen wifi. Ben je verbonden met de wifi van de Pi, of thuis met je eigen wifi?")
            else T("{0} weigert de verbinding op {1} (draait AX25Chat, klopt het adres? PC: staat 'Bereikbaar vanaf telefoon' aan?)",
                Pi.naamHoofd(this), Pi.adres(this))
        is NoRouteToHostException, is UnknownHostException ->
            T("Niets gevonden op {0}. Ben je verbonden met de wifi van de Pi, of zitten telefoon en PC op dezelfde wifi?", Pi.adres(this))
        is org.json.JSONException -> T("Onverwacht antwoord van {0} (is dit AX25Chat?)", Pi.adres(this))
        else -> T("Verbinding mislukt ({0})", e.message ?: e.javaClass.simpleName)
    }

    /** Wachten tot de volgende poging, of eerder als de wifi terugkomt. */
    private val wekker = object {
        private val slot = Object()
        private var gewekt = false
        fun slaap(ms: Long) = synchronized(slot) {
            if (!gewekt) try { slot.wait(ms) } catch (_: InterruptedException) {}
            gewekt = false
        }
        fun wek() = synchronized(slot) { gewekt = true; slot.notifyAll() }
    }

    private fun gebeurtenis(soort: String, data: org.json.JSONObject) {
        when (soort) {
            "bericht" -> {
                val b = Bericht.van(data)
                val nieuw = !Chat.berichten.containsKey(b.id)
                Chat.voegToe(b)
                if (nieuw && b.richting == "in" && Pi.meldingenAan(this) &&
                    !(Chat.zichtbaar && Chat.actief == b.gesprek)) {
                    meldBericht(b)
                }
            }
            "gewist" -> data.optJSONArray("ids")?.let { a -> Chat.haalWeg((0 until a.length()).map { a.getLong(it) }) }
            "gebeld" -> meldGebeld(data.optString("call"))
            "monitor" -> Chat.monitorRegel(data)
            "frequentie" -> Chat.zetFrequentie(Chat.standVan(data))
        }
    }

    // ------------------------------------------------------------ GPS van de telefoon

    private fun startGps() {
        if (gpsLuisteraar != null) return
        val lm = getSystemService(LocationManager::class.java)
        val l = object : LocationListener {
            override fun onLocationChanged(loc: Location) = nieuwePositie(loc)
            override fun onProviderDisabled(provider: String) { Chat.gpsStand = T("Locatie staat uit in Android") }
            override fun onProviderEnabled(provider: String) { Chat.gpsStand = T("Wacht op een GPS-positie…") }
            @Deprecated("Deprecated in Java")
            override fun onStatusChanged(provider: String?, status: Int, extras: Bundle?) {}
        }
        try {
            lm.requestLocationUpdates(LocationManager.GPS_PROVIDER, 5000L, 0f, l, Looper.getMainLooper())
            gpsLuisteraar = l
            Chat.gpsStand = if (lm.isProviderEnabled(LocationManager.GPS_PROVIDER)) T("Wacht op een GPS-positie…")
                else T("Locatie staat uit in Android")
        } catch (e: SecurityException) {
            Chat.gpsStand = T("Geen toestemming voor de locatie")
        } catch (e: IllegalArgumentException) {
            Chat.gpsStand = T("Deze telefoon heeft geen GPS")
        }
    }

    private fun stopGps() {
        val l = gpsLuisteraar ?: return
        getSystemService(LocationManager::class.java).removeUpdates(l)
        gpsLuisteraar = null
        Chat.gpsStand = ""
    }

    private fun nieuwePositie(loc: Location) {
        val nu = System.currentTimeMillis()
        if (nu - laatstVerstuurd < 10000) return
        laatstVerstuurd = nu
        val d = JSONObject().put("lat", loc.latitude).put("lon", loc.longitude)
        if (loc.hasSpeed()) d.put("kmh", loc.speed * 3.6)
        if (loc.hasBearing()) d.put("koers", loc.bearing.toDouble())
        Thread {
            Chat.gpsStand = try {
                val a = Pi.stuur(this, "/api/positie", d)
                if (a.has("fout")) T("{0} weigert de positie: {1}", Pi.naamHoofd(this), a.optString("fout"))
                else T("Positie naar {0} gestuurd ({1})", Pi.naam(this), String.format(java.util.Locale.ROOT, "%.5f, %.5f", loc.latitude, loc.longitude)) +
                    if (a.optString("bron") != "telefoon") T(". Let op: kies in AX25Chat bij het baken 'GPS van de telefoon'.") else ""
            } catch (_: Exception) {
                T("GPS werkt, maar geen verbinding met {0}", Pi.naam(this))
            }
        }.start()
    }

    private fun open(gesprek: String?): PendingIntent {
        val i = Intent(this, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP)
        if (gesprek != null) i.putExtra(MainActivity.GESPREK, gesprek)
        return PendingIntent.getActivity(this, gesprek?.hashCode() ?: 0, i,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
    }

    private fun vasteMelding(tekst: String): Notification =
        Notification.Builder(this, KANAAL_VAST)
            .setSmallIcon(R.drawable.ic_melding)
            .setContentTitle(T("AX25Chat luistert"))
            .setContentText(tekst)
            .setOngoing(true)
            .setContentIntent(open(null))
            .build()

    private fun werkVastBij(tekst: String) {
        if (stoppen) return                     // net gestopt: de vaste melding niet terugzetten
        getSystemService(NotificationManager::class.java).notify(VAST_ID, vasteMelding(tekst))
    }

    private fun meldBericht(b: Bericht) {
        val titel = if (b.aan == "CQ") T("CQ van {0}", b.van) else b.van
        val n = Notification.Builder(this, KANAAL_BERICHT)
            .setSmallIcon(R.drawable.ic_melding)
            .setContentTitle(titel)
            .setContentText(b.tekst)
            .setStyle(Notification.BigTextStyle().bigText(b.tekst))
            .setAutoCancel(true)
            .setContentIntent(open(b.gesprek))
            .build()
        getSystemService(NotificationManager::class.java).notify(volgendeId++, n)
    }

    /** Een ander station heeft verbinding met jou gemaakt (tabblad BBS). Leeg: niemand (meer), melding weg. */
    private fun meldGebeld(call: String) {
        val nm = getSystemService(NotificationManager::class.java)
        if (call.isEmpty()) { nm.cancel(GEBELD_ID); return }
        if (!Pi.meldingenAan(this)) return
        val i = Intent(this, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP).putExtra(MainActivity.TAB, "bbs")
        nm.notify(GEBELD_ID, Notification.Builder(this, KANAAL_BERICHT)
            .setSmallIcon(R.drawable.ic_melding)
            .setContentTitle(T("{0} heeft verbinding met je gemaakt", call))
            .setContentText(T("Tik om het tabblad BBS te openen"))
            .setAutoCancel(true)
            .setOnlyAlertOnce(true)                   // na een onderbreking komt dezelfde stand opnieuw binnen
            .setContentIntent(PendingIntent.getActivity(this, GEBELD_ID, i,
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE))
            .build())
    }

    companion object {
        /** Telt elke gestarte en gestopte draad: een oude draad die nog naloopt, ziet zo dat hij niet meer de huidige is. */
        @Volatile private var generatie = 0L
        const val STOP = "nl.ied.ax25chat.STOP"
        private const val VAST_ID = 1
        private const val GEBELD_ID = 2
        private const val KANAAL_VAST = "verbinding"
        private const val KANAAL_BERICHT = "berichten"

        fun kanalen(ctx: Context) {
            val nm = ctx.getSystemService(NotificationManager::class.java)
            nm.createNotificationChannel(NotificationChannel(KANAAL_VAST, T("Verbinding met AX25Chat"),
                NotificationManager.IMPORTANCE_MIN).apply { description = T("Vaste melding zolang AX25Chat luistert") })
            nm.createNotificationChannel(NotificationChannel(KANAAL_BERICHT, T("Berichten"),
                NotificationManager.IMPORTANCE_HIGH).apply { description = T("Nieuwe berichten aan jou en aan CQ") })
            nm.deleteNotificationChannel("gestopt")      // melding 'AX25Chat is gestopt' van app 0.12, bestaat niet meer
        }

        /** GPS aangezet in de app, en Android geeft toestemming? */
        fun gpsMag(ctx: Context) = Pi.gpsAan(ctx) &&
            ctx.checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED

        fun start(ctx: Context) {
            ctx.startForegroundService(Intent(ctx, LiveService::class.java))
        }

        fun stop(ctx: Context) {
            ctx.startService(Intent(ctx, LiveService::class.java).setAction(STOP))
        }
    }
}
