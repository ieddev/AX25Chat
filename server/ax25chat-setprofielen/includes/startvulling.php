<?php
/**
 * Startvulling: de sets die AX25Chat al kent (MODELLEN in gemeenschappelijk/ax25chat_rig.py, stand win-v0.30) en de
 * combinaties die echt getest zijn. Alleen bij de eerste activering, als de tabel met sets nog leeg is.
 */

if (!defined('ABSPATH')) {
    exit;
}

/** [merk, model, hamlib, yaesu_id, alleen_hf, geen_hf, usb [[vid_pid, naam]], tips] */
function setprofielen_start_sets(): array
{
    $icom = fn(string $naam) => [['10c4:ea60', $naam]];   // Icom: CP210x in de set, naam van de set in de USB-naam
    $cp2105 = [['10c4:ea70', '']];                         // Yaesu: CP2105 (Enhanced = CAT, Standard = PTT)
    return [
        ['Icom', 'IC-9700', 3081, '', 0, 1, $icom('IC-9700'),
            "MENU > SET > Connectors > MOD Input > DATA MOD: USB. USB MOD Level: 50% als begin.\n" .
            "USB SEND: OFF (PTT via CAT). Op Windows werkt ook USB (B) RTS; zet hem dan even op OFF bij Zoek mijn set.\n" .
            "CI-V > CI-V USB Port: Unlink from [REMOTE]. CI-V USB Baud Rate: 115200. CI-V Address: A2h.\n" .
            "Ontvangstniveau via AF Output Level op de set (de USB Audio CODEC heeft geen opnameschuif)."],
        ['Icom', 'IC-7300', 3073, '', 1, 0, $icom('IC-7300'),
            "Geen 2 m: gebruik hem op HF (300 baud, USB-D); APRS-baken op HF 30 m.\n" .
            "MENU > SET > Connectors > MOD Input > DATA MOD: USB. USB MOD Level: 50-70%.\n" .
            "USB SEND: OFF (PTT via CAT), zonder DATA VOX. CI-V USB Port: Unlink from [REMOTE].\n" .
            "ALC net een beetje laten uitslaan."],
        ['Icom', 'IC-705', 3085, '', 0, 0, $icom('IC-705'), ''],
        ['Icom', 'IC-7100', 3070, '', 0, 0, $icom('IC-7100'), ''],
        ['Icom', 'IC-9100', 3068, '', 0, 0, $icom('IC-9100'), ''],
        ['Icom', 'IC-910', 3044, '', 0, 1, [], ''],
        ['Icom', 'ID-5100', 3071, '', 0, 1, $icom('ID-5100'), ''],
        ['Yaesu', 'FT-991 / FT-991A', 1035, '0570,0670', 0, 0, $cp2105,
            "031 CAT RATE: 4800 (standaard) of 38400. 033 CAT RTS: ENABLE.\n" .
            "077 FM PKT PORT SELECT: USB. DATA IN SELECT: REAR.\n" .
            "CAT op de Enhanced COM Port; de Standard COM Port is voor PTT via RTS.\n" .
            "Sluit Ham Radio Deluxe, JTDX en WSJT-X: een COM-poort kan maar door één programma open zijn."],
        ['Yaesu', 'FTDX3000', 1037, '0462', 1, 0, $cp2105,
            "Geen 2 m: gebruik hem op HF (300 baud, USB-D); APRS-baken op HF 30 m.\n" .
            "037 CAT SELECT: USB. 038 CAT RATE: 4800 (standaard) of 38400. 040 CAT RTS: ENABLE.\n" .
            "075 DATA IN SELECT: DATA of USB. Geen USB Audio CODEC bij de set? Dan een losse geluidskaart op DATA."],
        ['Yaesu', 'FTX-1', 1051, '0840', 0, 0, $cp2105,
            "CAT-1 RATE: 38400 (standaard). RPTT SELECT (MODE DATA en MODE FM): OFF.\n" .
            "MODE DATA > MOD SOURCE: USB. USB MOD GAIN en USB OUT LEVEL: 50 als begin.\n" .
            "Hamlib 4.7 of nieuwer kent hem; een oudere Hamlib stuurt hem als FT-991 aan.\n" .
            "Zet het eigen APRS-baken van de set uit als AX25Chat het baken doet."],
        ['Yaesu', 'FT-818', 1041, '', 0, 0, [], ''],
        ['Yaesu', 'FT-817', 1020, '', 0, 0, [], ''],
        ['Yaesu', 'FT-857', 1022, '', 0, 0, [], ''],
        ['Yaesu', 'FT-897D', 1043, '', 0, 0, [], ''],
        ['Yaesu', 'FT-897', 1023, '', 0, 0, [], ''],
        ['Yaesu', 'FT-847', 1001, '', 0, 0, [], ''],
        ['Kenwood', 'TS-2000', 2014, '', 0, 0, [], ''],
        ['Kenwood', 'TM-D710', 2034, '', 0, 1, [], ''],
        ['Kenwood', 'TM-V71', 2035, '', 0, 1, [], ''],
        ['Kenwood', 'TH-D74', 2042, '', 0, 1, [], ''],
        ['Kenwood', 'TS-790', 2007, '', 0, 1, [], ''],
    ];
}

