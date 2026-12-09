<?php
/**
 * De API voor AX25Chat (en later Noodnet), onder /wp-json/setprofielen/v1/:
 *
 *   GET  /alle       alle sets met hun USB-kenmerken en (bevestigde/goedgekeurde) profielen; met ETag
 *   GET  /profielen  profielen voor de USB-apparaten van de vrager, beste eerst
 *   GET  /sets       lijst merk/model (keuzelijst)
 *   POST /melding    "dit profiel werkte" of "werkte niet", na een test in AX25Chat
 *
 * Er wordt geen roepnaam, naam, e-mail of IP-adres opgeslagen. Het IP-adres wordt alleen gebruikt voor de
 * daglimiet, als hash met een zout dat elke dag anders is; die tabel wordt elke dag geleegd.
 */

if (!defined('ABSPATH')) {
    exit;
}

const SETPROFIELEN_NS = 'setprofielen/v1';

function setprofielen_rest_routes(): void
{
    register_rest_route(SETPROFIELEN_NS, '/alle', [
        'methods' => 'GET',
        'callback' => 'setprofielen_api_alle',
        'permission_callback' => '__return_true',
    ]);
    register_rest_route(SETPROFIELEN_NS, '/profielen', [
        'methods' => 'GET',
        'callback' => 'setprofielen_api_profielen',
        'permission_callback' => '__return_true',
    ]);
    register_rest_route(SETPROFIELEN_NS, '/sets', [
        'methods' => 'GET',
        'callback' => 'setprofielen_api_sets',
        'permission_callback' => '__return_true',
    ]);
    register_rest_route(SETPROFIELEN_NS, '/melding', [
        'methods' => 'POST',
        'callback' => 'setprofielen_api_melding',
        'permission_callback' => '__return_true',
    ]);
}

function setprofielen_fout(string $tekst, int $status = 400): WP_REST_Response
{
    return new WP_REST_Response(['ok' => false, 'fout' => $tekst], $status);
}

/** GET /alle. Stuurt AX25Chat If-None-Match met de vorige ETag mee en is er niets veranderd: 304 zonder inhoud. */
function setprofielen_api_alle(WP_REST_Request $req): WP_REST_Response
{
    $versie = (int) get_option('setprofielen_versie', 1);
    $etag = '"sp-' . $versie . '"';
    if (trim((string) $req->get_header('if_none_match')) === $etag) {
        $r = new WP_REST_Response(null, 304);
    } else {
        $r = new WP_REST_Response(setprofielen_alles());
    }
    $r->header('ETag', $etag);
    $r->header('Cache-Control', 'public, max-age=300');
    return $r;
}

/** De usb-parameter: herhaald (usb[]=...) of één tekst met | ertussen. */
function setprofielen_usb_param($x): array
{
    if (is_array($x)) {
        $lijst = $x;
    } else {
        $lijst = explode('|', (string) $x);
    }
    return array_slice(array_values(array_filter(array_map('strval', $lijst))), 0, 12);
}

/**
 * GET /profielen?usb=10c4:ea70 Silicon Labs CP2105|08bb:2901 USB Audio CODEC&platform=windows&hamlib=4.7.2
 *   &yaesu_id=0462&model=1037&ook_nieuw=1
 */
