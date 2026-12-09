<?php
/**
 * Beheerpagina in wp-admin: menu "Setprofielen".
 * Tabbladen: Profielen, Sets, Meldingen, Importeren/exporteren, Instellingen.
 */

if (!defined('ABSPATH')) {
    exit;
}

const SETPROFIELEN_PAGINA = 'setprofielen';

function setprofielen_menu(): void
{
    $nieuw = (int) setprofielen_db()->get_var('SELECT COUNT(*) FROM ' . setprofielen_tabel('profielen') .
        " WHERE status = 'nieuw'");
    $bolletje = $nieuw ? ' <span class="awaiting-mod">' . $nieuw . '</span>' : '';
    add_menu_page('Setprofielen', 'Setprofielen' . $bolletje, 'manage_options', SETPROFIELEN_PAGINA,
        'setprofielen_pagina', 'dashicons-database', 81);
}

function setprofielen_url(array $args = []): string
{
    return add_query_arg(array_merge(['page' => SETPROFIELEN_PAGINA], $args), admin_url('admin.php'));
}

function setprofielen_actie_url(string $actie, array $args = []): string
{
    return wp_nonce_url(setprofielen_url(array_merge(['sp_actie' => $actie], $args)), 'setprofielen_' . $actie);
}

function setprofielen_terug(array $args, string $melding): void
{
    wp_safe_redirect(setprofielen_url(array_merge($args, ['sp_melding' => rawurlencode($melding)])));
    exit;
}

