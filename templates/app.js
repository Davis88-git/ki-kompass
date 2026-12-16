(function () {
  "use strict";
  var DONE = "kompass-fertig";
  var SIZE = "kompass-schrift";
  var HINT = "kompass-hinweis-weg";
  var PROFIL = "kompass-profil";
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
      var p = clean({
        assistent: a ? a.value : standard,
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
  if (weiter) {
    var next = order.filter(function (id) { return !isDone(id); })[0];
    if (!next) {
      weiter.href = "nachrichten.html";
      weiter.textContent = "🎉 Alles geschafft! Zu den Nachrichten der Woche";
    } else {
      weiter.href = next + ".html";
      weiter.textContent = (count ? "▶ Weiter mit Lektion " : "▶ Los geht's mit Lektion ") +
        (order.indexOf(next) + 1) + ": " + (titel[next] || "");
    }
  }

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
      if (!isDone(id)) { done.push(id); save(DONE, done); }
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

  // ---- Quiz ----
  all("[data-frage]").forEach(function (box) {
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
      p.interessen = all('[name="interessen"]:checked', form).map(function (el) { return el.value; });
      return clean(p);
    };
    var schreiben = function (p) {
      TEXT_FIELDS.forEach(function (f) { if (field(f)) field(f).value = p[f] || (f === "helfer_weg" ? "whatsapp" : ""); });
      all('[name="assistent"]', form).forEach(function (el) { el.checked = el.value === p.assistent; });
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