function setprofielen_api_profielen(WP_REST_Request $req): WP_REST_Response
{
    $usb = setprofielen_usb_param($req->get_param('usb'));
    $yaesu = preg_match('/^\d{4}$/', (string) $req->get_param('yaesu_id')) ? (string) $req->get_param('yaesu_id') : '';
    $model = (int) $req->get_param('model');
    $platform = strtolower((string) $req->get_param('platform'));
    $platform = in_array($platform, SETPROFIELEN_PLATFORMS, true) ? $platform : '';
    $hamlib = preg_match('/^\d{1,2}(\.\d{1,3}){0,2}/', (string) $req->get_param('hamlib'), $m) ? $m[0] : '';
    $statussen = $req->get_param('ook_nieuw') ? ['nieuw', 'bevestigd', 'goedgekeurd'] : SETPROFIELEN_ZICHTBAAR;
    if (!$usb && !$yaesu && !$model) {
        return setprofielen_fout('Geef usb, yaesu_id of model mee.');
    }
    $sets = setprofielen_zoek_sets($usb, $yaesu, $model);
    $uit = [];
    if ($sets) {
        $db = setprofielen_db();
        $ids = implode(',', array_map('intval', array_keys($sets)));
        $st = implode(',', array_fill(0, count($statussen), '%s'));
        $pf = setprofielen_platforms_voor($platform);
        $pfin = implode(',', array_fill(0, count($pf), '%s'));
        $rijen = $db->get_results($db->prepare(
            'SELECT * FROM ' . setprofielen_tabel('profielen') .
            " WHERE set_id IN ($ids) AND status IN ($st) AND platform IN ($pfin)",
            ...array_merge($statussen, $pf)
        ), ARRAY_A) ?: [];
        $rijen = array_filter($rijen, fn($r) => setprofielen_hamlib_ok($r['hamlib_min'], $hamlib));
        $setrijen = [];
        foreach ($db->get_results('SELECT * FROM ' . setprofielen_tabel('sets') . " WHERE id IN ($ids)", ARRAY_A) as $s) {
            $setrijen[(int) $s['id']] = setprofielen_set_uit($s);
        }
        foreach (setprofielen_orden(array_values($rijen), $platform) as $r) {
            $p = setprofielen_profiel_uit($r);
            $p['set'] = $setrijen[(int) $r['set_id']] ?? null;
            $p['gevonden_via'] = $sets[(int) $r['set_id']] ?? '';
            $uit[] = $p;
        }
        // Sets zonder (passend) profiel: wel de tips en kenmerken meegeven.
        $met = array_unique(array_map(fn($p) => $p['set']['id'] ?? 0, $uit));
        $zonder = array_values(array_filter($setrijen, fn($s) => !in_array($s['id'], $met, true)));
    }
    $r = new WP_REST_Response([
        'versie' => (int) get_option('setprofielen_versie', 1),
        'profielen' => $uit,
        'sets_zonder_profiel' => $zonder ?? [],
    ]);
    $r->header('Cache-Control', 'public, max-age=300');
    return $r;
}

/** GET /sets: voor een keuzelijst "mijn set". Alleen sets met een merk (automatisch gemaakte sets nog niet). */
function setprofielen_api_sets(): WP_REST_Response
{
    $db = setprofielen_db();
    $rijen = $db->get_results('SELECT * FROM ' . setprofielen_tabel('sets') . " WHERE merk <> '' ORDER BY merk, model",
        ARRAY_A) ?: [];
    $r = new WP_REST_Response(['versie' => (int) get_option('setprofielen_versie', 1),
        'sets' => array_map('setprofielen_set_uit', $rijen)]);
    $r->header('Cache-Control', 'public, max-age=300');
    return $r;
}

