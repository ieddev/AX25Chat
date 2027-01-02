"""
ax25chat_bbspagina.py - tabblad BBS: met één tik verbinden met een BBS uit je eigen lijst, en een terminal
met snelknoppen voor de standaardcommando's. Werkt live via /api/live (event 'bbs') en /api/bbs.
"""

import html as _html
import json

import ax25chat_rig as rig
from ax25chat_taal import JS as M_JS, M, T, js

CSS = """
.bbs-stand{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.bbs-stand b{flex:1;min-width:180px}
.bbs-kies{display:flex;gap:8px;flex-wrap:wrap;margin-top:12px}
.bbs-kies select,.bbs-kies input{flex:1 1 100%;min-width:0}.bbs-kies input{text-transform:uppercase}
.bbs-kies .info{flex-basis:100%;margin:0;color:var(--zacht);font-size:14px}
.term{font-family:ui-monospace,Menlo,Consolas,monospace;font-size:13px;line-height:1.35;background:var(--bg);
 border:1px solid var(--lijn);border-radius:8px;padding:10px;height:min(52vh,460px);overflow:auto;white-space:pre-wrap;word-break:break-word}
.term .uit{color:var(--blauw);font-weight:600}.term .info{color:var(--zacht);font-style:italic}
.snel{display:flex;gap:6px;flex-wrap:wrap;margin:10px 0}.snel button{padding:8px 12px;font-size:15px}
.snel button b{margin-right:4px}.snel .soort{align-self:center;font-size:13px;color:var(--zacht);margin-right:2px}
.invoer{display:flex;gap:8px}.invoer input{flex:1;min-width:0;font-family:ui-monospace,Menlo,Consolas,monospace}
button:disabled{opacity:.45;cursor:default}
.vink{display:flex;gap:10px;align-items:flex-start;margin:12px 0 0;font-weight:normal}.vink input{width:auto;flex:none;margin:3px 0 0;transform:scale(1.3)}
.vink small{display:block;color:var(--zacht)}
.paneel{border:1px solid var(--lijn);border-radius:10px;padding:12px;margin:12px 0;background:var(--kaart,transparent)}
.paneel h3{margin:0 0 8px}.paneel textarea{width:100%;padding:10px;border:1px solid var(--lijn);border-radius:8px;background:var(--bg);
 color:var(--tekst);font:15px/1.4 ui-monospace,Menlo,Consolas,monospace;box-sizing:border-box}
.paneel .balk{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-top:10px}
.lees{font-size:16px;line-height:1.5;white-space:pre-wrap;word-break:break-word;max-height:60vh;overflow:auto;
 font-family:ui-monospace,Menlo,Consolas,monospace;background:var(--bg);border:1px solid var(--lijn);border-radius:8px;padding:12px}
.logs{list-style:none;padding:0;margin:8px 0}.logs li{display:flex;align-items:center;gap:8px;padding:6px 0;border-top:1px solid var(--lijn)}
.logs li span{flex:1;min-width:0}.logs li small{color:var(--zacht)}.logs button{padding:6px 10px;font-size:14px}
.logvak a.licht{background:transparent;color:var(--blauw);border:1px solid var(--lijn)}
.logvak .balk button,.logvak .balk .knop{padding:8px 14px;font-size:15px}.logvak .term{height:min(45vh,400px)}.logvak .balk{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-top:8px}
"""

