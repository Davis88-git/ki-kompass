(function () {
  "use strict";
  var DONE = "kompass-fertig";
  var SIZE = "kompass-schrift";
  var HINT = "kompass-hinweis-weg";
  var PROFIL = "kompass-profil";
  var SPIEL = "kompass-spiel";
  var WELCOME = "kompass-willkommen-weg";
  var SIZES = [100, 112, 125, 140, 160];
  var TEXT_FIELDS = ["vorname", "alter", "beruf", "hobbys", "familie", "helfer_name", "helfer_weg", "helfer_kontakt"];
  var WEGE = ["whatsapp", "sms", "tel", "mail"];

  function load(key, fallback) {
    try {
      var raw = localStorage.getItem(key);
      return raw === null ? fallback : JSON.parse(raw);
    } catch (e) { return fallback; }
  }
  function save(key, value) {
    try { localStorage.setItem(key, JSON.stringify(value)); return true; } catch (e) { return false; }
  }
  function all(selector, root) {
    return Array.prototype.slice.call((root || document).querySelectorAll(selector));
  }
  function on(el, handler) { if (el) el.addEventListener("click", handler); }
  function has(obj, key) { return Object.prototype.hasOwnProperty.call(obj, key); }

  // Speicher möglichst vor dem automatischen Aufräumen durch den Browser schützen.
  if (navigator.storage && navigator.storage.persist) {
    try { navigator.storage.persist(); } catch (e) {}
  }

  var daten = {};
  try { daten = JSON.parse(document.getElementById("kursdaten").textContent) || {}; } catch (e) {}
  var lektionen = daten.lektionen || [];
  var interessen = daten.interessen || {};
  var assistenten = daten.assistenten || {};
  var standard = daten.standard || "";
  var stufenKeys = (daten.stufen || []).map(function (s) { return s.key; });
  var spiel = daten.spiel || null;

  // ---- Profil (nur lokal; Daten aus Links werden genauso geprüft) ----
  function clean(p) {
    if (!p || typeof p !== "object") return null;
    var out = {};
    TEXT_FIELDS.forEach(function (f) { out[f] = typeof p[f] === "string" ? p[f].trim().slice(0, 80) : ""; });
    out.assistent = has(assistenten, p.assistent) ? p.assistent : standard;
    out.interessen = Array.isArray(p.interessen)
      ? p.interessen.filter(function (k, i, arr) { return has(interessen, k) && arr.indexOf(k) === i; })
      : [];
    if (WEGE.indexOf(out.helfer_weg) === -1) out.helfer_weg = "whatsapp";
    out.alter = out.alter.replace(/\D/g, "").slice(0, 3);
    out.erfahrung = stufenKeys.indexOf(p.erfahrung) !== -1 ? p.erfahrung : (stufenKeys[0] || "");
    out.spiel = p.spiel === "aus" ? "aus" : "";
    return out;
  }
  var profil = clean(load(PROFIL, null));

  // Willkommens-Fragen beim ersten Öffnen (ersetzt für die meisten den Weg über "Mein Profil")
  var willkommen = document.querySelector("[data-willkommen]");
  if (willkommen && !profil && !load(WELCOME, false)) {
    willkommen.hidden = false;
    all("[data-profil-hinweis]").forEach(function (el) { el.hidden = true; });
    on(willkommen.querySelector("[data-willkommen-los]"), function () {
      var a = willkommen.querySelector('[name="w-assistent"]:checked');
      var e = willkommen.querySelector('[name="w-erfahrung"]:checked');
      var p = clean({
        assistent: a ? a.value : standard,
        erfahrung: e ? e.value : "",
        interessen: all('[name="w-interessen"]:checked', willkommen).map(function (el) { return el.value; })
      });
      save(PROFIL, p);
      save(WELCOME, true);
      location.reload();
    });
    on(willkommen.querySelector("[data-willkommen-weg]"), function () {
      save(WELCOME, true);
      willkommen.hidden = true;
      all("[data-profil-hinweis]").forEach(function (el) { el.hidden = false; });
    });
  }

  function werte(p) {
    var v = { assistent: assistenten[(p && p.assistent) || standard] || "Ihre KI-App" };
    ["alter", "beruf", "hobbys", "familie"].forEach(function (f) { v[f] = p ? p[f] : ""; });
    return v;
  }

  // Gleiche Logik wie fill() in kompass/kurs.py
  function fill(template, v) {
    var text = template.replace(/\[\[([\s\S]+?)\]\]/g, function (m, inner) {
      var names = inner.match(/\{[a-z_]+\}/g) || [];
      for (var i = 0; i < names.length; i++) {
        if (!String(v[names[i].slice(1, -1)] || "").trim()) return "";
      }
      return inner;
    });
    text = text.replace(/\{([a-z_]+)\}/g, function (m, name) { return String(v[name] || "").trim(); });
    return text.replace(/\s+/g, " ").trim();
  }

  function helferLink(p) {
    var k = (p && p.helfer_kontakt || "").trim();
    if (!k) return "";
    if (p.helfer_weg === "mail") return /^[^@\s?&]+@[^@\s?&]+\.[^@\s?&]+$/.test(k) ? "mailto:" + k : "";
    var d = k.replace(/[^\d+]/g, "");
    if (d.charAt(0) === "+") d = d.slice(1);
    else if (d.indexOf("00") === 0) d = d.slice(2);
    else if (d.charAt(0) === "0") d = "49" + d.slice(1);
    d = d.replace(/\D/g, "");
    if (d.length < 8 || d.length > 15) return "";
    if (p.helfer_weg === "whatsapp") return "https://wa.me/" + d;
    return (p.helfer_weg === "sms" ? "sms:+" : "tel:+") + d;
  }

  // Profil im Link: JSON → UTF-8 → base64url im #-Teil (wird nie an den Server geschickt)
  function encode(p) {
    var compact = {};
    Object.keys(p).forEach(function (k) {
      var value = p[k];
      if ((typeof value === "string" && value) || (Array.isArray(value) && value.length)) compact[k] = value;
    });
    var bytes = new TextEncoder().encode(JSON.stringify(compact));
    var bin = "";
    for (var i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
    return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  }
  function decode(code) {
    try {
      var b64 = code.replace(/-/g, "+").replace(/_/g, "/");
      while (b64.length % 4) b64 += "=";
      var bin = atob(b64);
      var bytes = new Uint8Array(bin.length);
      for (var i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
      return clean(JSON.parse(new TextDecoder().decode(bytes)));
    } catch (e) { return null; }
  }
  function codeAus(text) {
    var match = /#p=([A-Za-z0-9_-]+)/.exec(text || "");
    return match ? match[1] : "";
  }

  // ---- Schriftgröße (head.js setzt sie bereits vor dem ersten Zeichnen) ----
  var size = load(SIZE, 0);
  if (typeof size !== "number") size = 0;
  all("[data-schrift]").forEach(function (btn) {
    on(btn, function () {
      size = Math.max(0, Math.min(SIZES.length - 1, size + Number(btn.getAttribute("data-schrift"))));
      document.documentElement.style.fontSize = SIZES[size] + "%";
      save(SIZE, size);
    });
  });

  // ---- Personalisierung der Seite ----
  var v = werte(profil);
  if (profil) {
    all("[data-vorlage]").forEach(function (el) { el.textContent = fill(el.getAttribute("data-vorlage"), v); });
    all("[data-assistent]").forEach(function (el) { el.hidden = el.getAttribute("data-assistent") !== profil.assistent; });
    all("[data-profil-hinweis]").forEach(function (el) { el.hidden = true; });
    if (profil.vorname) {
      all("[data-gruss]").forEach(function (el) { el.textContent = "Schön, dass Sie da sind, " + profil.vorname + "!"; el.hidden = false; });
    }
  }
  var hilfe = helferLink(profil);
  if (hilfe) {
    all("[data-helfer]").forEach(function (a) {
      a.href = hilfe;
      a.querySelector("[data-helfer-name]").textContent = profil.helfer_name || "Ansprechperson";
      a.hidden = false;
    });
    all("[data-helfer-karte]").forEach(function (el) { el.hidden = false; });
  }

  // ---- Reihenfolge: ohne Profil alle Lektionen, sonst ohne nicht gewählte Wahl-Themen ----
  function sichtbar(l) { return !l.interesse || !profil || profil.interessen.indexOf(l.interesse) !== -1; }
  var titel = {};
  lektionen.forEach(function (l) { titel[l.id] = l.titel; });
  var order = lektionen.length
    ? lektionen.filter(sichtbar).map(function (l) { return l.id; })
    : (document.body.getAttribute("data-order") || "").split(" ").filter(Boolean);

  var done = load(DONE, []);
  if (!Array.isArray(done)) done = [];
  function isDone(id) { return done.indexOf(id) !== -1; }
  var count = order.filter(isDone).length;

  // Übersicht
  var weitereListe = document.querySelector("[data-weitere-liste]");
  all("[data-lektion]").forEach(function (li) {
    var id = li.getAttribute("data-lektion");
    if (isDone(id)) li.classList.add("erledigt");
    var pos = order.indexOf(id);
    var num = li.querySelector(".num");
    if (pos === -1 && weitereListe) {
      weitereListe.appendChild(li);
      if (num) num.textContent = "+";
    } else if (num) {
      num.textContent = String(pos + 1);
    }
  });
  if (weitereListe && weitereListe.children.length) {
    document.querySelector("[data-weitere]").hidden = false;
  }
  all("[data-modul]").forEach(function (m) { if (!m.querySelector("[data-lektion]")) m.hidden = true; });
  all("[data-fortschritt]").forEach(function (el) { el.max = order.length; el.value = count; });
  all("[data-fortschritt-text]").forEach(function (el) {
    el.textContent = count
      ? count + " von " + order.length + " Lektionen erledigt"
      : order.length + " Lektionen · jede dauert nur ein paar Minuten";
  });
  var weiter = document.querySelector("[data-weiter]");
  var stufeVon = {};
  lektionen.forEach(function (l) { stufeVon[l.id] = l.stufe; });
  var minStufe = profil && profil.erfahrung ? Math.max(0, stufenKeys.indexOf(profil.erfahrung)) : 0;
  var offen = order.filter(function (id) { return !isDone(id); });
  // Wer als Fortgeschrittener/Experte startet, bekommt zuerst Lektionen der eigenen Stufe vorgeschlagen.
  var next = offen.filter(function (id) { return stufenKeys.indexOf(stufeVon[id]) >= minStufe; })[0] || offen[0];
  if (weiter) {
    if (!next) {
      weiter.href = "nachrichten.html";
      weiter.textContent = "🎉 Alles geschafft! Zu den Nachrichten der Woche";
    } else {
      weiter.href = next + ".html";
      weiter.textContent = (count ? "▶ Weiter mit Lektion " : "▶ Los geht's mit Lektion ") +
        (order.indexOf(next) + 1) + ": " + (titel[next] || "");
    }
  }
  // Stufen: aktuelle offen, übrige eingeklappt; Fortschritt je Stufe
  var aktuelleStufe = next ? stufeVon[next] : (stufenKeys[minStufe] || "");
  all("[data-stufe]").forEach(function (det) {
    if (det.tagName !== "DETAILS") return;
    var lis = all("[data-lektion]", det);
    if (!lis.length) { det.hidden = true; return; }
    var fertig = lis.filter(function (li) { return isDone(li.getAttribute("data-lektion")); }).length;
    det.open = det.getAttribute("data-stufe") === aktuelleStufe || stufenKeys.length < 2;
    var text = det.querySelector("[data-stufe-text]");
    if (text) text.textContent = fertig + " von " + lis.length + " erledigt";
  });

  // Lektionsseite: Position und Nachbarn passend zum Profil
  all("[data-position]").forEach(function (el) {
    var pos = order.indexOf(el.getAttribute("data-position"));
    if (pos !== -1) el.textContent = "Lektion " + (pos + 1) + " von " + order.length;
    else el.textContent = "Zusatz-Lektion";
  });
  all("[data-erledigt]").forEach(function (link) {
    var id = link.getAttribute("data-erledigt");
    if (profil && lektionen.length) {
      var index = -1;
      lektionen.forEach(function (l, i) { if (l.id === id) index = i; });
      var nach = lektionen.slice(index + 1).filter(sichtbar)[0];
      var vor = lektionen.slice(0, Math.max(index, 0)).filter(sichtbar).pop();
      var hinweis = document.querySelector("[data-naechste]");
      link.href = nach ? nach.id + ".html" : "./";
      link.textContent = nach ? "✓ Erledigt – weiter" : "✓ Erledigt – zur Übersicht";
      if (hinweis) hinweis.textContent = nach ? "Als Nächstes: " + nach.titel : "Das war Ihre letzte Lektion. Herzlichen Glückwunsch!";
      var zurueck = document.querySelector("[data-zurueck]");
      if (zurueck) {
        if (vor) zurueck.href = vor.id + ".html";
        else zurueck.hidden = true;
      }
    }
    on(link, function () {
      var frisch = load(DONE, []);
      if (Array.isArray(frisch)) done = frisch;
      if (!isDone(id)) { done.push(id); save(DONE, done); }
      if (spiel) lektionFertig(id);
    });
  });
  all("[data-zuruecksetzen]").forEach(function (btn) {
    on(btn, function () {
      if (!window.confirm("Wirklich alle Lektionen wieder als „nicht erledigt“ markieren?")) return;
      done = [];
      save(DONE, done);
      btn.textContent = "✓ Zurückgesetzt";
    });
  });

  // ---- Spiel: Punkte, Level, Erfolge, Missionen (Regeln aus kurs/spiel.yaml, Stand nur lokal) ----
  var stand = null;
  var batch = null;

  function neuerStand() {
    return { xp: 0, lek: [], antw: {}, quiz: {}, perfekt: [], ueb: {}, prompts: 0, notiz: { tag: "", n: 0 },
             mis: {}, erf: {}, tage: 0, serie: 0, beste: 0, letzter: "", msg: [] };
  }
  function obj(value) { return value && typeof value === "object" && !Array.isArray(value) ? value : {}; }
  function zahl(value) { return typeof value === "number" && isFinite(value) && value >= 0 ? Math.floor(value) : 0; }
  function ids(value) {
    return Array.isArray(value) ? value.filter(function (x) { return typeof x === "string" && x.length < 80; }).slice(0, 500) : [];
  }
  // Prüft einen Spielstand aus dem Speicher oder aus einem Sicherungs-Code (nur bekannte Felder und Typen).
  function cleanStand(raw) {
    var s = neuerStand();
    raw = obj(raw);
    s.xp = zahl(raw.xp);
    s.lek = ids(raw.lek);
    s.perfekt = ids(raw.perfekt);
    s.prompts = zahl(raw.prompts);
    s.tage = zahl(raw.tage);
    s.serie = zahl(raw.serie);
    s.beste = zahl(raw.beste);
    s.letzter = /^\d{4}-\d{2}-\d{2}$/.test(raw.letzter) ? raw.letzter : "";
    Object.keys(obj(raw.antw)).slice(0, 1000).forEach(function (k) { s.antw[k] = raw.antw[k] === true; });
    Object.keys(obj(raw.quiz)).slice(0, 1000).forEach(function (k) { if (raw.quiz[k] === 1) s.quiz[k] = 1; });
    Object.keys(obj(raw.ueb)).slice(0, 500).forEach(function (k) { var r = zahl(raw.ueb[k]); if (r >= 1 && r <= 3) s.ueb[k] = r; });
    Object.keys(obj(raw.erf)).slice(0, 500).forEach(function (k) { if (typeof raw.erf[k] === "string") s.erf[k] = raw.erf[k].slice(0, 10); });
    Object.keys(obj(raw.mis)).slice(0, 500).forEach(function (k) {
      var m = obj(raw.mis[k]), r = zahl(m.r);
      if (r >= 1 && r <= 3) s.mis[k] = { r: r, n: typeof m.n === "string" ? m.n.slice(0, 400) : "", t: typeof m.t === "string" ? m.t.slice(0, 10) : "" };
    });
    var n = obj(raw.notiz);
    s.notiz = { tag: typeof n.tag === "string" ? n.tag.slice(0, 10) : "", n: zahl(n.n) };
    s.msg = Array.isArray(raw.msg) ? raw.msg.filter(function (m) { return m && typeof m.titel === "string"; }).slice(0, 20) : [];
    return s;
  }

  function datum(d) {
    function zwei(n) { return (n < 10 ? "0" : "") + n; }
    return d.getFullYear() + "-" + zwei(d.getMonth() + 1) + "-" + zwei(d.getDate());
  }
  function heute() { return datum(new Date()); }
  function gestern() { var d = new Date(); return datum(new Date(d.getFullYear(), d.getMonth(), d.getDate() - 1)); }
  function datumLesbar(iso) { var t = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso || ""); return t ? t[3] + "." + t[2] + "." + t[1] : ""; }

  function levelIndex(xp) {
    var idx = 0;
    spiel.level.forEach(function (lv, i) { if (xp >= lv.ab) idx = i; });
    return idx;
  }

  function lektionenSichtbar() { return lektionen.filter(sichtbar); }

  function zaehler() {
    var z = { xp: stand.xp, level: levelIndex(stand.xp) + 1, prompts: stand.prompts, tage: stand.tage, serie: stand.beste,
              quiz_richtig: Object.keys(stand.quiz).length, quiz_perfekt: stand.perfekt.length,
              uebungen: Object.keys(stand.ueb).length, missionen: Object.keys(stand.mis).length };
    z.rueckmeldungen = z.uebungen + z.missionen;
    z.lektionen = 0;
    var sicht = lektionenSichtbar();
    sicht.forEach(function (l) {
      if (!isDone(l.id)) return;
      z.lektionen++;
      z["lektionen_" + l.stufe] = (z["lektionen_" + l.stufe] || 0) + 1;
    });
    var module = {}, stufen = {};
    sicht.forEach(function (l) {
      module[l.modul] = module[l.modul] !== false && isDone(l.id);
      stufen[l.stufe] = stufen[l.stufe] !== false && isDone(l.id);
    });
    z.module = Object.keys(module).filter(function (k) { return module[k]; }).length;
    z.stufen = Object.keys(stufen).filter(function (k) { return stufen[k]; }).length;
    spiel.missionen.forEach(function (m) {
      if (!stand.mis[m.id]) return;
      m.tags.forEach(function (t) { z["mission_" + t] = (z["mission_" + t] || 0) + 1; });
    });
    return z;
  }

  function sichern() { save(SPIEL, stand); }

  // Andere Tabs oder zurückgeholte Seiten (bfcache) können den Stand verändert haben: vor jeder Aktion neu lesen.
  function neuLaden() {
    stand = cleanStand(load(SPIEL, null));
    var d = load(DONE, []);
    if (Array.isArray(d)) done = d;
  }

  function melde(titel, text, klasse) { stand.msg.push({ titel: titel, text: text || "", klasse: klasse || "" }); }

  var toastQueue = [];
  var toastLaeuft = false;
  function naechsterToast() {
    var box = document.querySelector("[data-toasts]");
    var m = toastQueue.shift();
    if (!m || !box || document.documentElement.classList.contains("spiel-aus")) { toastLaeuft = false; return; }
    toastLaeuft = true;
    var d = document.createElement("div");
    d.className = "toast " + (m.klasse || "");
    var strong = document.createElement("strong");
    strong.textContent = m.titel;
    d.appendChild(strong);
    if (m.text) {
      var span = document.createElement("span");
      span.textContent = m.text;
      d.appendChild(span);
    }
    var fertig = false;
    function weg() {
      if (fertig) return;
      fertig = true;
      d.remove();
      setTimeout(naechsterToast, 250);
    }
    on(d, weg);
    box.appendChild(d);
    setTimeout(weg, m.klasse === "gross" ? 5000 : 3500);
  }
  // Meldungen nacheinander zeigen, damit sie den Inhalt nicht verdecken
  function zeigeToast(m) {
    toastQueue.push(m);
    if (!toastLaeuft) naechsterToast();
  }
  function zeigeMeldungen() {
    var queue = stand.msg;
    stand.msg = [];
    sichern();
    queue.forEach(zeigeToast);
  }

  function erfolgePruefen(still) {
    var z = zaehler(), neu = true;
    while (neu) {
      neu = false;
      spiel.erfolge.forEach(function (e) {
        if (stand.erf[e.id] || !(z[e.zaehler] >= e.min)) return;
        stand.erf[e.id] = heute();
        stand.xp += e.punkte;
        neu = true;
        if (!still) melde(e.symbol + " Erfolg: " + e.titel, e.punkte ? "+" + e.punkte + " Punkte" : "", "erfolg-toast");
        z = zaehler();
      });
    }
  }

  function tagesbonus() {
    var t = heute();
    if (stand.letzter === t) return;
    stand.serie = stand.letzter === gestern() ? stand.serie + 1 : 1;
    stand.beste = Math.max(stand.beste, stand.serie);
    stand.tage++;
    stand.letzter = t;
    stand.xp += spiel.punkte.tag;
    batch.xp += spiel.punkte.tag;
    batch.gruende.push("Tagesbonus");
  }

  // Führt eine belohnte Aktion aus; danach Erfolge, Level-Aufstieg und Meldungen.
  // direkt=false: Meldungen erscheinen erst auf der nächsten Seite (z. B. beim Weiterklicken).
  function aktion(fn, direkt) {
    neuLaden();
    batch = { xp: 0, gruende: [] };
    var vorher = levelIndex(stand.xp);
    tagesbonus();
    fn();
    var xpMelden = batch.xp;
    var gruende = batch.gruende;
    erfolgePruefen(false);
    var nachher = levelIndex(stand.xp);
    if (xpMelden > 0) stand.msg.unshift({ titel: "+" + xpMelden + " Punkte", text: gruende.join(" · "), klasse: "" });
    if (nachher > vorher) {
      var lv = spiel.level[nachher];
      melde(lv.symbol + " Level " + (nachher + 1) + ": " + lv.titel + "!", "Glückwunsch – weiter so!", "gross");
    }
    sichern();
    batch = null;
    zeichne();
    if (direkt !== false) zeigeMeldungen();
  }

  function punkte(n, grund) {
    if (!(n > 0)) return;
    stand.xp += n;
    batch.xp += n;
    if (grund) batch.gruende.push(grund);
  }

  function lektionFertig(id) {
    neuLaden();
    if (stand.lek.indexOf(id) !== -1) return;
    var l = lektionen.filter(function (x) { return x.id === id; })[0];
    aktion(function () {
      stand.lek.push(id);
      punkte(spiel.punkte.lektion[l ? l.stufe : stufenKeys[0]] || 0, "Lektion erledigt");
    }, false);
  }

  function quizAntwort(lektionId, index, anzahl, richtig) {
    neuLaden();
    var key = lektionId + ":" + index;
    if (has(stand.antw, key)) return;
    aktion(function () {
      stand.antw[key] = richtig;
      if (richtig) {
        stand.quiz[key] = 1;
        punkte(spiel.punkte.quiz_richtig, "Quizfrage richtig");
      }
      var alle = true;
      for (var i = 0; i < anzahl; i++) if (stand.antw[lektionId + ":" + i] !== true) alle = false;
      if (alle && stand.perfekt.indexOf(lektionId) === -1) {
        stand.perfekt.push(lektionId);
        punkte(spiel.punkte.quiz_perfekt, "Quiz perfekt");
      }
    });
  }

  function uebungBewerten(lektionId, bewertung, mitPrompt) {
    aktion(function () {
      var erstmals = !has(stand.ueb, lektionId);
      stand.ueb[lektionId] = bewertung;
      if (!erstmals) return;
      punkte(spiel.punkte.uebung, "Übung ausprobiert");
      if (mitPrompt) stand.prompts++;
    });
  }

  function missionFertig(id, bewertung, notiz) {
    neuLaden();
    var m = spiel.missionen.filter(function (x) { return x.id === id; })[0];
    if (!m || stand.mis[id]) return;
    aktion(function () {
      stand.mis[id] = { r: bewertung, n: notiz.slice(0, 400), t: heute() };
      stand.prompts += m.prompts;
      punkte(m.xp, "Mission erledigt");
    });
  }

  function promptNotiz() {
    aktion(function () {
      stand.prompts++;
      if (stand.notiz.tag !== heute()) stand.notiz = { tag: heute(), n: 0 };
      if (stand.notiz.n < spiel.punkte.prompt_notiz_pro_tag) {
        stand.notiz.n++;
        punkte(spiel.punkte.prompt_notiz, "Prompt #" + stand.prompts);
      } else {
        melde("💬 Prompt #" + stand.prompts, "Heute gibt es keine Punkte mehr dafür – es zählt trotzdem für Erfolge.");
      }
    });
  }

  var SMILEY = { 1: "😕 Hat nicht geklappt", 2: "🙂 Ging so", 3: "😀 Hat gut geklappt" };

  function setText(selector, text) { all(selector).forEach(function (el) { el.textContent = text; }); }

  function zeichne() {
    var z = zaehler();
    var idx = z.level - 1;
    var cur = spiel.level[idx];
    var nxt = spiel.level[idx + 1];
    all("[data-chip]").forEach(function (el) { el.hidden = false; });
    setText("[data-chip-text]", "Lv " + z.level);
    setText("[data-level-symbol]", cur.symbol);
    setText("[data-level-titel]", cur.titel);
    setText("[data-level-kurz]", "Level " + z.level + " · " + cur.titel);
    setText("[data-level-nummer]", "Level " + z.level + " von " + spiel.level.length);
    setText("[data-level-text]", nxt
      ? stand.xp + " Punkte · noch " + (nxt.ab - stand.xp) + " bis Level " + (z.level + 1) + ": " + nxt.titel
      : stand.xp + " Punkte · höchstes Level erreicht!");
    all("[data-level-fortschritt]").forEach(function (p) {
      p.max = nxt ? nxt.ab - cur.ab : 1;
      p.value = nxt ? stand.xp - cur.ab : 1;
    });
    var aktiv = stand.letzter === heute() || stand.letzter === gestern();
    setText("[data-serie-text]", aktiv && stand.serie > 1
      ? "🔥 " + stand.serie + " Tage in Folge · Erfolge, Missionen und Punkte ansehen →"
      : "🏆 Erfolge, Missionen und Punkte ansehen →");
    all("[data-stat]").forEach(function (el) {
      var key = el.getAttribute("data-stat");
      el.textContent = String(key === "erfolge" ? Object.keys(stand.erf).length : (key === "serie" ? (aktiv ? stand.serie : 0) : z[key] || 0));
    });
    all("[data-erfolg]").forEach(function (card) {
      var e = spiel.erfolge.filter(function (x) { return x.id === card.getAttribute("data-erfolg"); })[0];
      if (!e) return;
      var frei = !!stand.erf[e.id];
      card.classList.toggle("frei", frei);
      card.classList.toggle("gesperrt", !frei);
      var titelEl = card.querySelector("[data-erfolg-titel]");
      var textEl = card.querySelector("[data-erfolg-beschreibung]");
      if (frei || !e.geheim) {
        titelEl.textContent = titelEl.getAttribute("data-echt");
        textEl.textContent = textEl.getAttribute("data-echt");
      }
      var bar = card.querySelector("[data-erfolg-fortschritt]");
      if (bar) bar.value = Math.min(z[e.zaehler] || 0, e.min);
      var status = card.querySelector("[data-erfolg-status]");
      if (status) {
        status.textContent = frei ? "✓ freigeschaltet am " + datumLesbar(stand.erf[e.id]) + (e.punkte ? " · +" + e.punkte + " Punkte" : "")
          : (e.geheim ? "" : Math.min(z[e.zaehler] || 0, e.min) + " von " + e.min + (e.punkte ? " · +" + e.punkte + " Punkte" : ""));
      }
    });
    // Freigeschaltete zuerst, dann nach Fortschritt, Geheime zuletzt
    all("[data-erfolge]").forEach(function (list) {
      function rang(card) {
        var e = spiel.erfolge.filter(function (x) { return x.id === card.getAttribute("data-erfolg"); })[0];
        if (stand.erf[e.id]) return -1;
        if (e.geheim) return 2;
        return 1 - Math.min(z[e.zaehler] || 0, e.min) / e.min;
      }
      all("[data-erfolg]", list)
        .map(function (card, i) { return { card: card, r: rang(card), i: i }; })
        .sort(function (a, b) { return a.r - b.r || a.i - b.i; })
        .forEach(function (x) { list.appendChild(x.card); });
    });
    all("[data-level-zeile]").forEach(function (li) {
      li.classList.toggle("aktuell", Number(li.getAttribute("data-level-zeile")) === z.level);
    });
    var rest = Math.max(0, spiel.punkte.prompt_notiz_pro_tag - (stand.notiz.tag === heute() ? stand.notiz.n : 0));
    setText("[data-prompt-text]", "Bisher " + stand.prompts + " Prompt" + (stand.prompts === 1 ? "" : "s") + " gemeldet. Heute noch " +
      rest + " Eintr" + (rest === 1 ? "ag" : "äge") + " mit Punkten.");
  }

  function spielSeite() {
    // Lektion: Vorschau der Punkte
    var lektionEl = document.querySelector("[data-lektion-id]");
    all("[data-xp-hinweis]").forEach(function (el) {
      var id = lektionEl ? lektionEl.getAttribute("data-lektion-id") : "";
      var n = spiel.punkte.lektion[el.getAttribute("data-stufe")] || 0;
      if (id && stand.lek.indexOf(id) === -1 && n) {
        el.textContent = "⭐ Für diese Lektion: +" + n + " Punkte";
        el.hidden = false;
      }
    });
    // Übungs-Rückmeldung
    all("[data-uebung]").forEach(function (box) {
      var id = box.getAttribute("data-uebung");
      var ok = box.querySelector("[data-uebung-ok]");
      var buttons = all("[data-bewertung]", box);
      function zeige() {
        var r = stand.ueb[id];
        buttons.forEach(function (b) { b.classList.toggle("gewaehlt", Number(b.getAttribute("data-bewertung")) === r); });
        if (r) { ok.textContent = "✓ Danke für die Rückmeldung: " + SMILEY[r]; ok.hidden = false; }
      }
      buttons.forEach(function (b) {
        on(b, function () {
          uebungBewerten(id, Number(b.getAttribute("data-bewertung")), box.hasAttribute("data-prompt"));
          zeige();
        });
      });
      zeige();
    });
    // Missionen
    all("[data-mission]").forEach(function (det) {
      var id = det.getAttribute("data-mission");
      var form = det.querySelector("[data-mission-form]");
      var fertig = det.querySelector("[data-mission-fertig]");
      var erledigt = det.querySelector("[data-mission-erledigt]");
      var status = det.querySelector("[data-mission-status]");
      var gewaehlt = 0;
      function zeigeErledigt() {
        var m = stand.mis[id];
        det.classList.add("erledigt");
        form.hidden = true;
        status.textContent = " · ✓ erledigt";
        erledigt.textContent = "✓ Erledigt am " + datumLesbar(m.t) + " – " + SMILEY[m.r] + (m.n ? "\nNotiz: " + m.n : "");
        erledigt.style.whiteSpace = "pre-wrap";
        erledigt.hidden = false;
      }
      if (stand.mis[id]) { zeigeErledigt(); return; }
      var buttons = all("[data-bewertung]", det);
      buttons.forEach(function (b) {
        on(b, function () {
          gewaehlt = Number(b.getAttribute("data-bewertung"));
          buttons.forEach(function (x) { x.classList.toggle("gewaehlt", x === b); });
          fertig.disabled = false;
        });
      });
      on(fertig, function () {
        if (!gewaehlt) return;
        var feld = det.querySelector('[name="notiz"]');
        missionFertig(id, gewaehlt, feld ? feld.value.trim() : "");
        zeigeErledigt();
      });
    });
    all("[data-prompt-notiz]").forEach(function (b) { on(b, promptNotiz); });

    // Sicherung
    var status = document.querySelector("[data-sicherung-status]");
    function sagt(text) { if (status) { status.textContent = text; status.hidden = false; } }
    all("[data-sichern]").forEach(function (b) {
      on(b, function () {
        var code = "KK1." + encode({ s: JSON.stringify(stand), d: JSON.stringify(done) });
        kopieren(code, null, function () { sagt("✓ Code kopiert. Auf dem anderen Gerät hier einsetzen."); });
      });
    });
    all("[data-wiederherstellen]").forEach(function (b) {
      on(b, function () {
        var feld = document.querySelector("[data-wiederherstellen-feld]");
        var text = (feld ? feld.value : "").trim();
        var match = /^KK1\.([A-Za-z0-9_-]+)$/.exec(text);
        var payload = null;
        try {
          if (match) {
            var b64 = match[1].replace(/-/g, "+").replace(/_/g, "/");
            while (b64.length % 4) b64 += "=";
            var bin = atob(b64), bytes = new Uint8Array(bin.length);
            for (var i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
            payload = JSON.parse(new TextDecoder().decode(bytes));
          }
        } catch (e) { payload = null; }
        if (!payload) { sagt("Das ist kein gültiger Spielstand-Code."); return; }
        var neu, erledigt;
        try { neu = cleanStand(JSON.parse(payload.s)); erledigt = ids(JSON.parse(payload.d)); } catch (e) { sagt("Der Code ist beschädigt."); return; }
        if (!window.confirm("Aktuellen Spielstand und Lektions-Häkchen durch den Code ersetzen?")) return;
        neu.msg = [];
        stand = neu;
        done = erledigt;
        save(DONE, done);
        sichern();
        location.reload();
      });
    });
    all("[data-spiel-zuruecksetzen]").forEach(function (b) {
      on(b, function () {
        if (!window.confirm("Punkte, Level, Erfolge und Missions-Notizen wirklich löschen? Die Lektions-Häkchen bleiben.")) return;
        stand = neuerStand();
        sichern();
        location.reload();
      });
    });
  }

  if (spiel) {
    var gespeichert = load(SPIEL, null);
    stand = cleanStand(gespeichert);
    // Erster Start mit Spiel: bereits erledigte Lektionen still nachrechnen. Nach einem Zurücksetzen nicht erneut.
    if (gespeichert === null) {
      done.forEach(function (id) {
        var l = lektionen.filter(function (x) { return x.id === id; })[0];
        if (!l || stand.lek.indexOf(id) !== -1) return;
        stand.lek.push(id);
        stand.xp += spiel.punkte.lektion[l.stufe] || 0;
      });
      erfolgePruefen(true);
      sichern();
    }
    zeichne();
    spielSeite();
    zeigeMeldungen();
    window.addEventListener("pageshow", function (event) {
      if (!event.persisted) return;
      neuLaden();
      zeichne();
      zeigeMeldungen();
    });
  }

  // ---- Quiz ----
  all("[data-frage]").forEach(function (box, boxIndex, boxes) {
    var right = Number(box.getAttribute("data-richtig"));
    var buttons = all("button[data-antwort]", box);
    var feedback = box.querySelector("[data-rueckmeldung]");
    buttons.forEach(function (btn) {
      on(btn, function () {
        var chosen = Number(btn.getAttribute("data-antwort"));
        buttons.forEach(function (b) {
          b.disabled = true;
          if (Number(b.getAttribute("data-antwort")) === right) b.classList.add("richtig");
        });
        if (chosen !== right) btn.classList.add("falsch");
        feedback.querySelector("[data-ergebnis]").textContent = chosen === right ? "✓ Richtig!" : "✗ Nicht ganz.";
        feedback.hidden = false;
        var lessonEl = document.querySelector("[data-lektion-id]");
        if (spiel && lessonEl) quizAntwort(lessonEl.getAttribute("data-lektion-id"), boxIndex, boxes.length, chosen === right);
      });
    });
  });

  // ---- Frage für die KI-App kopieren ----
  function kopieren(text, source, ok) {
    function fallback() {
      if (!source) return;
      var range = document.createRange();
      range.selectNodeContents(source);
      var selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      try { document.execCommand("copy"); ok(); } catch (e) {}
    }
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(ok, fallback);
    else fallback();
  }
  all("[data-kopieren]").forEach(function (btn) {
    var label = btn.textContent;
    on(btn, function () {
      var source = document.getElementById(btn.getAttribute("data-kopieren"));
      kopieren(source ? source.textContent.trim() : "", source, function () {
        btn.textContent = "✓ Kopiert – jetzt in " + v.assistent + " einsetzen";
        setTimeout(function () { btn.textContent = label; }, 5000);
      });
    });
  });

  // ---- Vorlesen mit der Sprachausgabe des Geräts ----
  var audio = document.querySelector("audio");
  var synth = window.speechSynthesis;
  // Emojis würden sonst mit Namen vorgelesen ("Glühbirne").
  var EMOJI = /[\u{1F000}-\u{1FAFF}\u{2190}-\u{21FF}\u{2300}-\u{27BF}\u{2B00}-\u{2BFF}\u{FE0F}]/gu;
  all("[data-vorlesen]").forEach(function (btn) {
    if (!synth || !window.SpeechSynthesisUtterance) { btn.hidden = true; return; }
    var label = btn.textContent;
    function reset() { btn.textContent = label; }
    on(btn, function () {
      if (synth.speaking) { synth.cancel(); reset(); return; }
      if (audio && !audio.paused) audio.pause();
      var parts = [];
      all(btn.getAttribute("data-vorlesen")).forEach(function (root) {
        all("h1, h2, h3, p, li, blockquote", root).forEach(function (el) {
          if (el.closest("details, button, [hidden]")) return;
          var text = el.textContent.replace(EMOJI, "").replace(/\s+/g, " ").trim();
          if (text) parts.push(text);
        });
      });
      var voices = synth.getVoices().filter(function (vo) { return /^de([-_]|$)/i.test(vo.lang); });
      parts.forEach(function (text, i) {
        var u = new SpeechSynthesisUtterance(text);
        u.lang = "de-DE";
        u.rate = 0.9;
        if (voices.length) u.voice = voices[0];
        if (i === parts.length - 1) { u.onend = reset; u.onerror = reset; }
        synth.speak(u);
      });
      btn.textContent = "⏹ Vorlesen stoppen";
    });
  });
  if (audio && synth) {
    audio.addEventListener("play", function () { if (synth.speaking) synth.cancel(); });
  }

  // Sperrbildschirm: Titel und Icon statt Dateiname
  if (audio && "mediaSession" in navigator && window.MediaMetadata) {
    navigator.mediaSession.metadata = new MediaMetadata({
      title: audio.getAttribute("data-title") || document.title,
      artist: "KI-Kompass",
      artwork: [{ src: "icon-512.png", sizes: "512x512", type: "image/png" }]
    });
  }

  // ---- Profilseite ----
  var form = document.querySelector("[data-profil]");
  if (form) {
    var field = function (name) { return form.querySelector('[name="' + name + '"]'); };
    var lesen = function () {
      var p = {};
      TEXT_FIELDS.forEach(function (f) { if (field(f)) p[f] = field(f).value; });
      var a = form.querySelector('[name="assistent"]:checked');
      p.assistent = a ? a.value : standard;
      var e = form.querySelector('[name="erfahrung"]:checked');
      p.erfahrung = e ? e.value : "";
      var sp = form.querySelector('[name="spiel_an"]');
      p.spiel = sp && !sp.checked ? "aus" : "";
      p.interessen = all('[name="interessen"]:checked', form).map(function (el) { return el.value; });
      return clean(p);
    };
    var schreiben = function (p) {
      TEXT_FIELDS.forEach(function (f) { if (field(f)) field(f).value = p[f] || (f === "helfer_weg" ? "whatsapp" : ""); });
      all('[name="assistent"]', form).forEach(function (el) { el.checked = el.value === p.assistent; });
      all('[name="erfahrung"]', form).forEach(function (el) { el.checked = el.value === p.erfahrung; });
      all('[name="spiel_an"]', form).forEach(function (el) { el.checked = p.spiel !== "aus"; });
      all('[name="interessen"]', form).forEach(function (el) { el.checked = p.interessen.indexOf(el.value) !== -1; });
    };
    var fehler = form.querySelector("[data-fehler]");
    var pruefen = function (p) {
      var bad = p.helfer_kontakt && !helferLink(p);
      fehler.textContent = bad ? (p.helfer_weg === "mail"
        ? "Bitte eine gültige E-Mail-Adresse eingeben."
        : "Bitte eine gültige Handynummer eingeben, z. B. 0170 1234567 oder +43 660 1234567.") : "";
      fehler.hidden = !bad;
      return !bad;
    };
    var uebernehmen = function (p, statusEl) {
      schreiben(p);
      document.querySelector("[data-import-hinweis]").hidden = false;
      if (statusEl) { statusEl.textContent = "✓ Profil eingesetzt – bitte prüfen und speichern."; statusEl.hidden = false; }
      window.scrollTo(0, 0);
    };

    var imported = decode(codeAus(location.hash));
    if (imported) uebernehmen(imported);
    else if (profil) schreiben(profil);

    on(form.querySelector("[data-speichern]"), function () {
      var p = lesen();
      if (!pruefen(p)) return;
      if (!save(PROFIL, p)) { fehler.textContent = "Speichern hat nicht geklappt (privates Surfen?)."; fehler.hidden = false; return; }
      if (location.hash && history.replaceState) history.replaceState(null, "", location.pathname);
      document.querySelector("[data-import-hinweis]").hidden = true;
      form.querySelector("[data-gespeichert]").hidden = false;
    });

    on(form.querySelector("[data-link-teilen]"), function () {
      var p = lesen();
      if (!pruefen(p)) return;
      var url = location.origin + location.pathname + "#p=" + encode(p);
      var status = form.querySelector("[data-link-status]");
      var text = "Ich habe den KI-Kompass für dich eingerichtet: Link in Safari öffnen, prüfen und auf „Speichern“ tippen.";
      var copied = function () { status.textContent = "✓ Link kopiert. Fügen Sie ihn in eine Nachricht ein."; status.hidden = false; };
      if (navigator.share) {
        navigator.share({ title: "KI-Kompass", text: text, url: url }).catch(function () {});
      } else {
        kopieren(url, null, copied);
      }
    });

    var einfuegen = form.querySelector("[data-einfuegen]");
    var einfuegenStatus = form.querySelector("[data-einfuegen-status]");
    on(einfuegen, function () {
      var fail = function (msg) { einfuegenStatus.textContent = msg; einfuegenStatus.hidden = false; };
      if (!navigator.clipboard || !navigator.clipboard.readText) {
        fail("Ihr Gerät erlaubt das Einsetzen hier nicht. Öffnen Sie den Link bitte direkt.");
        return;
      }
      navigator.clipboard.readText().then(function (text) {
        var p = decode(codeAus(text));
        if (p) uebernehmen(p, einfuegenStatus);
        else fail("In der Zwischenablage ist kein Profil-Link. Bitte den Link erst kopieren.");
      }, function () { fail("Einsetzen wurde nicht erlaubt. Bitte noch einmal versuchen und „Einsetzen“ bestätigen."); });
    });

    on(form.querySelector("[data-profil-loeschen]"), function () {
      if (!window.confirm("Profil wirklich löschen? Ihr Lernfortschritt bleibt erhalten.")) return;
      try { localStorage.removeItem(PROFIL); } catch (e) {}
      location.replace(location.pathname);
    });
  }

  // ---- Hinweis "Zum Home-Bildschirm" nur auf iPhone/iPad in Safari ----
  var hint = document.querySelector("[data-installhinweis]");
  var standalone = window.navigator.standalone === true ||
    (window.matchMedia && window.matchMedia("(display-mode: standalone)").matches);
  var ios = /iPhone|iPad|iPod/.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
  if (hint && ios && !standalone && !load(HINT, false)) {
    hint.hidden = false;
    on(hint.querySelector("button"), function () { save(HINT, true); hint.hidden = true; });
  }

  // ---- Neuen Stand nachladen (Homescreen-Apps werden oft aus dem Hintergrund fortgesetzt) ----
  var meta = document.querySelector('meta[name="kompass-version"]');
  if (!meta || !window.fetch || form) return;
  var current = meta.getAttribute("content");
  var KEY = "kompass-reload-target";
  var lastCheck = 0;
  function busy() { return (audio && !audio.paused) || (synth && synth.speaking); }
  function check() {
    var now = Date.now();
    if (now - lastCheck < 30000 || busy()) return;
    lastCheck = now;
    fetch("version.json?t=" + now, { cache: "no-store" })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (data) {
        var latest = data && data.version;
        if (typeof latest !== "string" || latest <= current || busy()) return;
        var attempted = null;
        try { attempted = sessionStorage.getItem(KEY); } catch (e) { return; }
        if (attempted === latest) return;
        try { sessionStorage.setItem(KEY, latest); } catch (e) { return; }
        // Neue URL umgeht den HTTP-Cache von GitHub Pages (max-age=600).
        location.replace(location.pathname + "?v=" + encodeURIComponent(latest));
      })
      .catch(function () {});
  }
  window.addEventListener("pageshow", function (event) {
    if (event.persisted) { lastCheck = 0; check(); }
  });
  document.addEventListener("visibilitychange", function () {
    if (document.visibilityState === "visible") check();
  });
  check();
})();
