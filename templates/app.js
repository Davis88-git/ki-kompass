(function () {
  "use strict";
  var DONE = "kompass-fertig";
  var SIZE = "kompass-schrift";
  var HINT = "kompass-hinweis-weg";
  var SIZES = [100, 112, 125, 140, 160];

  function load(key, fallback) {
    try {
      var raw = localStorage.getItem(key);
      return raw === null ? fallback : JSON.parse(raw);
    } catch (e) { return fallback; }
  }
  function save(key, value) {
    try { localStorage.setItem(key, JSON.stringify(value)); } catch (e) {}
  }
  function all(selector, root) {
    return Array.prototype.slice.call((root || document).querySelectorAll(selector));
  }
  function on(el, handler) { el.addEventListener("click", handler); }

  // Speicher möglichst vor dem automatischen Aufräumen durch den Browser schützen.
  if (navigator.storage && navigator.storage.persist) {
    try { navigator.storage.persist(); } catch (e) {}
  }

  // Schriftgröße (head.js setzt sie bereits vor dem ersten Zeichnen)
  var size = load(SIZE, 0);
  if (typeof size !== "number") size = 0;
  all("[data-schrift]").forEach(function (btn) {
    on(btn, function () {
      size = Math.max(0, Math.min(SIZES.length - 1, size + Number(btn.getAttribute("data-schrift"))));
      document.documentElement.style.fontSize = SIZES[size] + "%";
      save(SIZE, size);
    });
  });

  // Fortschritt: nur lokal auf diesem Gerät
  var done = load(DONE, []);
  if (!Array.isArray(done)) done = [];
  function isDone(id) { return done.indexOf(id) !== -1; }
  var order = (document.body.getAttribute("data-order") || "").split(" ").filter(Boolean);
  var count = order.filter(isDone).length;

  all("[data-lektion]").forEach(function (el) {
    if (isDone(el.getAttribute("data-lektion"))) el.classList.add("erledigt");
  });
  all("[data-fortschritt]").forEach(function (el) { el.value = count; });
  all("[data-fortschritt-text]").forEach(function (el) {
    if (count) el.textContent = count + " von " + order.length + " Lektionen erledigt";
  });
  var weiter = document.querySelector("[data-weiter]");
  if (weiter) {
    var next = order.filter(function (id) { return !isDone(id); })[0];
    if (!next) {
      weiter.href = "nachrichten.html";
      weiter.textContent = "🎉 Alles geschafft! Zu den Nachrichten der Woche";
    } else {
      var item = document.querySelector('[data-lektion="' + next + '"]');
      weiter.href = next + ".html";
      weiter.textContent = (count ? "▶ Weiter mit " : "▶ Los geht's mit ") + (item ? item.getAttribute("data-label") : "der nächsten Lektion");
    }
  }
  all("[data-erledigt]").forEach(function (link) {
    on(link, function () {
      var id = link.getAttribute("data-erledigt");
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

  // Quiz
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

  // Frage für ChatGPT kopieren
  all("[data-kopieren]").forEach(function (btn) {
    var label = btn.textContent;
    on(btn, function () {
      var source = document.getElementById(btn.getAttribute("data-kopieren"));
      var text = source ? source.textContent.trim() : "";
      function ok() {
        btn.textContent = "✓ Kopiert – jetzt in ChatGPT einsetzen";
        setTimeout(function () { btn.textContent = label; }, 5000);
      }
      function fallback() {
        var range = document.createRange();
        range.selectNodeContents(source);
        var selection = window.getSelection();
        selection.removeAllRanges();
        selection.addRange(range);
        try { document.execCommand("copy"); ok(); } catch (e) {}
      }
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(ok, fallback);
      } else {
        fallback();
      }
    });
  });

  // Vorlesen mit der Sprachausgabe des iPhones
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
          if (el.closest("details, button")) return;
          var text = el.textContent.replace(EMOJI, "").replace(/\s+/g, " ").trim();
          if (text) parts.push(text);
        });
      });
      var voices = synth.getVoices().filter(function (v) { return /^de([-_]|$)/i.test(v.lang); });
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

  // Hinweis "Zum Home-Bildschirm" nur auf iPhone/iPad in Safari
  var hint = document.querySelector("[data-installhinweis]");
  var standalone = window.navigator.standalone === true ||
    (window.matchMedia && window.matchMedia("(display-mode: standalone)").matches);
  var ios = /iPhone|iPad|iPod/.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
  if (hint && ios && !standalone && !load(HINT, false)) {
    hint.hidden = false;
    on(hint.querySelector("button"), function () { save(HINT, true); hint.hidden = true; });
  }

  // Neuen Stand nachladen (Homescreen-Apps werden oft aus dem Hintergrund fortgesetzt)
  var meta = document.querySelector('meta[name="kompass-version"]');
  if (!meta || !window.fetch) return;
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