/** Alle acties (knoppen en formulieren) komen hier langs, vóór de pagina getoond wordt. */
function setprofielen_beheer_acties(): void
{
    if (($_GET['page'] ?? '') !== SETPROFIELEN_PAGINA) {
        return;
    }
    $actie = sanitize_key($_REQUEST['sp_actie'] ?? '');
    if ($actie === '') {
        return;
    }
    if (!current_user_can('manage_options')) {
        wp_die('Geen toegang.');
    }
    check_admin_referer('setprofielen_' . $actie);
    $db = setprofielen_db();
    $tp = setprofielen_tabel('profielen');
    $ts = setprofielen_tabel('sets');
    $id = (int) ($_REQUEST['id'] ?? 0);
    $tab = sanitize_key($_REQUEST['tab'] ?? 'profielen');

    switch ($actie) {
        case 'status':
            $status = sanitize_key($_GET['status'] ?? '');
            if (in_array($status, SETPROFIELEN_STATUS, true)) {
                $db->update($tp, ['status' => $status, 'bijgewerkt' => setprofielen_nu()], ['id' => $id]);
                setprofielen_versie_omhoog();
            }
            setprofielen_terug(['tab' => 'profielen'], "Profiel $id: $status.");
        case 'profiel_weg':
            $db->delete($tp, ['id' => $id]);
            $db->delete(setprofielen_tabel('meldingen'), ['profiel_id' => $id]);
            setprofielen_versie_omhoog();
            setprofielen_terug(['tab' => 'profielen'], "Profiel $id verwijderd.");
        case 'profiel_opslaan':
            $in = wp_unslash($_POST);
            [$p, $fout] = setprofielen_controleer_profiel($in);
            if (!$p) {
                setprofielen_terug(['tab' => 'profielen', 'bewerk' => $id ?: 'nieuw'], 'Niet opgeslagen: ' . $fout);
            }
            $set_id = (int) ($in['set_id'] ?? 0);
            $status = in_array($in['status'] ?? '', SETPROFIELEN_STATUS, true) ? $in['status'] : 'goedgekeurd';
            $rij = array_merge($p, ['set_id' => $set_id, 'sleutel' => setprofielen_sleutel($set_id, $p),
                'status' => $status, 'notitie' => sanitize_text_field($in['notitie'] ?? ''),
                'bijgewerkt' => setprofielen_nu()]);
            $dubbel = (int) $db->get_var($db->prepare("SELECT id FROM $tp WHERE sleutel = %s AND id <> %d",
                $rij['sleutel'], $id));
            if ($dubbel) {
                setprofielen_terug(['tab' => 'profielen', 'bewerk' => $id ?: 'nieuw'],
                    "Niet opgeslagen: precies dit profiel bestaat al (nummer $dubbel).");
            }
            if ($id) {
                $db->update($tp, $rij, ['id' => $id]);
            } else {
                $db->insert($tp, array_merge($rij, ['bron' => 'beheer', 'aangemaakt' => setprofielen_nu()]));
                $id = (int) $db->insert_id;
            }
            setprofielen_versie_omhoog();
            setprofielen_terug(['tab' => 'profielen'], "Profiel $id opgeslagen.");
        case 'set_opslaan':
            $in = wp_unslash($_POST);
            $rij = [
                'merk' => sanitize_text_field($in['merk'] ?? ''),
                'model' => sanitize_text_field($in['model'] ?? ''),
                'hamlib_model' => (int) ($in['hamlib_model'] ?? 0),
                'yaesu_id' => implode(',', array_filter(array_map('trim', explode(',', (string) ($in['yaesu_id'] ?? ''))),
                    fn($x) => (bool) preg_match('/^\d{4}$/', $x))),
                'alleen_hf' => empty($in['alleen_hf']) ? 0 : 1,
                'geen_hf' => empty($in['geen_hf']) ? 0 : 1,
                'tips' => sanitize_textarea_field($in['tips'] ?? ''),
                'bijgewerkt' => setprofielen_nu(),
            ];
            if ($rij['model'] === '') {
                setprofielen_terug(['tab' => 'sets', 'bewerk' => $id ?: 'nieuw'], 'Niet opgeslagen: vul het model in.');
            }
            if ($id) {
                $db->update($ts, $rij, ['id' => $id]);
            } else {
                $db->insert($ts, $rij);
                $id = (int) $db->insert_id;
            }
            $tu = setprofielen_tabel('usb');
            $db->delete($tu, ['set_id' => $id]);
            foreach (preg_split('/\R/', (string) ($in['usb'] ?? '')) as $regel) {
                if (preg_match('/^\s*([0-9a-f]{4}:[0-9a-f]{4})\s*(.*)$/i', $regel, $m)) {
                    $db->insert($tu, ['set_id' => $id, 'vid_pid' => strtolower($m[1]),
                        'naam' => sanitize_text_field(mb_substr($m[2], 0, 60))]);
                }
            }
            setprofielen_versie_omhoog();
            setprofielen_terug(['tab' => 'sets'], "Set {$rij['merk']} {$rij['model']} opgeslagen.");
        case 'set_weg':
            $aantal = (int) $db->get_var($db->prepare("SELECT COUNT(*) FROM $tp WHERE set_id = %d", $id));
            if ($aantal) {
                setprofielen_terug(['tab' => 'sets'], "Niet verwijderd: deze set heeft nog $aantal profiel(en).");
            }
            $db->delete($ts, ['id' => $id]);
            $db->delete(setprofielen_tabel('usb'), ['set_id' => $id]);
            setprofielen_versie_omhoog();
            setprofielen_terug(['tab' => 'sets'], "Set $id verwijderd.");
        case 'exporteer':
            nocache_headers();
            header('Content-Type: application/json; charset=utf-8');
            header('Content-Disposition: attachment; filename="setprofielen-' . gmdate('Y-m-d') . '.json"');
            echo wp_json_encode(setprofielen_alles(['nieuw', 'bevestigd', 'goedgekeurd']),
                JSON_PRETTY_PRINT | JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
            exit;
        case 'importeer':
            [$sets, $profielen, $fouten] = setprofielen_importeer((string) wp_unslash($_POST['json'] ?? ''));
            $tekst = "Geïmporteerd: $sets nieuwe set(s), $profielen nieuwe profiel(en).";
            if ($fouten) {
                $tekst .= ' Overgeslagen: ' . implode(' · ', array_slice($fouten, 0, 5));
            }
            setprofielen_terug(['tab' => 'import'], $tekst);
        case 'instellingen':
            update_option('setprofielen_drempel', max(1, min(10, (int) ($_POST['drempel'] ?? 2))));
            update_option('setprofielen_limiet', max(1, min(1000, (int) ($_POST['limiet'] ?? 20))));
            setprofielen_terug(['tab' => 'instellingen'], 'Instellingen opgeslagen.');
    }
}

/**
 * Importeren: hetzelfde formaat als /alle en de export ({"sets": [{merk, model, hamlib_model, ..., profielen: [...]}]}),
 * of één set zo'n object. Sets worden herkend aan hun Hamlib-model; bestaande profielen worden overgeslagen.
 * Een profiel zonder status wordt 'goedgekeurd' (de beheerder importeert het zelf).
 */
function setprofielen_importeer(string $json): array
{
    $data = json_decode($json, true);
    if (!is_array($data)) {
        return [0, 0, ['geen geldige JSON']];
    }
    $lijst = isset($data['sets']) ? $data['sets'] : (isset($data['model']) ? [$data] : $data);
    $db = setprofielen_db();
    $ts = setprofielen_tabel('sets');
    $tp = setprofielen_tabel('profielen');
    $nieuwe_sets = $nieuwe_prof = 0;
    $fouten = [];
    foreach ((array) $lijst as $s) {
        if (!is_array($s) || empty($s['model'])) {
            $fouten[] = 'set zonder model';
            continue;
        }
        $hamlib = (int) ($s['hamlib_model'] ?? 0);
        $set_id = $hamlib ? (int) $db->get_var($db->prepare("SELECT id FROM $ts WHERE hamlib_model = %d ORDER BY id LIMIT 1",
            $hamlib)) : 0;
        if (!$set_id) {
            $yid = is_array($s['yaesu_id'] ?? null) ? implode(',', $s['yaesu_id']) : (string) ($s['yaesu_id'] ?? '');
            $db->insert($ts, [
                'merk' => sanitize_text_field($s['merk'] ?? ''), 'model' => sanitize_text_field($s['model']),
                'hamlib_model' => $hamlib, 'yaesu_id' => preg_replace('/[^\d,]/', '', $yid),
                'alleen_hf' => empty($s['alleen_hf']) ? 0 : 1, 'geen_hf' => empty($s['geen_hf']) ? 0 : 1,
                'tips' => sanitize_textarea_field($s['tips'] ?? ''), 'bijgewerkt' => setprofielen_nu(),
            ]);
            $set_id = (int) $db->insert_id;
            $nieuwe_sets++;
            foreach ((array) ($s['usb'] ?? []) as $u) {
                if (is_array($u) && preg_match('/^[0-9a-f]{4}:[0-9a-f]{4}$/i', (string) ($u['vid_pid'] ?? ''))) {
                    $db->insert(setprofielen_tabel('usb'), ['set_id' => $set_id, 'vid_pid' => strtolower($u['vid_pid']),
                        'naam' => sanitize_text_field($u['naam'] ?? '')]);
                }
            }
        }
        foreach ((array) ($s['profielen'] ?? []) as $in) {
            [$p, $fout] = is_array($in) ? setprofielen_controleer_profiel($in) : [null, 'geen profiel'];
            if (!$p) {
                $fouten[] = "{$s['model']}: $fout";
                continue;
            }
            $sleutel = setprofielen_sleutel($set_id, $p);
            if ($db->get_var($db->prepare("SELECT id FROM $tp WHERE sleutel = %s", $sleutel))) {
                continue;
            }
            $status = in_array($in['status'] ?? '', SETPROFIELEN_STATUS, true) ? $in['status'] : 'goedgekeurd';
            $db->insert($tp, array_merge($p, ['set_id' => $set_id, 'sleutel' => $sleutel, 'status' => $status,
                'bron' => 'beheer', 'notitie' => sanitize_text_field($in['notitie'] ?? ''),
                'aangemaakt' => setprofielen_nu(), 'bijgewerkt' => setprofielen_nu()]));
            $nieuwe_prof++;
        }
    }
    if ($nieuwe_sets || $nieuwe_prof) {
        setprofielen_versie_omhoog();
    }
    return [$nieuwe_sets, $nieuwe_prof, $fouten];
}

function setprofielen_pagina(): void
{
    if (!current_user_can('manage_options')) {
        return;
    }
    $tab = sanitize_key($_GET['tab'] ?? 'profielen');
    $tabs = ['profielen' => 'Profielen', 'sets' => 'Sets', 'meldingen' => 'Meldingen',
        'import' => 'Importeren / exporteren', 'instellingen' => 'Instellingen'];
    echo '<div class="wrap"><h1>Setprofielen</h1>';
    echo '<p>Werkende instellingen per transceiver voor <em>Zoek mijn set</em> in AX25Chat. Versie van de lijst: <strong>'
        . (int) get_option('setprofielen_versie', 1) . '</strong>.</p>';
    if (!empty($_GET['sp_melding'])) {
        echo '<div class="notice notice-info is-dismissible"><p>' . esc_html(wp_unslash(rawurldecode($_GET['sp_melding'])))
            . '</p></div>';
    }
    echo '<nav class="nav-tab-wrapper">';
    foreach ($tabs as $k => $naam) {
        printf('<a class="nav-tab%s" href="%s">%s</a>', $k === $tab ? ' nav-tab-active' : '',
            esc_url(setprofielen_url(['tab' => $k])), esc_html($naam));
    }
    echo '</nav><div style="margin-top:1em">';
    match ($tab) {
        'sets' => setprofielen_tab_sets(),
        'meldingen' => setprofielen_tab_meldingen(),
        'import' => setprofielen_tab_import(),
        'instellingen' => setprofielen_tab_instellingen(),
        default => setprofielen_tab_profielen(),
    };
    echo '</div></div>';
}

function setprofielen_setnamen(): array
{
    $uit = [];
    foreach (setprofielen_db()->get_results('SELECT id, merk, model, hamlib_model FROM ' . setprofielen_tabel('sets') .
        ' ORDER BY merk, model', ARRAY_A) ?: [] as $s) {
        $uit[(int) $s['id']] = trim(($s['merk'] ?: '(nog geen merk)') . ' ' . $s['model']);
    }
    return $uit;
}

function setprofielen_tab_profielen(): void
{
    $db = setprofielen_db();
    $bewerk = $_GET['bewerk'] ?? '';
    if ($bewerk !== '') {
        setprofielen_form_profiel($bewerk === 'nieuw' ? 0 : (int) $bewerk);
        return;
    }
    $filter = sanitize_key($_GET['status'] ?? '');
    $waar = in_array($filter, SETPROFIELEN_STATUS, true) ? $db->prepare('WHERE p.status = %s', $filter)
        : "WHERE p.status <> 'afgekeurd'";
    $rijen = $db->get_results('SELECT p.* FROM ' . setprofielen_tabel('profielen') . " p $waar
        ORDER BY FIELD(p.status, 'nieuw', 'bevestigd', 'goedgekeurd', 'afgekeurd'), p.set_id, p.id", ARRAY_A) ?: [];
    $namen = setprofielen_setnamen();
    echo '<p><a class="button button-primary" href="' . esc_url(setprofielen_url(['bewerk' => 'nieuw'])) . '">Profiel toevoegen</a> ';
    echo 'Toon: ';
    foreach (['' => 'alles behalve afgekeurd'] + array_combine(SETPROFIELEN_STATUS, SETPROFIELEN_STATUS) as $k => $naam) {
        printf('<a href="%s"%s>%s</a> &nbsp;', esc_url(setprofielen_url(['status' => $k])),
            $k === $filter ? ' style="font-weight:bold"' : '', esc_html($naam));
    }
    echo '</p><p class="description">AX25Chat krijgt alleen <strong>bevestigd</strong> en <strong>goedgekeurd</strong>. '
        . 'Een nieuw profiel wordt vanzelf bevestigd na ' . (int) get_option('setprofielen_drempel', 2)
        . ' geslaagde meldingen van verschillende installaties.</p>';
    echo '<table class="widefat striped"><thead><tr><th>#</th><th>Set</th><th>Platform</th><th>Hamlib-model</th><th>Baud</th>'
        . '<th>Handshake</th><th>PTT</th><th>Mode / modem</th><th>Geluid</th><th>Hamlib vanaf</th><th>Status</th>'
        . '<th>Werkt / mislukt</th><th>Notitie</th><th></th></tr></thead><tbody>';
    if (!$rijen) {
        echo '<tr><td colspan="14">Geen profielen.</td></tr>';
    }
    foreach ($rijen as $r) {
        $twijfel = (int) $r['mislukt'] >= 3 && (int) $r['mislukt'] > (int) $r['werkt'];
        $knoppen = [];
        foreach (['goedgekeurd' => 'Goedkeuren', 'afgekeurd' => 'Afkeuren'] as $st => $label) {
            if ($r['status'] !== $st) {
                $knoppen[] = sprintf('<a href="%s">%s</a>', esc_url(setprofielen_actie_url('status',
                    ['id' => $r['id'], 'status' => $st])), $label);
            }
        }
        $knoppen[] = sprintf('<a href="%s">Bewerken</a>', esc_url(setprofielen_url(['bewerk' => $r['id']])));
        $knoppen[] = sprintf('<a href="%s" onclick="return confirm(\'Profiel %d verwijderen?\')" style="color:#b32d2e">Verwijderen</a>',
            esc_url(setprofielen_actie_url('profiel_weg', ['id' => $r['id']])), (int) $r['id']);
        printf('<tr%s><td>%d</td><td>%s</td><td>%s</td><td>%d</td><td>%d</td><td>%s</td><td>%s</td><td>%s</td>'
            . '<td>%s</td><td>%s</td><td><strong>%s</strong>%s</td><td>%d / %d</td><td>%s</td><td>%s</td></tr>',
            $twijfel ? ' style="background:#fcf0f1"' : '', (int) $r['id'], esc_html($namen[(int) $r['set_id']] ?? '?'),
            esc_html($r['platform']), (int) $r['cat_model'], (int) $r['cat_baud'],
            esc_html($r['cat_handshake'] ?: 'standaard'), esc_html($r['ptt_methode'] . ($r['ptt_letter'] ? ' poort ' . $r['ptt_letter'] : '')),
            esc_html(trim(($r['cat_mode'] ?: 'auto') . ' / ' . ($r['modem'] ?: 'auto'))), esc_html($r['geluid']),
            esc_html($r['hamlib_min']), esc_html($r['status']), $twijfel ? '<br><em>vaak mislukt</em>' : '',
            (int) $r['werkt'], (int) $r['mislukt'], esc_html($r['notitie'] . ($r['bron'] !== 'beheer' ? " ({$r['bron']})" : '')),
            implode(' · ', $knoppen));
    }
    echo '</tbody></table>';
}

function setprofielen_select(string $naam, array $keuzes, $huidig): string
{
    $h = '<select name="' . esc_attr($naam) . '">';
    foreach ($keuzes as $k => $v) {
        $h .= sprintf('<option value="%s"%s>%s</option>', esc_attr((string) $k), selected((string) $k, (string) $huidig, false),
            esc_html((string) $v));
    }
    return $h . '</select>';
}

function setprofielen_form_profiel(int $id): void
{
    $db = setprofielen_db();
    $r = $id ? $db->get_row($db->prepare('SELECT * FROM ' . setprofielen_tabel('profielen') . ' WHERE id = %d', $id), ARRAY_A) : null;
    $r = $r ?: ['set_id' => 0, 'platform' => 'alle', 'cat_model' => '', 'cat_baud' => 38400, 'cat_handshake' => '',
        'ptt_methode' => 'CAT', 'ptt_letter' => '', 'cat_mode' => '', 'modem' => '', 'txdelay_ms' => 0, 'geluid' => '',
        'hamlib_min' => '', 'status' => 'goedgekeurd', 'notitie' => ''];
    $tw = fn(array $l) => array_combine($l, array_map(fn($x) => $x === '' ? '(automatisch)' : $x, $l));
    echo '<h2>' . ($id ? "Profiel $id bewerken" : 'Profiel toevoegen') . '</h2>';
    echo '<form method="post" action="' . esc_url(setprofielen_url()) . '">';
    wp_nonce_field('setprofielen_profiel_opslaan');
    echo '<input type="hidden" name="sp_actie" value="profiel_opslaan"><input type="hidden" name="id" value="' . $id . '">';
    echo '<table class="form-table">';
    $regels = [
        ['Set', setprofielen_select('set_id', setprofielen_setnamen(), $r['set_id'])],
        ['Platform', setprofielen_select('platform', array_combine(SETPROFIELEN_PLATFORMS, SETPROFIELEN_PLATFORMS), $r['platform'])
            . ' <span class="description">linux geldt ook voor de Pi</span>'],
        ['Hamlib-model', '<input name="cat_model" type="number" required value="' . esc_attr($r['cat_model']) . '">'
            . ' <span class="description">het nummer uit <code>rigctl -l</code>, bijv. 1035</span>'],
        ['CAT-snelheid', setprofielen_select('cat_baud', array_combine(SETPROFIELEN_BAUD, SETPROFIELEN_BAUD), $r['cat_baud'])],
        ['Handshake', setprofielen_select('cat_handshake', ['' => 'Standaard van het model', 'geen' => 'Geen handshake, RTS aan'],
            $r['cat_handshake'])],
        ['PTT', setprofielen_select('ptt_methode', array_combine(SETPROFIELEN_PTT, SETPROFIELEN_PTT), $r['ptt_methode'])
            . ' poort ' . setprofielen_select('ptt_letter', ['' => '-', 'A' => 'A', 'B' => 'B'], $r['ptt_letter'])
            . ' <span class="description">poort alleen bij RTS/DTR op een set met twee USB-poorten</span>'],
        ['Mode', setprofielen_select('cat_mode', $tw(SETPROFIELEN_MODE), $r['cat_mode'])],
        ['Modem (baud)', setprofielen_select('modem', $tw(SETPROFIELEN_MODEM), $r['modem'])],
        ['TXDELAY (ms)', '<input name="txdelay_ms" type="number" min="0" max="2000" value="' . esc_attr($r['txdelay_ms']) . '">'
            . ' <span class="description">0 = standaard van AX25Chat</span>'],
        ['Geluidskaart', '<input name="geluid" class="regular-text" value="' . esc_attr($r['geluid']) . '">'
            . ' <span class="description">een stukje van de naam, bijv. USB Audio CODEC</span>'],
        ['Hamlib vanaf', '<input name="hamlib_min" value="' . esc_attr($r['hamlib_min']) . '" placeholder="bijv. 4.7">'],
        ['Status', setprofielen_select('status', array_combine(SETPROFIELEN_STATUS, SETPROFIELEN_STATUS), $r['status'])],
        ['Notitie', '<input name="notitie" class="large-text" value="' . esc_attr($r['notitie']) . '">'
            . '<p class="description">Voor jezelf en in de API, bijv. wie het getest heeft. Geen roepnamen van anderen zonder hun ok.</p>'],
    ];
    foreach ($regels as [$label, $veld]) {
        echo "<tr><th>$label</th><td>$veld</td></tr>";
    }
    echo '</table>';
    submit_button('Opslaan');
    echo '<a href="' . esc_url(setprofielen_url()) . '">Terug</a></form>';
}

function setprofielen_tab_sets(): void
{
    $db = setprofielen_db();
    $bewerk = $_GET['bewerk'] ?? '';
    if ($bewerk !== '') {
        setprofielen_form_set($bewerk === 'nieuw' ? 0 : (int) $bewerk);
        return;
    }
    $sets = $db->get_results('SELECT s.*, (SELECT COUNT(*) FROM ' . setprofielen_tabel('profielen') . ' p WHERE p.set_id = s.id) AS n
        FROM ' . setprofielen_tabel('sets') . " s ORDER BY s.merk = '', s.merk, s.model", ARRAY_A) ?: [];
    $usb = $db->get_results('SELECT * FROM ' . setprofielen_tabel('usb'), ARRAY_A) ?: [];
    echo '<p><a class="button button-primary" href="' . esc_url(setprofielen_url(['tab' => 'sets', 'bewerk' => 'nieuw']))
        . '">Set toevoegen</a></p>';
    echo '<p class="description">Een set zonder merk is automatisch gemaakt uit een melding met een onbekend Hamlib-model: '
        . 'geef hem een merk en naam.</p>';
    echo '<table class="widefat striped"><thead><tr><th>Merk</th><th>Model</th><th>Hamlib</th><th>Yaesu-ID</th><th>Banden</th>'
        . '<th>USB</th><th>Tips</th><th>Profielen</th><th></th></tr></thead><tbody>';
    foreach ($sets as $s) {
        $u = array_map(fn($x) => trim($x['vid_pid'] . ' ' . $x['naam']), array_filter($usb, fn($x) => (int) $x['set_id'] === (int) $s['id']));
        $banden = $s['alleen_hf'] ? 'alleen HF/6 m' : ($s['geen_hf'] ? 'geen HF' : 'alle');
        printf('<tr><td>%s</td><td>%s</td><td>%d</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%d</td>'
            . '<td><a href="%s">Bewerken</a>%s</td></tr>',
            esc_html($s['merk'] ?: '—'), esc_html($s['model']), (int) $s['hamlib_model'], esc_html($s['yaesu_id']),
            $banden, esc_html(implode(', ', $u)), $s['tips'] !== '' ? 'ja' : '', (int) $s['n'],
            esc_url(setprofielen_url(['tab' => 'sets', 'bewerk' => $s['id']])),
            (int) $s['n'] ? '' : sprintf(' · <a href="%s" onclick="return confirm(\'Set verwijderen?\')" style="color:#b32d2e">Verwijderen</a>',
                esc_url(setprofielen_actie_url('set_weg', ['id' => $s['id']]))));
    }
    echo '</tbody></table>';
}

function setprofielen_form_set(int $id): void
{
    $db = setprofielen_db();
    $s = $id ? $db->get_row($db->prepare('SELECT * FROM ' . setprofielen_tabel('sets') . ' WHERE id = %d', $id), ARRAY_A) : null;
    $s = $s ?: ['merk' => '', 'model' => '', 'hamlib_model' => '', 'yaesu_id' => '', 'alleen_hf' => 0, 'geen_hf' => 0, 'tips' => ''];
    $usb = $id ? $db->get_results($db->prepare('SELECT * FROM ' . setprofielen_tabel('usb') . ' WHERE set_id = %d', $id), ARRAY_A) : [];
    echo '<h2>' . ($id ? 'Set bewerken' : 'Set toevoegen') . '</h2>';
    echo '<form method="post" action="' . esc_url(setprofielen_url(['tab' => 'sets'])) . '">';
    wp_nonce_field('setprofielen_set_opslaan');
    echo '<input type="hidden" name="sp_actie" value="set_opslaan"><input type="hidden" name="id" value="' . $id . '">';
    echo '<table class="form-table">';
    $regels = [
        ['Merk', '<input name="merk" value="' . esc_attr($s['merk']) . '">'],
        ['Model', '<input name="model" required value="' . esc_attr($s['model']) . '">'],
        ['Hamlib-model', '<input name="hamlib_model" type="number" value="' . esc_attr($s['hamlib_model']) . '">'],
        ['Yaesu-ID', '<input name="yaesu_id" value="' . esc_attr($s['yaesu_id']) . '" placeholder="bijv. 0570,0670">'
            . ' <span class="description">antwoord op de CAT-opdracht ID; (meerdere met komma)</span>'],
        ['Banden', '<label><input type="checkbox" name="alleen_hf" value="1"' . checked($s['alleen_hf'], 1, false)
            . '> alleen HF en 6 m (geen 2 m)</label><br><label><input type="checkbox" name="geen_hf" value="1"'
            . checked($s['geen_hf'], 1, false) . '> geen HF (alleen 2 m / 70 cm)</label>'],
        ['USB-kenmerken', '<textarea name="usb" rows="3" class="large-text code">' . esc_textarea(implode("\n",
            array_map(fn($u) => trim($u['vid_pid'] . ' ' . $u['naam']), $usb))) . '</textarea>'
            . '<p class="description">Eén per regel: VID:PID en eventueel een stukje van de naam dat in de USB-naam moet staan. '
            . 'Bijv. <code>10c4:ea60 IC-9700</code> (Icom) of <code>10c4:ea70</code> (CP2105 van Yaesu, past op elke set ermee).</p>'],
        ['Tips', '<textarea name="tips" rows="6" class="large-text">' . esc_textarea($s['tips']) . '</textarea>'
            . '<p class="description">Menu-instellingen op de set. AX25Chat laat ze zien bij het voorstel van Zoek mijn set.</p>'],
    ];
    foreach ($regels as [$label, $veld]) {
        echo "<tr><th>$label</th><td>$veld</td></tr>";
    }
    echo '</table>';
    submit_button('Opslaan');
    echo '<a href="' . esc_url(setprofielen_url(['tab' => 'sets'])) . '">Terug</a></form>';
}

function setprofielen_tab_meldingen(): void
{
    $db = setprofielen_db();
    $rijen = $db->get_results('SELECT * FROM ' . setprofielen_tabel('meldingen') . ' ORDER BY datum DESC LIMIT 200', ARRAY_A) ?: [];
    echo '<p class="description">De laatste 200 meldingen. Er staat geen roepnaam of IP-adres in; "station" is een '
        . 'versleuteld nummer van de installatie, zodat te zien is of meldingen van hetzelfde station komen.</p>';
    echo '<table class="widefat striped"><thead><tr><th>Datum (UTC)</th><th>Profiel</th><th>Uitkomst</th><th>Programma</th>'
        . '<th>Platform</th><th>Hamlib</th><th>USB</th><th>Yaesu-ID</th><th>Station</th></tr></thead><tbody>';
    if (!$rijen) {
        echo '<tr><td colspan="9">Nog geen meldingen.</td></tr>';
    }
    foreach ($rijen as $r) {
        printf('<tr><td>%s</td><td><a href="%s">%d</a></td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td>'
            . '<td>%s</td><td><code>%s</code></td></tr>',
            esc_html($r['datum']), esc_url(setprofielen_url(['bewerk' => $r['profiel_id']])), (int) $r['profiel_id'],
            esc_html($r['uitkomst']), esc_html($r['programma'] . ' ' . $r['versie']), esc_html($r['platform']),
            esc_html($r['hamlib']), esc_html($r['usb']), esc_html($r['yaesu_id']), esc_html(substr($r['installatie'], 0, 8)));
    }
    echo '</tbody></table>';
}

function setprofielen_tab_import(): void
{
    echo '<h2>Exporteren</h2><p>Alle sets en profielen (behalve afgekeurde) als JSON, in hetzelfde formaat als '
        . '<code>/alle</code>. Gebruik dit als reservekopie, of als momentopname voor een release van AX25Chat.</p>';
    echo '<p><a class="button" href="' . esc_url(setprofielen_actie_url('exporteer')) . '">JSON downloaden</a></p>';
    echo '<h2>Importeren</h2><p>Plak JSON in hetzelfde formaat (bijvoorbeeld een profiel dat Claude uit een zoeklog maakte). '
        . 'Sets worden herkend aan hun Hamlib-model; een profiel dat al bestaat wordt overgeslagen. Een profiel zonder status '
        . 'wordt <strong>goedgekeurd</strong>.</p>';
    echo '<form method="post" action="' . esc_url(setprofielen_url(['tab' => 'import'])) . '">';
    wp_nonce_field('setprofielen_importeer');
    echo '<input type="hidden" name="sp_actie" value="importeer">';
    echo '<textarea name="json" rows="14" class="large-text code" placeholder=\'{"sets": [{"merk": "Yaesu", "model": "FTDX3000", '
        . '"hamlib_model": 1037, "profielen": [{"platform": "windows", "cat_model": 1037, "cat_baud": 38400, "ptt_methode": "CAT"}]}]}\'></textarea>';
    submit_button('Importeren');
    echo '</form>';
}

function setprofielen_tab_instellingen(): void
{
    $api = rest_url(SETPROFIELEN_NS . '/');
    echo '<form method="post" action="' . esc_url(setprofielen_url(['tab' => 'instellingen'])) . '">';
    wp_nonce_field('setprofielen_instellingen');
    echo '<input type="hidden" name="sp_actie" value="instellingen"><table class="form-table">';
    echo '<tr><th>Bevestigd na</th><td><input name="drempel" type="number" min="1" max="10" value="'
        . (int) get_option('setprofielen_drempel', 2) . '"> geslaagde meldingen van verschillende installaties</td></tr>';
    echo '<tr><th>Daglimiet</th><td><input name="limiet" type="number" min="1" max="1000" value="'
        . (int) get_option('setprofielen_limiet', 20) . '"> meldingen per IP-adres per dag</td></tr>';
    echo '</table>';
    submit_button('Opslaan');
    echo '</form><h2>Adressen van de API</h2><ul>';
    foreach (['alle', 'sets', 'profielen?usb=10c4:ea70&platform=windows', 'melding (POST)'] as $pad) {
        $url = $api . preg_replace('/ \(POST\)$/', '', $pad);
        printf('<li><code>%s</code>%s</li>', esc_html($api . $pad),
            str_ends_with($pad, '(POST)') ? '' : ' · <a href="' . esc_url($url) . '" target="_blank">openen</a>');
    }
    echo '</ul><p>Database: <strong>' . (setprofielen_eigen_db() ? 'eigen database (' . esc_html(SETPROFIELEN_DB_NAAM) . ')'
        : 'de database van WordPress') . '</strong>, tabellen <code>' . esc_html(setprofielen_tabel('…')) . '</code>.</p>';
}