/** [hamlib van de set, profiel, status, notitie] */
function setprofielen_start_profielen(): array
{
    return [
        [3081, ['platform' => 'alle', 'cat_model' => 3081, 'cat_baud' => 115200, 'ptt_methode' => 'CAT',
            'cat_mode' => 'PKTFM', 'modem' => '1200', 'geluid' => 'USB Audio CODEC'],
            'goedgekeurd', 'Getest door PD3PAM (Pi, Linux; Windows vanaf win-v0.9). USB SEND: OFF.'],
        [3081, ['platform' => 'windows', 'cat_model' => 3081, 'cat_baud' => 115200, 'ptt_methode' => 'RTS',
            'ptt_letter' => 'B', 'cat_mode' => 'PKTFM', 'modem' => '1200', 'geluid' => 'USB Audio CODEC'],
            'goedgekeurd', 'Getest door PD3PAM: USB SEND = USB (B) RTS, zenden via RTS op poort B.'],
        [3073, ['platform' => 'alle', 'cat_model' => 3073, 'cat_baud' => 115200, 'ptt_methode' => 'CAT',
            'cat_mode' => 'PKTUSB', 'modem' => '300', 'geluid' => 'USB Audio CODEC'],
            'goedgekeurd', 'Getest door PD3PAM (Linux, Windows vanaf win-v0.9), HF 300 baud.'],
        [1035, ['platform' => 'windows', 'cat_model' => 1035, 'cat_baud' => 38400, 'ptt_methode' => 'CAT',
            'cat_mode' => 'PKTFM', 'modem' => '1200', 'geluid' => 'USB Audio CODEC'],
            'goedgekeurd', 'Getest met een FT-991A (Windows, win-v0.27, Enhanced COM Port).'],
        [1051, ['platform' => 'alle', 'cat_model' => 1051, 'cat_baud' => 38400, 'ptt_methode' => 'CAT',
            'cat_mode' => 'PKTFM', 'modem' => '1200', 'geluid' => 'USB Audio CODEC', 'hamlib_min' => '4.7'],
            'nieuw', 'Volgens Yaesu en Hamlib; nog niet getest.'],
    ];
}

function setprofielen_startvulling(): void
{
    $db = setprofielen_db();
    $nu = setprofielen_nu();
    $ids = [];
    foreach (setprofielen_start_sets() as [$merk, $model, $hamlib, $yid, $hf, $geenhf, $usb, $tips]) {
        $db->insert(setprofielen_tabel('sets'), ['merk' => $merk, 'model' => $model, 'hamlib_model' => $hamlib,
            'yaesu_id' => $yid, 'alleen_hf' => $hf, 'geen_hf' => $geenhf, 'tips' => $tips, 'bijgewerkt' => $nu]);
        $ids[$hamlib] = (int) $db->insert_id;
        foreach ($usb as [$vp, $naam]) {
            $db->insert(setprofielen_tabel('usb'), ['set_id' => $ids[$hamlib], 'vid_pid' => $vp, 'naam' => $naam]);
        }
    }
    foreach (setprofielen_start_profielen() as [$hamlib, $in, $status, $notitie]) {
        [$p] = setprofielen_controleer_profiel($in);
        if (!$p || empty($ids[$hamlib])) {
            continue;
        }
        $db->insert(setprofielen_tabel('profielen'), array_merge($p, [
            'set_id' => $ids[$hamlib], 'sleutel' => setprofielen_sleutel($ids[$hamlib], $p), 'status' => $status,
            'bron' => 'start', 'notitie' => $notitie, 'aangemaakt' => $nu, 'bijgewerkt' => $nu,
        ]));
    }
    setprofielen_versie_omhoog();
}