JS = M_JS(r"""
(function(){
var $ = function (s) { return document.querySelector(s); }, st = {stand: 'verbroken', tegen: ''}, lijst = [], laatste = 0;
function txt(s) { var d = document.createElement('div'); d.textContent = s == null ? '' : s; return d.innerHTML; }
function post(d) {
  return fetch('/api/bbs', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(d)})
    .then(function (r) { return r.json(); }).then(function (x) { if (x.fout) { alert(x.fout); } return x; });
}
var STAND = {verbroken: ['p-uit', 'Niet verbonden'], verbinden: ['p-let', 'Verbinden met '], verbonden: ['p-ok', 'Verbonden met '],
  verbreken: ['p-let', 'Verbreken met ']};
function tekenStand() {
  var s = STAND[st.stand] || STAND.verbroken, bezig = st.stand !== 'verbroken';
  $('.bbs-stand').innerHTML = '<span class="punt ' + s[0] + '"></span><b>' + s[1] + (bezig ? txt(st.tegen) : '') +
    (st.bezig && st.stand === 'verbonden' ? ' <small class="uitleg">· bezig met ' + txt(st.bezig) + '…</small>' : '') + '</b>' +
    (bezig ? '<button type="button" class="gevaar" data-verbreek>' + (st.stand === 'verbonden' ? 'Verbreken' : 'Afbreken') + '</button>' : '');
  document.querySelectorAll('.bbs-kies button[type=submit],.bbs-kies select,.bbs-kies input').forEach(function (b) { b.disabled = bezig; });
  document.querySelectorAll('.snel button[data-cmd],.invoer button,.invoer input,[data-schrijf],.berichtvak button[type=submit]').forEach(function (b) {
    b.disabled = st.stand !== 'verbonden' || !!st.schrijft || !!st.bezig; });
}
// Keuzelijst met je BBS'en; de laatst gekozen blijft staan (per telefoon/laptop).
var gekozen = '';
try { gekozen = localStorage.getItem('ax25chat-bbs') || ''; } catch (e) {}
function tekenLijst() {
  var sel = $('.bbs-kies select');
  if (sel.value) gekozen = sel.value;
  if (!lijst.some(function (x) { return x.id === gekozen; })) gekozen = lijst.length ? lijst[0].id : '';
  sel.innerHTML = lijst.map(function (x) {
    return '<option value="' + txt(x.id) + '"' + (x.id === gekozen ? ' selected' : '') + '>' + txt(x.call) +
      (x.naam ? ' ' + txt(x.naam) : '') + (x.via && x.via.length ? ' via ' + txt(x.via.join(',')) : '') + ' · ' + txt(x.tekst) + (x.post ? ' · post' : '') + '</option>';
  }).join('') + '<option value=""' + (gekozen ? '' : ' selected') + '>Andere roepnaam…</option>';
  kijkKeuze();
}
function kijkKeuze() {
  var v = $('.bbs-kies select').value, inp = $('.bbs-kies input');
  inp.style.display = v ? 'none' : '';
  $('.bbs-kies [data-weg]').style.display = v ? '' : 'none';
  $('.bbs-kies [data-wijzig]').style.display = v ? '' : 'none';
  $('.bbs-kies .info').textContent = v ? '' : 'Een nieuwe roepnaam wordt na het verbinden in de lijst bewaard (op de huidige frequentie). Via een digipeater: PD4R-12 via PD0ABC.';
  try { if (v) localStorage.setItem('ax25chat-bbs', v); } catch (e) {}
  tekenStand();
}
// Snelknoppen passend bij wat er aan de andere kant zit: een node (BPQ e.d.), een BBS of een chatserver.
var KNOPPEN = SNEL_KNOPPEN, UITLEG = NODE_UITLEG, modus = 'bbs', nodeCmds = [], staart = '';
function tekenSnel() {
  var lijst = modus === 'node' ? nodeCmds.map(function (c) {
    var u = UITLEG[c] || ['', true];
    return [c, u[0], u[1], u[0] ? c + ': ' + u[0] : c];
  }) : KNOPPEN[modus];
  $('.snel .knoppen').innerHTML = '<span class="soort">' + {node: 'Node', bbs: 'BBS', chat: 'Chat'}[modus] + '</span>' +
    lijst.map(function (k) {
      return '<button type="button" class="licht" data-cmd="' + txt(k[0]) + '"' + (k[2] ? ' data-direct="1"' : '') +
        ' title="' + txt(k[3]) + '"><b>' + txt(k[0]) + '</b>' + (modus === 'node' ? '' : txt(k[1])) + '</button>';
    }).join('');
  tekenStand();
}
function herken(tekst) {
  staart = (staart + tekst).slice(-600);
  var regels = staart.replace(/\r\n?/g, '\n').split('\n').map(function (x) { return x.trim(); }).filter(Boolean);
  var l = regels[regels.length - 1] || '', m = l.match(/^\S+\s*\}\s*(.+)$/), oud = modus + nodeCmds.join();
  if (m) {
    var w = m[1].trim().split(/\s+/);
    if (w.length >= 3 && w.every(function (x) { return /^[A-Z][A-Z?]*$/.test(x); })) { modus = 'node'; nodeCmds = w; }
  } else if (/\/h(elp)?\b.*command|type \/h/i.test(staart.slice(-300)) && modus !== 'chat') { modus = 'chat'; }
  else if (/>\s*$/.test(l) && modus !== 'chat') { modus = 'bbs'; }
  if (modus + nodeCmds.join() !== oud) tekenSnel();
}
// Lezen: wat de BBS stuurt na R (of RM, RN, READ) tot de volgende prompt, rustig te openen met "Bericht openen".
var lezen = false, leesbuf = '';
function vang(r) {
  if (r.soort === 'uit') {
    lezen = /^(R|RM|RN|RP|READ)(\s+\d+|\s*$)/i.test(r.tekst.trim());
    if (lezen) leesbuf = '';
  } else if (r.soort === 'in' && lezen) {
    leesbuf += String(r.tekst).replace(/\r\n?/g, '\n');
    if (/>\s*$/.test(leesbuf)) lezen = false;
    $('[data-openbericht]').hidden = !/\S/.test(zonderPrompt(leesbuf));
  }
}
function zonderPrompt(t) { return t.replace(/\n[^\n]*>\s*$/, '\n').replace(/^\s*\n/, '').replace(/\s+$/, ''); }
function openBericht() {
  var t = zonderPrompt(leesbuf), van = t.match(/^\s*(?:From|Van)\s*:\s*([A-Z0-9]{1,6}(?:-\d{1,2})?)/im),
      ond = t.match(/^\s*(?:Title|Subject|Onderwerp|Titel)\s*:\s*(.+)$/im);
  $('.leesvak .lees').textContent = t;
  var a = $('[data-antwoord]');
  a.hidden = !van; a.dataset.aan = van ? van[1].toUpperCase() : ''; a.dataset.ond = ond ? ond[1].trim() : '';
  $('.leesvak').hidden = false; $('.leesvak-klaar').textContent = '';
  $('.leesvak').scrollIntoView({block: 'nearest'});
}
function schrijfVenster(aan, ond) {
  var f = $('.berichtvak');
  f.hidden = false;
  if (aan != null) { f.aan.value = aan; f.onderwerp.value = ond ? (/^re:/i.test(ond) ? ond : 'Re: ' + ond).slice(0, 60) : ''; }
  (f.aan.value ? (f.onderwerp.value ? f.tekst : f.onderwerp) : f.aan).focus();
}
function kopieer(t, klaar) {
  var gelukt = function () { klaar.textContent = 'Gekopieerd.'; };
  var oud = function () {
    var ta = document.createElement('textarea'); ta.value = t; document.body.appendChild(ta); ta.select();
    try { document.execCommand('copy'); gelukt(); } catch (x) { klaar.textContent = 'Kopiëren lukte niet.'; }
    document.body.removeChild(ta);
  };
  if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(t).then(gelukt, oud); else oud();
}
function regel(r) {
  if (!r || r.n <= laatste) return;
  laatste = r.n;
  if (r.soort === 'in') herken(String(r.tekst));
  vang(r);
  if (r.soort === 'uit' && modus === 'chat' && /^\/(b|q)/i.test(r.tekst)) { modus = nodeCmds.length ? 'node' : 'bbs'; staart = ''; tekenSnel(); }
  if (r.soort === 'info' && /^(Verbonden met|Connected to|Verbunden mit) |heeft verbinding|has connected|hat eine Verbindung/.test(r.tekst)) { modus = 'bbs'; nodeCmds = []; staart = ''; tekenSnel(); }
  var t = $('.term'), onder = t.scrollHeight - t.scrollTop - t.clientHeight < 40, s = document.createElement('span');
  var tekst = String(r.tekst).replace(/\r\n?/g, '\n');
  if (r.soort === 'uit') { s.className = 'uit'; s.textContent = '> ' + tekst + '\n'; }
  else if (r.soort === 'info') { s.className = 'info'; s.textContent = (t.textContent && !/\n$/.test(t.textContent) ? '\n' : '') + '— ' + tekst + '\n'; }
  else { s.textContent = tekst; }
  t.appendChild(s);
  if (onder) t.scrollTop = t.scrollHeight;
}
// Sessielogs: elke verbinding staat als tekstbestand op de Pi/PC.
var logs = [], lognu = '', open_log = '';
function tekenLogs() {
  $('.logs-aantal').textContent = logs.length ? '(' + logs.length + ')' : '';
  $('.logs').innerHTML = logs.length ? logs.map(function (x) {
    var nu = x.naam === lognu;
    return '<li><span><b>' + txt(x.call) + '</b> · ' + txt(x.tijd) + ' <small>' + (nu ? 'nu bezig' : Math.max(1, Math.round(x.grootte / 1024)) + ' kB') +
      '</small></span><button type="button" class="licht" data-log="' + txt(x.naam) + '">Lezen</button>' +
      (nu ? '' : '<button type="button" class="licht" data-logweg="' + txt(x.naam) + '" title="Dit log verwijderen">Verwijderen</button>') + '</li>';
  }).join('') : '<li><span class="uitleg">Nog geen sessielogs. Na je eerste verbinding staat hier het log.</span></li>';
}
function leesLog(naam) {
  open_log = naam;
  fetch('/api/bbslog?naam=' + encodeURIComponent(naam)).then(function (r) { return r.ok ? r.text() : Promise.reject(); }).then(function (t) {
    var x = logs.filter(function (l) { return l.naam === naam; })[0];
    $('.logvak h3').textContent = x ? x.call + ' · ' + x.tijd : naam;
    $('.logvak .term').textContent = t; $('.logvak').hidden = false; $('.logvak-klaar').textContent = '';
    $('.logvak a[download]').href = '/api/bbslog?download=1&naam=' + encodeURIComponent(naam);
    $('.logvak a[download]').setAttribute('download', naam);
    $('.logvak').scrollIntoView({block: 'nearest'});
  }).catch(function () { alert('Dat sessielog is er niet (meer).'); });
}
// Gebeld worden: aan/uit en de welkomsttekst. Ben je net aan het typen, dan blijft je tekst staan.
function tekenGebeld(g) {
  if (!g) return;
  var f = $('.gebeld');
  f.aan.checked = g.aan; f.welkom.placeholder = g.standaard;
  if (document.activeElement !== f.welkom) f.welkom.value = g.welkom;
  $('.gebeld-stand').textContent = !g.aan ? '(uit)' : g.cb ? '(uit op CB)' : '(aan)';
  $('.gebeld-call').textContent = g.mij;
}
function haal() {
  fetch('/api/bbs').then(function (r) { return r.json(); }).then(function (d) {
    st = d; lijst = d.lijst; logs = d.logs || []; $('[data-opnieuw]').checked = d.herverbinden !== false; lognu = d.lognaam || ''; tekenLijst(); tekenLogs(); tekenGebeld(d.gebeld);
    d.regels.forEach(regel); $('.term').scrollTop = 1e9;
  }).catch(function () {});
}
tekenSnel();
haal();
var bron = (window.axLive ? axLive() : new EventSource('/api/live'));
bron.addEventListener('bbs', function (e) {
  var d = JSON.parse(e.data);
  if (d.gewist) { $('.term').textContent = ''; }
  st.stand = d.stand; st.tegen = d.tegen; st.schrijft = d.schrijft; st.bezig = d.bezig; tekenStand(); regel(d.regel);
});
bron.addEventListener('bbslijst', function (e) { lijst = JSON.parse(e.data); tekenLijst(); });
bron.addEventListener('bbsbericht', function (e) {
  var d = JSON.parse(e.data), f = $('.berichtvak');
  st.schrijft = ''; tekenStand();
  if (d.ok) { f.reset(); f.hidden = true; }
});
bron.addEventListener('bbsopnieuw', function (e) { $('[data-opnieuw]').checked = JSON.parse(e.data); });
bron.addEventListener('bbsgebeld', function (e) { tekenGebeld(JSON.parse(e.data)); });
bron.addEventListener('bbslogs', function (e) {
  var d = JSON.parse(e.data); logs = d.logs; lognu = d.nu || ''; tekenLogs();
});
bron.onerror = function () { $('.verbinding').textContent = 'geen verbinding met de Pi, opnieuw proberen...'; };
bron.onopen = function () { $('.verbinding').textContent = ''; haal(); };
function zend(t) { post({actie: 'stuur', tekst: t}); }
document.addEventListener('click', function (e) {
  var w = e.target.closest('[data-weg]'), k = e.target.closest('[data-cmd]'), c = $('.bbs-kies select').value,
      x = lijst.filter(function (b) { return b.id === c; })[0];
  if (w && x && confirm(x.call + ' (' + x.tekst + ') uit je lijst halen?')) { post({actie: 'weg', call: x.call, hz: x.hz}); }
  if (e.target.closest('[data-verbreek]')) { post({actie: 'verbreek'}); }
  if (e.target.closest('[data-leeg]')) { post({actie: 'wis'}); }
  var l = e.target.closest('[data-log]'), lw = e.target.closest('[data-logweg]');
  if (l) { leesLog(l.dataset.log); }
  if (lw && confirm('Dit sessielog verwijderen?')) {
    post({actie: 'logweg', naam: lw.dataset.logweg}).then(function (x) { if (!x.fout && open_log === lw.dataset.logweg) $('.logvak').hidden = true; });
  }
  if (e.target.closest('[data-wijzig]') && x) {            // de gekozen BBS in het formulier zetten om te wijzigen
    var fn = $('.bbs-nieuw');
    fn.call.value = x.call; fn.naam.value = x.naam; fn.via.value = (x.via || []).join(','); fn.na.value = x.na || ''; fn.post.checked = !!x.post;
    if ([].some.call(fn.hz.options, function (o) { return +o.value === x.hz; })) fn.hz.value = String(x.hz);
    fn.closest('details').open = true; fn.na.focus();
  }
  if (e.target.closest('[data-schrijf]')) { schrijfVenster(); }
  if (e.target.closest('[data-schrijfdicht]')) { $('.berichtvak').hidden = true; }
  if (e.target.closest('[data-openbericht]')) { openBericht(); }
  if (e.target.closest('[data-leesdicht]')) { $('.leesvak').hidden = true; }
  if (e.target.closest('[data-leeskopieer]')) { kopieer($('.leesvak .lees').textContent, $('.leesvak-klaar')); }
  var an = e.target.closest('[data-antwoord]');
  if (an) { $('.leesvak').hidden = true; schrijfVenster(an.dataset.aan, an.dataset.ond); }
  if (e.target.closest('[data-logdicht]')) { $('.logvak').hidden = true; open_log = ''; }
  if (e.target.closest('[data-logkopieer]')) {
    var t = $('.logvak .term').textContent, klaar = $('.logvak-klaar');
    var gelukt = function () { klaar.textContent = 'Gekopieerd.'; };
    var oud = function () {
      var ta = document.createElement('textarea'); ta.value = t; document.body.appendChild(ta); ta.select();
      try { document.execCommand('copy'); gelukt(); } catch (x) { klaar.textContent = 'Kopiëren lukte niet.'; }
      document.body.removeChild(ta);
    };
    if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(t).then(gelukt, oud); else oud();
  }
  var dl = e.target.closest('.logvak a[download]'), api = window.pywebview && window.pywebview.api;
  if (dl && api && api.bewaar) {            // eigen venster op de PC: opslaan via het systeem
    e.preventDefault();
    api.bewaar(open_log, $('.logvak .term').textContent).then(function (pad) { if (pad) $('.logvak-klaar').textContent = 'Opgeslagen: ' + pad; });
  }
  if (k) {
    var c = k.dataset.cmd, inv = $('.invoer input');
    if (k.dataset.direct) { zend(c); } else { inv.value = c + ' '; inv.focus(); }
  }
});
$('.berichtvak').addEventListener('submit', function (e) {
  e.preventDefault(); var f = e.target;
  post({actie: 'bericht', soort: f.soort.value, aan: f.aan.value, onderwerp: f.onderwerp.value, tekst: f.tekst.value})
    .then(function (x) { if (!x.fout) { st.schrijft = f.aan.value; tekenStand(); } });
});
$('.gebeld').addEventListener('submit', function (e) {
  e.preventDefault(); var f = e.target;
  post({actie: 'gebeld', aan: f.aan.checked, welkom: f.welkom.value}).then(function (x) {
    $('.gebeld-klaar').textContent = x.fout ? '' : 'Opgeslagen.'; });
});
$('[data-opnieuw]').addEventListener('change', function () { post({actie: 'herverbinden', aan: this.checked}); });
$('.bbs-kies select').addEventListener('change', function () { gekozen = this.value; kijkKeuze(); if (!gekozen) $('.bbs-kies input').focus(); });
$('.bbs-kies').addEventListener('submit', function (e) {
  e.preventDefault();
  var c = $('.bbs-kies select').value, x = lijst.filter(function (b) { return b.id === c; })[0];
  if (x) { post({actie: 'verbind', call: x.call, hz: x.hz}); return; }
  var n = $('.bbs-kies input').value.trim().toUpperCase().replace(/\s+/g, ' ');
  if (n) post({actie: 'verbind', call: n, onthoud: true}).then(function (r) {
    if (!r.fout) { gekozen = n.split(' ')[0].replace(/-0$/, '') + '@0'; $('.bbs-kies input').value = ''; } });
});
$('.invoer').addEventListener('submit', function (e) {
  e.preventDefault(); var inv = $('.invoer input'), t = inv.value;
  post({actie: 'stuur', tekst: t}).then(function (x) { if (!x.fout) inv.value = ''; });
});
$('.bbs-nieuw').addEventListener('submit', function (e) {
  e.preventDefault(); var f = e.target;
  post({actie: 'toevoegen', call: f.call.value, hz: +f.hz.value, naam: f.naam.value, via: f.via.value, na: f.na.value, post: f.post.checked}).then(function (x) {
    if (!x.fout) { gekozen = f.call.value.trim().toUpperCase() + '@' + (+f.hz.value); $('.bbs-kies select').value = ''; lijst = x.lijst || lijst;
      f.call.value = ''; f.naam.value = ''; f.via.value = ''; f.na.value = ''; f.post.checked = false; f.closest('details').open = false; tekenLijst(); }
  });
});
})();
""")