/** Daglimiet per IP-adres (als hash). Geeft true als het mag. */
function setprofielen_limiet_ok(): bool
{
    $db = setprofielen_db();
    $t = setprofielen_tabel('limiet');
    $dag = gmdate('Y-m-d');
    $ip = (string) ($_SERVER['REMOTE_ADDR'] ?? '');
    $hash = hash('sha256', $ip . '|' . wp_salt('nonce') . '|' . $dag);
    $db->query($db->prepare("DELETE FROM $t WHERE dag < %s", $dag));
    $db->query($db->prepare("INSERT INTO $t (ip, dag, aantal) VALUES (%s, %s, 1)
        ON DUPLICATE KEY UPDATE aantal = aantal + 1", $hash, $dag));
    $aantal = (int) $db->get_var($db->prepare("SELECT aantal FROM $t WHERE ip = %s AND dag = %s", $hash, $dag));
    return $aantal <= (int) get_option('setprofielen_limiet', 20);
}

/**
 * POST /melding, JSON:
 * {
 *   "installatie": "willekeurig nummer van deze AX25Chat (8-64 tekens)",
 *   "programma": "AX25Chat", "versie": "win-v0.31", "platform": "windows", "hamlib": "4.7.2",
 *   "usb": "10c4:ea70 Silicon Labs CP2105 Dual USB to UART Bridge Controller",   (de USB-chip van de CAT-poort)
 *   "yaesu_id": "0462",                                                            (mag leeg)
 *   "profiel": {"cat_model": 1037, "cat_baud": 38400, "cat_handshake": "", "ptt_methode": "CAT", "ptt_letter": "",
 *               "cat_mode": "PKTUSB", "modem": "300", "txdelay_ms": 300, "geluid": "USB Audio CODEC"},
 *   "uitkomst": "werkt"                                                             (of "mislukt")
 * }
 */
function setprofielen_api_melding(WP_REST_Request $req): WP_REST_Response
{
    $in = $req->get_json_params();
    if (!is_array($in)) {
        return setprofielen_fout('Stuur JSON.');
    }
    $inst = (string) ($in['installatie'] ?? '');
    if (!preg_match('/^[A-Za-z0-9\-]{8,64}$/', $inst)) {
        return setprofielen_fout('installatie ontbreekt of is ongeldig.');
    }
    $programma = (string) ($in['programma'] ?? '');
    if (!in_array($programma, SETPROFIELEN_PROGRAMMA, true)) {
        return setprofielen_fout('programma moet ' . implode(' of ', SETPROFIELEN_PROGRAMMA) . ' zijn.');
    }
    $uitkomst = (string) ($in['uitkomst'] ?? '');
    if (!in_array($uitkomst, ['werkt', 'mislukt'], true)) {
        return setprofielen_fout("uitkomst moet 'werkt' of 'mislukt' zijn.");
    }
    $platform = strtolower((string) ($in['platform'] ?? ''));
    if (!in_array($platform, ['pi', 'linux', 'windows'], true)) {
        return setprofielen_fout('platform moet pi, linux of windows zijn.');
    }
    $prof = is_array($in['profiel'] ?? null) ? $in['profiel'] : [];
    $prof['platform'] = $platform;                 // een melding geldt voor het eigen platform
    [$p, $fout] = setprofielen_controleer_profiel($prof);
    if (!$p) {
        return setprofielen_fout($fout);
    }
    $yaesu = preg_match('/^\d{4}$/', (string) ($in['yaesu_id'] ?? '')) ? (string) $in['yaesu_id'] : '';
    $usb = setprofielen_usb((string) ($in['usb'] ?? ''));
    $versie = setprofielen_schoon_tekst($in['versie'] ?? '', 30);
    $hamlib = preg_match('/^\d{1,2}(\.\d{1,3}){0,2}/', (string) ($in['hamlib'] ?? ''), $m) ? $m[0] : '';
    if (!setprofielen_limiet_ok()) {
        return setprofielen_fout('Te veel meldingen vandaag vanaf dit adres. Probeer het morgen opnieuw.', 429);
    }

    $db = setprofielen_db();
    $set_id = setprofielen_set_voor_melding($p['cat_model'], $yaesu);
    $sleutel = setprofielen_sleutel($set_id, $p);
    $tp = setprofielen_tabel('profielen');
    $profiel = $db->get_row($db->prepare("SELECT * FROM $tp WHERE sleutel = %s", $sleutel), ARRAY_A);
    if (!$profiel) {
        if ($uitkomst === 'mislukt') {
            // Een mislukte proef met een combinatie die nergens in staat: niets om bij te tellen.
            return new WP_REST_Response(['ok' => true, 'uitleg' => 'Dank je. Dit profiel stond nog niet in de lijst.']);
        }
        $db->insert($tp, array_merge($p, [
            'set_id' => $set_id, 'sleutel' => $sleutel, 'status' => 'nieuw', 'bron' => 'melding',
            'aangemaakt' => setprofielen_nu(), 'bijgewerkt' => setprofielen_nu(),
        ]));
        $profiel = $db->get_row($db->prepare("SELECT * FROM $tp WHERE sleutel = %s", $sleutel), ARRAY_A);
        if (!$profiel) {
            return setprofielen_fout('Opslaan lukte niet.', 500);
        }
    }
    $pid = (int) $profiel['id'];
    $tm = setprofielen_tabel('meldingen');
    $hash = hash('sha256', $inst . '|' . wp_salt('auth'));
    // Eén stem per installatie per profiel; een nieuwe melding vervangt de vorige (bijv. eerst mislukt, nu werkt).
    $db->query($db->prepare("INSERT INTO $tm (profiel_id, installatie, programma, versie, platform, hamlib, usb, yaesu_id,
        uitkomst, datum) VALUES (%d, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE uitkomst = VALUES(uitkomst), versie = VALUES(versie), hamlib = VALUES(hamlib),
        usb = VALUES(usb), datum = VALUES(datum)",
        $pid, $hash, $programma, $versie, $platform, $hamlib, $usb ? trim($usb[0] . ' ' . $usb[1]) : '', $yaesu,
        $uitkomst, setprofielen_nu()));
    $status = setprofielen_tel_opnieuw($pid);
    if (in_array($status, SETPROFIELEN_ZICHTBAAR, true) && $usb) {
        setprofielen_koppel_usb($set_id, $usb);
    }
    return new WP_REST_Response([
        'ok' => true,
        'profiel_id' => $pid,
        'status' => $status,
        'uitleg' => $status === 'nieuw'
            ? 'Dank je. Het profiel wordt gedeeld zodra nog een station het bevestigt of de beheerder het goedkeurt.'
            : 'Dank je. Je melding telt mee.',
    ]);
}

/** Het set-nummer voor een melding: via het Yaesu-ID, anders het Hamlib-model; onbekend -> nieuwe set zonder merk. */
function setprofielen_set_voor_melding(int $model, string $yaesu): int
{
    $db = setprofielen_db();
    $ts = setprofielen_tabel('sets');
    if ($yaesu !== '') {
        $id = (int) $db->get_var($db->prepare("SELECT id FROM $ts WHERE FIND_IN_SET(%s, yaesu_id) LIMIT 1", $yaesu));
        if ($id) {
            return $id;
        }
    }
    $id = (int) $db->get_var($db->prepare("SELECT id FROM $ts WHERE hamlib_model = %d ORDER BY id LIMIT 1", $model));
    if ($id) {
        return $id;
    }
    // Nog onbekend: de beheerder geeft hem later een merk en naam (tot dan niet in /sets).
    $db->insert($ts, ['merk' => '', 'model' => "Hamlib-model $model", 'hamlib_model' => $model,
        'yaesu_id' => $yaesu, 'tips' => '', 'bijgewerkt' => setprofielen_nu()]);
    return (int) $db->insert_id;
}

/** werkt/mislukt opnieuw tellen; 'nieuw' wordt 'bevestigd' bij genoeg verschillende installaties. Geeft de status. */
function setprofielen_tel_opnieuw(int $pid): string
{
    $db = setprofielen_db();
    $tm = setprofielen_tabel('meldingen');
    $tp = setprofielen_tabel('profielen');
    $werkt = (int) $db->get_var($db->prepare("SELECT COUNT(*) FROM $tm WHERE profiel_id = %d AND uitkomst = 'werkt'", $pid));
    $mislukt = (int) $db->get_var($db->prepare("SELECT COUNT(*) FROM $tm WHERE profiel_id = %d AND uitkomst = 'mislukt'", $pid));
    $status = (string) $db->get_var($db->prepare("SELECT status FROM $tp WHERE id = %d", $pid));
    $oud = $status;
    if ($status === 'nieuw' && $werkt >= max(1, (int) get_option('setprofielen_drempel', 2))) {
        $status = 'bevestigd';
    }
    $db->update($tp, ['werkt' => $werkt, 'mislukt' => $mislukt, 'status' => $status, 'bijgewerkt' => setprofielen_nu()],
        ['id' => $pid]);
    if (in_array($status, SETPROFIELEN_ZICHTBAAR, true) || $oud !== $status) {
        setprofielen_versie_omhoog();
    }
    return $status;
}

/**
 * Het USB-kenmerk van de CAT-poort aan de set koppelen (alleen bij een bevestigd profiel). Staat de modelnaam
 * van de set in de apparaatnaam (Icom: 'IC-705'), dan wordt die naam erbij bewaard, zodat 10c4:ea60 niet op
 * elke Icom past.
 */
function setprofielen_koppel_usb(int $set_id, array $usb): void
{
    [$vp, $naam] = $usb;
    $db = setprofielen_db();
    $tu = setprofielen_tabel('usb');
    $model = strtolower((string) $db->get_var($db->prepare('SELECT model FROM ' . setprofielen_tabel('sets') .
        ' WHERE id = %d', $set_id)));
    $kern = strtok($model, ' /') ?: '';
    $sleutelnaam = ($kern !== '' && (str_contains($naam, $kern) || str_contains(str_replace('-', '', $naam),
        str_replace('-', '', $kern)))) ? strtoupper($kern) : '';
    $bestaat = (int) $db->get_var($db->prepare("SELECT COUNT(*) FROM $tu WHERE set_id = %d AND vid_pid = %s", $set_id, $vp));
    if (!$bestaat) {
        $db->insert($tu, ['set_id' => $set_id, 'vid_pid' => $vp, 'naam' => $sleutelnaam]);
        setprofielen_versie_omhoog();
    }
}