SNEL = {
    "bbs": [("L", M("lijst"), True, M("Lijst van berichten")), ("R", M("lezen"), False, M("Bericht lezen: R en het nummer")),
            ("S", M("sturen"), False, M("Bericht sturen: S en de roepnaam")), ("K", M("wissen"), False, M("Bericht wissen: K en het nummer")),
            ("B", M("afmelden"), True, M("Afmelden (Bye)"))],
    "chat": [("/U", M("wie"), True, M("Wie er in de chat zitten")), ("/H", M("hulp"), True, M("Alle chatcommando's")),
             ("/B", M("verlaten"), True, M("De chat verlaten, terug naar de node"))],
}
# Uitleg bij de commando's van een node (BPQ); de knoppen zelf komen uit de prompt van de node.
NODE_UITLEG = {
    "CONNECT": (M("verbinden met een ander station: CONNECT en de roepnaam"), False), "C": (M("verbinden: C en de roepnaam"), False),
    "BYE": (M("afmelden"), True), "INFO": (M("informatie over deze node"), True), "NODES": (M("andere bereikbare nodes"), True),
    "ROUTES": (M("routes naar buurnodes"), True), "PORTS": (M("poorten (frequenties) van de node"), True),
    "USERS": (M("wie er nu verbonden is"), True), "MHEARD": (M("welke stations de node gehoord heeft (MHEARD en poortnummer)"), True),
    "DX": (M("DX-meldingen"), True), "CHAT": (M("naar de chatserver"), True), "CONV": (M("conferentie (chat)"), True),
    "BBS": (M("naar de BBS"), True), "MAIL": (M("naar de BBS"), True), "EMAIL": (M("e-mail via de node"), True),
    "TALK": (M("praten met een gebruiker"), False), "?": (M("hulp"), True), "HELP": (M("hulp"), True),
}


def html(melding_boven=""):
    keuze = rig.html_frequentie_keuze(0, "hz").replace(
        T("Zelf instellen op de set (geen CAT, of een andere band)"), T("Frequentie niet wisselen"))
    return T("""{0}<style>{1}</style>
<section><h2>BBS</h2>
<p class="uitleg">Verbinden met een BBS, node of ander packetstation (connected mode). Kies uit je lijst; de set gaat dan
eerst naar de frequentie die erbij hoort.</p>
<div class="bbs-stand"></div>
<form class="bbs-kies" autocomplete="off"><select aria-label="BBS"></select>
<input type="text" placeholder="Roepnaam, bijv. PD4R-12" maxlength="40" aria-label="Roepnaam"
 style="text-transform:uppercase" autocapitalize="characters">
<button type="submit">Verbinden</button><button type="button" class="licht" data-wijzig title="Naam, commando's na verbinden en post ophalen wijzigen">Wijzigen</button>
<button type="button" class="licht" data-weg title="Uit de lijst halen">Verwijderen</button>
<p class="info"></p></form>
<details><summary>BBS toevoegen of wijzigen</summary>
<form class="bbs-nieuw" autocomplete="off">
<div class="rij"><div><label>Roepnaam <small>met SSID, bijv. PD4R-1</small></label><input type="text" name="call" maxlength="9"
 style="text-transform:uppercase" required></div>
<div><label>Naam <small>mag leeg</small></label><input type="text" name="naam" maxlength="30"></div></div>
<label>Via <small>meestal leeg; alleen als je de BBS niet rechtstreeks hoort: roepnaam van een digipeater, bijv. PD0ABC (hoogstens twee, met een komma)</small></label>
<input type="text" name="via" maxlength="21" style="text-transform:uppercase" autocapitalize="characters" placeholder="(rechtstreeks)">
<label>Frequentie <small>mode en snelheid komen van de frequentie (tabblad Radio)</small></label>{2}
<label>Commando's na verbinden <small>mag leeg; meer dan één met ; ertussen. Bijv. BBS als je via de node binnenkomt</small></label>
<input type="text" name="na" maxlength="60" style="text-transform:uppercase" placeholder="bijv. BBS">
<label class="vink"><input type="checkbox" name="post"><span>Post automatisch ophalen
<small>Na het verbinden vraagt AX25Chat je berichten op (LM) en leest de nieuwe (hoogstens 5)</small></span></label>
<div class="balk"><button type="submit">Opslaan</button></div>
<p class="uitleg" style="margin:6px 0 0">Zelfde roepnaam en frequentie als een BBS in je lijst: die wordt dan bijgewerkt.</p></form></details></section>
<section><div class="term" aria-live="polite"></div>
<div class="snel"><span class="knoppen" style="display:contents"></span>
<button type="button" class="licht" data-openbericht hidden title="Het laatst gelezen bericht rustig lezen">Bericht openen</button>
<button type="button" data-schrijf title="Een bericht op de BBS zetten">Bericht schrijven</button>
<button type="button" class="licht" data-leeg style="margin-left:auto" title="Scherm leegmaken">Scherm wissen</button></div>
<div class="leesvak paneel" hidden><h3>Bericht</h3><div class="lees"></div>
<div class="balk"><button type="button" data-antwoord hidden>Antwoorden</button>
<button type="button" class="licht" data-leeskopieer>Kopiëren</button><button type="button" class="licht" data-leesdicht>Sluiten</button>
<span class="leesvak-klaar uitleg"></span></div></div>
<form class="berichtvak paneel" hidden autocomplete="off"><h3>Bericht schrijven</h3>
<div class="rij"><div><label>Aan <small>roepnaam, eventueel met @BBS</small></label><input type="text" name="aan" maxlength="48"
 required style="text-transform:uppercase" placeholder="bijv. PD4R of PD4R@PD4R"></div>
<div><label>Soort</label><select name="soort"><option value="SP">Persoonlijk (SP)</option>
<option value="SB">Bulletin voor iedereen (SB)</option></select></div></div>
<label>Onderwerp</label><input type="text" name="onderwerp" maxlength="60" required>
<label>Tekst</label><textarea name="tekst" rows="8" maxlength="6000" required></textarea>
<div class="balk"><button type="submit">Versturen</button><button type="button" class="licht" data-schrijfdicht>Annuleren</button></div>
<p class="uitleg" style="margin:8px 0 0">AX25Chat stuurt zelf het commando, het onderwerp, de tekst en /EX. Hoe het gaat zie je in de terminal.</p></form>
<form class="invoer" autocomplete="off"><input type="text" maxlength="250" placeholder="Typ een commando of tekst"
 aria-label="Invoer" enterkeyhint="send"><button type="submit">Zenden</button></form>
<label class="vink"><input type="checkbox" data-opnieuw checked><span>Automatisch opnieuw verbinden als de verbinding wegvalt
<small>3 pogingen, een halve minuut ertussen</small></span></label>
<p class="uitleg verbinding" style="margin:8px 0 0"></p></section>
<section><details><summary>Gebeld worden <span class="gebeld-stand"></span></summary>
<p class="uitleg">Een ander packetstation kan ook met jou verbinden, op de frequentie waar je nu staat. Je krijgt dan een melding, en
hierboven in de terminal typ je terug.</p>
<form class="gebeld" autocomplete="off"><label class="vink"><input type="checkbox" name="aan"><span>Anderen mogen met mij verbinden
<small>Je set antwoordt dan vanzelf op een oproep aan jouw roepnaam, ook als je er even niet bij bent</small></span></label>
<p class="uitleg">De ander verbindt met: <b class="gebeld-call"></b></p>
<label>Welkomsttekst <small>gaat vanzelf naar wie verbinding maakt; leeg is de standaardtekst</small></label>
<input type="text" name="welkom" maxlength="200">
<div class="balk"><button type="submit">Opslaan</button><span class="gebeld-klaar uitleg"></span></div></form></details></section>
<section><details><summary>Sessielogs <span class="logs-aantal"></span></summary>
<p class="uitleg">Elke verbinding wordt bewaard: alles wat de BBS stuurde en wat jij stuurde. De laatste 100 blijven staan.</p>
<ul class="logs"></ul></details>
<div class="logvak" hidden><h3></h3><div class="term"></div>
<div class="balk"><button type="button" class="licht" data-logkopieer>Kopiëren</button>
<a class="knop licht" href="#" download>Opslaan</a><button type="button" class="licht" data-logdicht>Sluiten</button>
<span class="logvak-klaar uitleg"></span></div></div></section>
<script>{3}</script>""",
        melding_boven, CSS, keuze,
        js(JS).replace("SNEL_KNOPPEN", json.dumps({s: [(c, T(kort), direct, T(uitleg)) for c, kort, direct, uitleg in lijst]
                                                  for s, lijst in SNEL.items()}))
        .replace("NODE_UITLEG", json.dumps({c: (T(uitleg), direct) for c, (uitleg, direct) in NODE_UITLEG.items()})))
