/* Worlds live page (wh-worlds-sim). Renders everything from data.json (build_site.py), re-reads it every minute without
   reloading the page, and runs the round clock every second. Language follows the browser, theme follows the OS; the
   game of the event (data.json event.game) picks its texts (I18N_GAME in i18n.js). */
(function () {
  "use strict";
  var lang = /^(cs|sk)/i.test(navigator.language || "") ? "cs" : "en";
  var L = window.I18N[lang];
  document.documentElement.lang = lang;
  // the page's folder keeps its own visitor settings (all events share whstats.com's storage)
  var STORE = (location.pathname.split("/").filter(Boolean)[0] || "worlds") + ".";
  var TABS = ["now", "stats", "warbands", "countries", "players"];
  var WB_COLOR = { "elathain's soulraid": "var(--c2)", "wurmspat": "var(--c1)", "thorns of the briar queen": "var(--c4)",
    "jaws of itzl": "var(--c3)", "shadeborn": "#8e7cc3", "mollog's mob": "var(--c-gold)", "emberwatch": "var(--c5)",
    "ironsoul's condemnors": "#3ec1c9", "kurnoth's heralds": "#7bb661", "spiteclaw's swarm": "#b5651d",
    "zarbag's gitz": "#9bbf2a", "skittershank's clawpack": "#c48b9f", "gnarlspirit pack": "#6fa8dc", "grymwatch": "#d4a373" };
  var TIER_NO = { A: 1, B: 2, C: 3, D: 4 };   // BCP shows the tiers as numbers (A = 1 … D = 4)
  var TIER = { A: "var(--c-gold)", B: "var(--c2)", C: "var(--c1)", D: "var(--c4)" };
  var REFRESH = 60000;
  var D = null, P = {}, tab = "now", openWb = null, openCountry = null, selPlayer = null;
  var sortKey = "rank", sortDir = 1, search = "", groupFilter = 0, bracketCentered = false, lastOk = 0;

  // ---------- helpers ----------
  function t(key, vars) {
    var s = L[key];
    if (s === undefined) return key;
    return String(s).replace(/\{(\w+)\}/g, function (_, k) { return vars && vars[k] !== undefined ? vars[k] : ""; });
  }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function nf(x, d) { return Number(x).toLocaleString(L.locale, { minimumFractionDigits: d || 0, maximumFractionDigits: d || 0 }); }
  function pct(x, d) { return x == null ? "–" : nf(100 * x, d || 0) + (lang === "cs" ? " %" : "%"); }
  // chance to qualify from the group: 100 % / 0 % only when certain (p.clinch), otherwise capped at 99 % and "<1 %"
  function advPct(p) {
    if (p.clinch) return pct(p.clinch === "in" ? 1 : 0);
    if (p.pBracket < 0.005) return "&lt;" + pct(0.01);
    return pct(Math.min(p.pBracket, 0.99));
  }
  function byNum(a, b) { return a - b; }       // group numbers are object keys (strings): 2 before 10
  function eventDates(ds) {                    // ["2026-12-03", "2026-12-06"] → "3.–6. 12. 2026" / "3–6 Dec 2026"
    if (!ds) return "";
    var a = ds[0].split("-").map(Number), b = ds[1].split("-").map(Number);
    if (lang === "cs") return a[2] + "." + (a[1] !== b[1] ? " " + a[1] + "." : "") + "–" + b[2] + ". " + b[1] + ". " + b[0];
    return a[2] + (a[1] !== b[1] ? " " + L.months[a[1] - 1] : "") + "–" + b[2] + " " + L.months[b[1] - 1] + " " + b[0];
  }
  function plural(n, forms) { return (n === 1 ? forms[0] : (n >= 2 && n <= 4 && lang === "cs" ? forms[1] : forms[2])).replace("{n}", nf(n)); }
  function wbColor(k) { return WB_COLOR[k] || "#6b6b72"; }
  function sw(k, extra) { return '<i class="sw" style="background:' + wbColor(k) + (extra || "") + '"></i>'; }
  // surname for the card; a "surname" that is only digits or only two capitals ("PincelFalso 123", "Alejandro SH") is part
  // of a nickname, so the first part is shown instead; a one-letter surname keeps the whole name
  // 'The ' of a warband name is dropped where the whole name does not fit (fitWarbands)
  var THE = '<span class="the">The </span>';
  function wbHtml(name) { return esc(name).replace(/^The /, THE); }
  function short(name) {
    var p = String(name).split(" "), last = p.slice(1).join(" ");
    if (p.length > 1 && /^[A-Za-z]\.?$/.test(last)) return name;   // a one-letter surname ("Isaac C") is shown with the first name
    return p.length > 1 && !/^(\d+|[A-Z]{2})$/.test(last) ? last : p[0];
  }
  function pn(id, label) { var p = P[id]; return p ? '<a class="pn" href="#players/' + esc(id) + '" title="' + esc(p.name) + '">' + esc(label || p.name) + "</a>" : ""; }
  function cc(p) { return p.country ? '<span class="cc">' + esc(p.country) + "</span>" : ""; }
  function rec(w, d, l) { return w + "–" + d + "–" + l; }
  function sign(x, d) { return (x > 0 ? "+" : x < 0 ? "−" : "") + nf(Math.abs(x), d || 0); }
  function led(title, right, cls) { return '<div class="led' + (cls || "") + '"><span>' + title + "</span>" + (right != null ? "<b>" + right + "</b>" : "") + "</div>"; }
  function panel(inner, extra, cls) { return '<section class="panel' + (cls ? " " + cls : "") + '"' + (extra || "") + ">" + inner + "</section>"; }
  var ICON_HIT = '<circle cx="8" cy="8" r="7" fill="var(--c1)"></circle><path d="M4.5 8.2 7 10.6 11.6 5.6" fill="none" stroke="#fff" stroke-width="2"></path>';
  var ICON_MISS = '<circle cx="8" cy="8" r="7" fill="var(--c5)"></circle><path d="M5.2 5.2 10.8 10.8M10.8 5.2 5.2 10.8" fill="none" stroke="#fff" stroke-width="2"></path>';
  function icon(hit, cls) { return '<svg class="' + cls + '" viewBox="0 0 16 16" role="img" aria-label="' + (hit ? t("hit") : t("miss")) + '">' + (hit ? ICON_HIT : ICON_MISS) + "</svg>"; }
  function isBracket() { return D.phase === "bracket" || (D.phase === "done" && D.currentRound > D.event.groupRounds); }
  function roundsPlayed() { var r = 0; D.cards.forEach(function (c) { if (c.done && c.round > r) r = c.round; }); return r; }

  // ---------- data loading ----------
  function load() {
    var live = document.getElementById("live");
    live.classList.add("loading");
    document.getElementById("live-text").textContent = t("loading");
    fetch("data.json?t=" + Date.now(), { cache: "no-store" }).then(function (r) {
      if (!r.ok) throw new Error(r.status);
      return r.json();
    }).then(function (d) {
      D = d; P = {}; hayCache = {};
      L = Object.assign({}, window.I18N[lang], ((window.I18N_GAME || {})[d.event.game] || {})[lang] || {});
      d.players.forEach(function (p) { P[p.id] = p; });
      lastOk = Date.now();
      document.getElementById("loading").hidden = true;
      render();
    }).catch(function () {
      if (!D) document.getElementById("loading").textContent = t("loadError");
    }).then(function () {
      live.classList.remove("loading");
      showUpdated();
    });
  }
  function showUpdated() {
    if (!D) return;
    var g = new Date(D.generated);
    var time = g.toLocaleTimeString(L.locale, { hour: "2-digit", minute: "2-digit", second: "2-digit" });
    var stale = Date.now() - g.getTime() > 5 * 60000;
    var live = document.getElementById("live");
    live.classList.toggle("stale", stale);
    document.getElementById("live-text").textContent = t(stale ? "stale" : "updated", { time: time });
  }

  // ---------- routing ----------
  function route() {
    var h = (location.hash || "").replace(/^#/, "");
    var parts = h.split("/");
    tab = TABS.indexOf(parts[0]) >= 0 ? parts[0] : "now";
    if (tab === "players" && parts[1]) selPlayer = decodeURIComponent(parts[1]);
    if (D) render();
  }
  function renderTabs() {
    document.getElementById("tabs").innerHTML = TABS.map(function (k) {
      return '<a href="#' + k + '"' + (k === tab ? ' class="on" aria-current="page"' : "") + ">" + esc(L.tabs[k]) + "</a>";
    }).join("");
  }

  // ---------- render ----------
  function render() {
    var groups = {};
    D.players.forEach(function (p) { if (p.group) groups[p.group] = 1; });
    var sub = esc(t("subtitle", { place: D.event.place || "", dates: eventDates(D.event.dates),
      players: plural(D.players.length, L.players_n), groups: plural(Object.keys(groups).length, L.groups_n) }));
    if (D.event.url) sub = sub.replace(/BCP$/, '<a href="' + esc(D.event.url) + '" target="_blank" rel="noopener">BCP</a>');
    document.getElementById("subtitle").innerHTML = sub;
    document.getElementById("ext-text").textContent = t("ext");
    document.getElementById("footer").innerHTML = L.footer;
    renderTabs();
    TABS.forEach(function (k) { document.getElementById("tab-" + k).hidden = k !== tab; });
    var el = document.getElementById("tab-" + tab);
    var focus = document.activeElement && document.activeElement.id;
    var inField = focus === "search" || (focus && focus.indexOf("q-") === 0), caret = inField ? document.activeElement.selectionStart : null;
    var bw = document.getElementById("bwrap"), bscroll = bw ? bw.scrollLeft : null;
    el.innerHTML = ({ now: renderNow, stats: renderStats, warbands: renderWarbands, countries: renderCountries, players: renderPlayers })[tab]();
    if (inField) { var s = document.getElementById(focus); if (s) { s.focus(); s.setSelectionRange(caret, caret); } }
    bw = document.getElementById("bwrap");
    if (bw && bscroll != null && bracketCentered) bw.scrollLeft = bscroll;
    if (tab === "now") { tick(); centerBracket(); fitGroupTitles(); }
    else updateMini();
    fitWarbands();
    fitStatus();
    if (tab === "stats") fitOdds();
  }
  // a group panel too narrow for "Skupina 1" + "24 hráčů" (iPad landscape; depends on the font) shows "Sk. 1"
  function fitGroupTitles() {
    Array.prototype.forEach.call(document.querySelectorAll(".g4 > .panel"), function (p) {
      // the word for the wins needed to advance only where the line does not wrap with it
      var info = p.querySelector(".ginfo");
      if (info) {
        info.classList.remove("nowins");
        if (info.getBoundingClientRect().height > 1.5 * parseFloat(getComputedStyle(info).lineHeight)) info.classList.add("nowins");
      }
      // a chance too wide for its column ('100 %') gets a narrower gap and padding
      Array.prototype.forEach.call(p.querySelectorAll(".g4r .pct"), function (c) {
        c.classList.remove("tight");
        var text = document.createRange(), st = getComputedStyle(c);
        text.selectNodeContents(c);
        if (text.getBoundingClientRect().width > c.getBoundingClientRect().width - parseFloat(st.paddingLeft) - parseFloat(st.paddingRight)) c.classList.add("tight");
      });
      p.classList.remove("narrow");
      var s = p.querySelector(".led > span"), long = s && s.querySelector(".long");
      if (!long) return;
      // fractional widths: scrollWidth is rounded, and Safari draws "…" already for an overflow below one pixel
      var text = document.createRange();
      text.selectNodeContents(long);
      if (text.getBoundingClientRect().width > s.getBoundingClientRect().width - 0.5) p.classList.add("narrow");
    });
  }
  function fitWarbands() {
    var all = document.querySelectorAll(".the"), boxes = [];
    Array.prototype.forEach.call(all, function (el) { el.classList.remove("off"); });
    Array.prototype.forEach.call(all, function (el) {          // measure everything first, then change
      var box = el.closest(".wbn, .pl small, .ell, .tile .sub");
      if (!box) return;
      var text = document.createRange();
      text.selectNodeContents(box);
      if (text.getBoundingClientRect().width > box.getBoundingClientRect().width + 0.1) boxes.push(el);
    });
    boxes.forEach(function (el) { el.classList.add("off"); });
  }
  // "hraje se" too wide for the board of a table (narrow bracket cards) gets smaller until it fits on one line
  function fitStatus() {
    Array.prototype.forEach.call(document.querySelectorAll(".tcard.playing .board .st"), function (el) {
      el.style.fontSize = "";
      var board = el.parentNode, text = document.createRange(), size = parseFloat(getComputedStyle(el).fontSize);
      text.selectNodeContents(el);
      while (size > 6 && text.getBoundingClientRect().width > board.clientWidth - 4) el.style.fontSize = (size -= 0.25) + "px";
    });
  }
  function refit() { if (tab === "now") fitGroupTitles(); fitWarbands(); fitStatus(); if (tab === "stats") fitOdds(); }
  window.addEventListener("resize", refit);
  document.addEventListener("visibilitychange", refit);   // a page rendered while hidden had nothing to measure

  // ---------- the round clock ----------
  function clockHtml() {
    var segs = "";
    for (var i = 1; i <= D.event.rounds; i++) {
      if (i === D.event.groupRounds + 1) segs += '<i class="gap"></i>';
      segs += '<i data-r="' + i + '"></i>';
    }
    return '<section class="clock" aria-label="clock"><div class="what"><span class="lbl" id="clock-lbl"></span>' +
      '<span class="lbl2" id="clock-lbl2"></span></div><div class="time" id="clock-time"></div>' +
      '<div class="rounds"><div class="rsegs">' + segs + '</div><div class="rlabels"><span>' + esc(t("groups_label", { g: D.event.groupRounds })) +
      "</span><span>" + esc(t("bracket_label", { b: D.event.rounds - D.event.groupRounds })) + "</span></div></div></section>";
  }
  function fmtDur(ms) {
    var s = Math.max(0, Math.floor(ms / 1000)), h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60, x = s % 60;
    function z(n) { return (n < 10 ? "0" : "") + n; }
    return (h ? h + ":" : "") + z(m) + ":" + z(x);
  }
  function roundLabel(r) {
    var G = D.event.groupRounds, B = D.event.bracketRounds;
    if (r <= G) return t("round_group", { r: r });
    var k = r - G;
    if (k === B) return t("round_final");
    if (k === B - 1) return t("round_semi");
    return t("round_bracket", { k: k, n: B });
  }
  function clockTime(iso) {
    var d = new Date(iso);
    return L.day[d.getDay()] + " " + d.toLocaleTimeString(L.locale, { hour: "2-digit", minute: "2-digit" });
  }
  // BCP timer of round rr (only when the TO has set one), else null
  function bcpTimer(rr) {
    var x = D.timers && D.timers[rr] || (D.timer && D.timer.round === rr ? D.timer : null);
    return x && x.end ? x : null;
  }
  function tick() {
    var el = document.getElementById("clock-time");
    if (!el || !D) return;
    var now = Date.now(), r = Math.max(1, D.currentRound || 1), sc = D.schedule, src = "clock_src_pack";
    var start = sc[r] && Date.parse(sc[r][0]), end = sc[r] && Date.parse(sc[r][1]);
    var tm = bcpTimer(r);
    var small, ms, label = roundLabel(r), paused = false, mode = "", plus = false, OT = 15 * 60000;
    if (tm) { src = "clock_src_bcp"; start = Date.parse(tm.start) || start; end = Date.parse(tm.end); paused = tm.paused; }
    var roundDone = D.cards.length && D.cards.filter(function (c) { return c.round === r; }).every(function (c) { return c.done; });
    var nextStart = sc[r + 1] && Date.parse(sc[r + 1][0]), nextBcp = false;   // the next round: its BCP timer wins over the pack
    var tn = bcpTimer(r + 1);
    if (tn && Date.parse(tn.start)) { nextStart = Date.parse(tn.start); nextBcp = true; }
    if (D.phase === "done" || (r >= D.event.rounds && roundDone)) { small = ""; ms = null; label = t("over"); }
    else if (paused) { small = t("paused"); ms = (tm.paused_remaining || 0) * 1000; mode = "magenta"; }
    else if (now < start && !roundDone) { small = t("starts_in"); ms = start - now; mode = tm ? "green" : ""; }
    else if (now < end) { small = t("ends_in"); ms = end - now; mode = ms <= 10 * 60000 ? "yellow" : ""; }
    // overtime: at least 15 minutes after the end of the round, longer while some table is still playing
    else if (now - end < OT || !roundDone) { small = t("overtime"); ms = now - end; plus = true; mode = "red"; }
    else if (nextStart) { r = r + 1; label = roundLabel(r); small = t("next_in"); ms = nextStart - now; src = nextBcp ? "clock_src_bcp" : "clock_src_pack"; mode = nextBcp ? "green" : "";
      start = nextBcp ? nextStart : sc[r] && Date.parse(sc[r][0]); end = nextBcp ? Date.parse(tn.end) : sc[r] && Date.parse(sc[r][1]);
      if (ms < 0) { small = t("overtime"); ms = 0; } }
    else { small = t("overtime"); ms = 0; mode = "red"; }
    var t1 = bcpTimer(1), start1 = t1 && Date.parse(t1.start) || Date.parse(sc[1][0]);
    var pre = D.phase === "pre" && now < start1;
    if (pre) { label = t("before"); small = t("starts_in"); ms = start1 - now; r = 1; src = t1 ? "clock_src_bcp" : "clock_src_pack"; mode = t1 ? "green" : "";
      start = start1; end = t1 ? Date.parse(t1.end) : Date.parse(sc[1][1]); nextStart = null; }
    el.innerHTML = (small ? "<small>" + esc(small) + "</small>" : "") + (ms != null ? (plus ? "+" : "") + fmtDur(ms) : "");
    el.className = "time" + (mode ? " " + mode : "");
    document.getElementById("clock-lbl").textContent = label;
    // each part stays on one line; only the " · " separators may wrap; before round 1 no "next round"
    var hint = bcpTimer(r + 1), hintIso = hint && hint.start ? hint.start : sc[r + 1] && sc[r + 1][0];
    var parts = [start && end ? clockTime(new Date(start).toISOString()) + "–" + new Date(end).toLocaleTimeString(L.locale, { hour: "2-digit", minute: "2-digit" }) : "",
      t(src), !pre && hintIso ? t("next_round", { time: clockTime(hintIso) }) : ""].filter(Boolean);
    document.getElementById("clock-lbl2").innerHTML = parts.map(function (x) { return '<span class="nw">' + esc(x) + "</span>"; }).join(" · ");
    // the current round pulses only while it has an unfinished table; once all are in, it is lit like the played ones
    var played = roundsPlayed(), cur = D.cards.filter(function (c) { return c.round === D.currentRound; });
    var allIn = cur.length > 0 && cur.every(function (c) { return c.done; });
    Array.prototype.forEach.call(document.querySelectorAll(".rsegs i[data-r]"), function (i) {
      var k = +i.getAttribute("data-r");
      if (k === D.currentRound && allIn) { i.className = "done"; return; }
      i.className = k <= played && k !== D.currentRound ? "done" : (k === D.currentRound && D.phase !== "pre" && D.phase !== "done" ? "now" : (k <= played ? "done" : ""));
    });
    updateMini();
  }

  // the round, the clock and the finished / all tables move into the sticky header once the big clock has scrolled under it – only when
  // there is room for them beside the tabs (never on phones, where the header scrolls away); the header never grows
  function updateMini() {
    var mini = document.getElementById("mini"), clock = document.querySelector("#tab-now .clock"), time = document.getElementById("clock-time");
    var show = !!(D && tab === "now" && clock && time && window.matchMedia("(min-width: 700px)").matches &&
      clock.getBoundingClientRect().bottom <= document.querySelector(".top").getBoundingClientRect().bottom);
    mini.hidden = !show;
    if (!show) return;
    var r = Math.max(1, D.currentRound || 1), real = D.cards.filter(function (c) { return c.round === r && c.b; });
    var done = real.filter(function (c) { return c.done; }).length;
    var html = '<span class="n">' + esc(t("mini_round", { r: r })) + "</span>" +
      '<span class="t ' + time.className.replace("time", "").trim() + '">' + time.innerHTML + "</span>" +
      (real.length ? '<span class="n">' + done + " / " + real.length + "</span>" : "");
    if (mini.innerHTML !== html) mini.innerHTML = html;
    var last = document.querySelector("#tabs a:last-child");
    if (last && mini.getBoundingClientRect().left < last.getBoundingClientRect().right + 16) mini.hidden = true;
  }
  window.addEventListener("scroll", updateMini, { passive: true });
  window.addEventListener("resize", updateMini);

  // ---------- table cards ----------
  function seeds() {
    var champ = D.champ.slice().sort(function (a, b) { var x = P[a], y = P[b]; return (y.gtp - x.gtp) || ((y.ow || 0) - (x.ow || 0)) || (y.gglory - x.gglory); });
    var s = {};
    champ.forEach(function (id, i) { s[id] = i + 1; });
    return s;
  }
  // tables the visitor marked by clicking them (by pairing id, remembered in this browser)
  var MARK_KEY = STORE + "markedTables", marked = {};
  try { marked = JSON.parse(localStorage.getItem(MARK_KEY) || "{}") || {}; } catch (e) { marked = {}; }
  function toggleMark(card) {
    var id = card.getAttribute("data-card");
    if (marked[id]) delete marked[id]; else marked[id] = 1;
    card.classList.toggle("marked", !!marked[id]);
    try { localStorage.setItem(MARK_KEY, JSON.stringify(marked)); } catch (e) { /* storage blocked: only for this visit */ }
  }
  // the visitor's own picks of the winner (pairing id → player id), remembered in this browser, all rounds
  var TIP_KEY = STORE + "tips", tips = {};
  try { tips = JSON.parse(localStorage.getItem(TIP_KEY) || "{}") || {}; } catch (e) { tips = {}; }
  var STAR = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2.8l2.8 5.8 6.4.9-4.6 4.5 1.1 6.3-5.7-3-5.7 3 1.1-6.3-4.6-4.5 6.4-.9z"></path></svg>';
  // a star to pick a player; a finished match takes no picks (the picked star stays, the other one is only a blank)
  function starHtml(c, id) {
    var on = tips[c.id] === id, label = esc(t("tip", { name: P[id].name }));
    if (c.done) return '<span class="tip' + (on ? ' on" role="img" aria-label="' + label + '" title="' + label + '">' + STAR : ' blank">') + "</span>";
    return '<button type="button" class="tip' + (on ? " on" : "") + '" data-tip="' + esc(id) + '" aria-pressed="' + on + '" aria-label="' + label + '" title="' + label + '">' + STAR + "</button>";
  }
  function toggleTip(btn) {
    var card = btn.closest("[data-card]"), id = card.getAttribute("data-card"), pick = btn.getAttribute("data-tip");
    if (tips[id] === pick) delete tips[id]; else tips[id] = pick;
    Array.prototype.forEach.call(card.querySelectorAll("button[data-tip]"), function (b) {
      var on = tips[id] === b.getAttribute("data-tip");
      b.classList.toggle("on", on);
      b.setAttribute("aria-pressed", on);
    });
    try { localStorage.setItem(TIP_KEY, JSON.stringify(tips)); } catch (e) { /* storage blocked: only for this visit */ }
  }
  // did the visitor's pick of a finished match come true (nothing for a draw, as with our prediction)
  function tipMark(c) {
    // a pick of a player who is no longer in this pairing (BCP re-paired it) does not count
    if (!c.done || (tips[c.id] !== c.a && tips[c.id] !== c.b) || (c.w !== "a" && c.w !== "b")) return "";
    var hit = tips[c.id] === c[c.w];
    return badge(hit, "umark", t(hit ? "mine_hit" : "mine_miss", { name: P[tips[c.id]] ? P[tips[c.id]].name : "?" }));
  }
  // a result badge in a card corner; hovering or tapping it says whose pick it was (a title does not show on touch)
  function badge(hit, cls, hint) {
    return '<span class="mk ' + cls + '" tabindex="0" role="img" aria-label="' + esc(hint) + '" data-hint="' + esc(hint) + '"><svg viewBox="0 0 16 16" aria-hidden="true">' + (hit ? ICON_HIT : ICON_MISS) + "</svg></span>";
  }
  function ourMark(c) {
    if (c.hit !== true && c.hit !== false) return "";
    var a = c.p >= 0.5, id = a ? c.a : c.b;
    return badge(c.hit, "tmark", t(c.hit ? "ours_hit" : "ours_miss", { name: P[id] ? P[id].name : "?", p: Math.round(100 * (a ? c.p : 1 - c.p)) + " %" }));
  }
  function cardHtml(c, seed, mark) {
    var a = P[c.a], b = c.b ? P[c.b] : null;
    if (!a || !b) return "";
    var pa = c.p == null ? null : Math.round(100 * c.p), pb = pa == null ? null : 100 - pa;
    var aCls = "seat a" + (c.w === "a" ? " win" : c.w === "b" ? " lose" : ""), bCls = "seat b" + (c.w === "b" ? " win" : c.w === "a" ? " lose" : "");
    var st = c.done ? (c.score || (c.w === "d" ? "1:1" : "")) : t("playing");
    var sa = seed && seed[c.a] ? seed[c.a] + " " : "", sb = seed && seed[c.b] ? seed[c.b] + " " : "";
    return '<div class="tcard' + (c.done ? " done" + (c.w === "a" || c.w === "b" ? " w-" + c.w : "") : " playing") + (marked[c.id] ? " marked" : "") + (mark || "") + '" data-card="' + esc(c.id) + '">' +
      '<div class="' + aCls + '"><b>' + pn(c.a, sa + short(a.name)) + "</b><small>" + sw(a.wb, ";width:8px;height:8px;margin-right:4px") + '<span class="wbn">' + wbHtml(a.warband) + "</span></small>" + '<span class="pp">' + (pa == null ? "–" : pa + " %") + "</span></div>" +
      '<div class="board"><span class="tno">' + esc(c.table) + '</span><span class="st">' + esc(st) + '</span><span class="gl" title="glory">' + (c.done && c.glory ? esc(c.glory) : "") + "</span></div>" +
      '<div class="' + bCls + '"><b>' + pn(c.b, sb + short(b.name)) + "</b><small>" + '<span class="wbn">' + wbHtml(b.warband) + "</span>" + sw(b.wb, ";width:8px;height:8px;margin:0 0 0 4px") + "</small>" + '<span class="pp">' + (pb == null ? "–" : pb + " %") + "</span></div>" +
      '<div class="foot">' + starHtml(c, c.a) +
      '<span class="split"><i class="a" style="flex:' + (pa == null ? 50 : pa) + '"></i><i class="b" style="flex:' + (pb == null ? 50 : pb) + '"></i></span>' +
      starHtml(c, c.b) + "</div>" +
      ourMark(c) + tipMark(c) + "</div>";
  }
  function tableGroup(label, cards, seed, q) {
    var real = cards.filter(function (c) { return c.b; }), byes = cards.filter(function (c) { return !c.b; });
    if (!cards.length) return "";
    var tables = real.map(function (c) { return c.table; }).filter(function (x) { return x != null; });
    var d = real.filter(function (c) { return c.done; }).length, k = real.filter(function (c) { return c.hit != null; }).length,
      h = real.filter(function (c) { return c.hit; }).length;
    var info = t("group_info", { a: tables.length ? Math.min.apply(null, tables) : "–", b: tables.length ? Math.max.apply(null, tables) : "–", d: d, n: real.length, h: h, k: k }) +
      (byes.length ? t("bye", { names: byes.map(function (c) { return P[c.a] ? P[c.a].name : ""; }).join(", ") }) : "");
    var shown = real.filter(function (c) { return cardMatch(c, q || ""); });   // the search hides the other tables
    if (!shown.length) return "";
    return '<div class="ghead"><span>' + esc(label) + "</span><span>" + esc(info) + '</span></div><div class="tables">' +
      shown.sort(function (x, y) { return (x.table || 0) - (y.table || 0); }).map(function (c) { return cardHtml(c, seed); }).join("") + "</div>";
  }
  function tipLegend() { return '<span><span class="tip on">' + STAR + "</span>" + esc(t("legend_tip")) + "</span>"; }
  function legendHtml() {
    return '<div class="controls legend"><span>' + icon(true, "") + esc(t("hit")) + "</span><span>" + icon(false, "") + esc(t("miss")) +
      '</span><span><i class="sw" style="background:var(--c2);margin-right:0"></i> / <i class="sw" style="background:var(--c3);margin-right:0"></i> ' +
      esc(t("legend_sides")) + "</span><span>" + esc(t("legend_playing")) + "</span>" + tipLegend() + "</div>";
  }

  // ---------- tab: now ----------
  // groups switched off in the Tables panel (Thu–Fri) – only that panel, not the four group tables below;
  // remembered per browser (a convenience: without storage all groups are on)
  // search fields (memory only): the Tables panel, the Bracket panel, the two lower panels of the bracket days;
  // a word must match a player's name, alias, warband, country code or country name (diacritics and case ignored)
  var qs = { tables: "", bracket: "", out: "", world: "" }, lowRound = { out: null, world: null }, hayCache = {};
  function norm(s) { return String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase(); }
  function hay(id) {   // normalised text of a player: name, warband, aliases | country code | country name
    var p = P[id];
    if (!p) return null;
    return hayCache[id] || (hayCache[id] = { h: norm(p.name + " " + p.warband + " " + (p.aliases || []).join(" ") + " " + (p.hidden || []).join(" ")), cc: norm(p.country || ""), cn: norm(countryName(p.country || "")) });
  }
  // several countries in the query are alternatives ("poland spain" = players of either); the other words must all match
  // the same player. A word is a country when it is the code or the beginning (3+ letters) of the name of a country at the event.
  function parseQuery(q) {
    var out = { countries: [], words: [], any: false }, present = D.players.map(function (p) { return hay(p.id); });
    norm(q).split(/\s+/).filter(Boolean).forEach(function (w) {
      var isCountry = present.some(function (x) { return x.cc && (x.cc === w || (w.length >= 3 && x.cn.indexOf(w) === 0)); });
      (isCountry ? out.countries : out.words).push(w);
    });
    // the words are the parts of one name ("Tomasz Okólski"); when no player has all of them, they are alternatives
    // ("Okólski Ignasiak" = either of the two). Nicknames (aliases) are part of the searched text.
    out.any = out.words.length > 1 && !D.players.some(function (p) { return playerMatch(p.id, out); });
    return out;
  }
  function playerMatch(id, pq) {
    var x = hay(id);
    if (!x) return false;
    if (pq.countries.length && !pq.countries.some(function (c) { return x.cc === c || x.cn.indexOf(c) === 0; })) return false;
    var all = x.h + " " + x.cc + " " + x.cn, has = function (w) { return all.indexOf(w) >= 0; };
    return !pq.words.length || (pq.any ? pq.words.some(has) : pq.words.every(has));
  }
  function cardMatch(c, q) {
    var pq = parseQuery(q);
    if (!pq.countries.length && !pq.words.length) return true;
    return playerMatch(c.a, pq) || (!!c.b && playerMatch(c.b, pq));
  }
  function searchHtml(key) {
    return '<label class="qlabel"><span class="sr">' + esc(t("search")) + '</span><input class="search" id="q-' + key + '" data-q="' + key + '" type="search" placeholder="' + esc(t("search")) +
      '" value="' + esc(qs[key]) + '"></label>';
  }
  function foundHtml(key, cards) {   // "found 3 tables of 22" under the field, nothing without a query
    if (!norm(qs[key]).trim()) return "";
    var real = cards.filter(function (c) { return c.b; }), n = real.filter(function (c) { return cardMatch(c, qs[key]); }).length;
    return '<div class="qinfo qline">' + esc(t("found", { n: plural(n, L.tables_n), m: real.length })) + "</div>" +
      (n ? "" : '<p class="note qempty">' + esc(t("nothing_found")) + "</p>");
  }
  var HIDE_KEY = STORE + "hiddenTableGroups", hiddenGroups = {};
  try { hiddenGroups = JSON.parse(localStorage.getItem(HIDE_KEY) || "{}") || {}; } catch (e) { hiddenGroups = {}; }
  function groupToggleHtml(gs, sr) {
    var many = gs.length > 8;   // many groups (Kill Team: 16): the buttons get a row of their own and wrap
    return '<div class="controls gtoggle' + (many ? " many" : "") + '">' + searchHtml("tables") + (many ? '<span class="gt-break"></span>' : "") +
      '<span class="gt-lbl">' + esc(t("show_groups")) + '</span><span class="seg' + (many ? " many" : "") + '">' + gs.map(function (g) {
      var on = !hiddenGroups[g];
      return '<button type="button" data-tgrp="' + esc(g) + '" aria-pressed="' + on + '" class="' + (on ? "on" : "") + '">' + esc(t("grp_short", { g: g })) + "</button>";
    }).join("") + "</span>" + roundNavHtml(sr) + "</div>";
  }
  // browsing the rounds of the group stage: the Tables panel shows round `viewRound` (null = the round being played);
  // in the bracket phase the Bracket panel has a button back to these tables and ">" of the last group round returns to it
  var viewRound = null;
  function shownRound() {   // round of the Tables panel; 0 = the bracket is shown
    var G = D.event.groupRounds, cur = Math.max(1, D.currentRound || 1);
    if (isBracket()) return viewRound == null ? 0 : Math.min(Math.max(1, viewRound), G);
    return viewRound == null ? cur : Math.min(Math.max(1, viewRound), cur);
  }
  function navRound(d) {
    var G = D.event.groupRounds, cur = Math.max(1, D.currentRound || 1), n = shownRound() + d;
    if (isBracket()) viewRound = n > G ? null : Math.max(1, n);
    else { n = Math.min(cur, Math.max(1, n)); viewRound = n === cur ? null : n; }
  }
  function lowNavBtn(key, d, off) {
    return '<button type="button" class="rbtn" data-lnav="' + key + ':' + d + '" aria-label="' + esc(t(d < 0 ? "round_prev" : "round_next")) + '" title="' + esc(t(d < 0 ? "round_prev" : "round_next")) + '"' + (off ? " disabled" : "") +
      '><svg viewBox="0 0 16 16" aria-hidden="true"><path d="' + CHEV[String(d)] + '" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg></button>';
  }
  var CHEV = { "-1": "M10 3 5 8l5 5", "1": "M6 3l5 5-5 5" };
  function roundNavHtml(sr) {
    function btn(d, off, label) {
      return '<button type="button" class="rbtn" data-rnav="' + d + '" aria-label="' + esc(label) + '" title="' + esc(label) + '"' + (off ? " disabled" : "") +
        '><svg viewBox="0 0 16 16" aria-hidden="true"><path d="' + CHEV[d] + '" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg></button>';
    }
    var toBracket = isBracket() && sr >= D.event.groupRounds;
    return '<span class="rnav">' + btn("-1", sr <= 1, t("round_prev")) + btn("1", !isBracket() && sr >= Math.max(1, D.currentRound || 1), t(toBracket ? "to_bracket" : "round_next")) + "</span>";
  }
  function renderNow() {
    var html = tilesHtml() + clockHtml(), sr = shownRound(), r = sr > 0 ? sr : D.currentRound, cards = D.cards.filter(function (c) { return c.round === r; });
    if (sr > 0) {
      if (cards.length) {
        var groups = {};
        cards.forEach(function (c) { var g = P[c.a] ? P[c.a].group : 0; (groups[g] = groups[g] || []).push(c); });
        var real = cards.filter(function (c) { return c.b; });
        html += panel(led(esc(t("tables", { r: r })), esc(t("tables_done", { d: real.filter(function (c) { return c.done; }).length, n: real.length }))) +
          groupToggleHtml(Object.keys(groups).sort(byNum), sr) +
          foundHtml("tables", Object.keys(groups).filter(function (g) { return !hiddenGroups[g]; }).reduce(function (a, g) { return a.concat(groups[g]); }, [])) + legendHtml() +
          Object.keys(groups).sort(byNum).filter(function (g) { return !hiddenGroups[g]; }).map(function (g) { return tableGroup(t("group_tables", { g: g }), groups[g], null, qs.tables); }).join("") +
          '<p class="note">' + esc(t("tables_note")) + "</p>", ' style="margin-bottom:18px"');
      }
      html += groupsHtml();
    } else {
      html += bracketHtml();
      var seed = seeds(), champSet = {}, title = {};
      D.champ.forEach(function (id) { champSet[id] = 1; });
      (D.bracket[r - D.event.groupRounds - 1] || []).forEach(function (id) { title[id] = 1; });
      var G = D.event.groupRounds, cur = D.currentRound;
      // the lower panels browse the rounds of the bracket days; the "out of the bracket" panel exists from the 2nd of them
      function lowPanel(key, title, note, first, build) {
        var lr = lowRound[key] == null ? cur : Math.min(cur, Math.max(first, lowRound[key])), lc = D.cards.filter(function (c) { return c.round === lr; });
        var p = build(lc, lr);
        return panel(led(esc(t(title) + t("round_suffix", { r: lr })), esc(t("tables_done", { d: p.cards.filter(function (c) { return c.done; }).length, n: p.cards.filter(function (c) { return c.b; }).length }))) +
          '<div class="controls gtoggle">' + searchHtml(key) + '<span class="rnav">' + lowNavBtn(key, -1, lr <= first) + lowNavBtn(key, 1, lr >= cur) + "</span></div>" +
          foundHtml(key, p.cards) + (p.cards.length ? p.html : '<p class="note qempty">' + esc(t(key + "_empty")) + "</p>") +
          '<p class="note">' + esc(t(note)) + "</p>", ' style="margin-bottom:18px"');
      }
      if (cur > G + 1) html += lowPanel("out", "out_panel", "out_note", G + 2, function (lc, lr) {
        var ids = {};
        (D.bracket[lr - G - 1] || []).forEach(function (id) { ids[id] = 1; });
        var third = thirdPlace(), out = lc.filter(function (c) { return champSet[c.a] && !ids[c.id] && !(third && c.id === third.id); });
        return { cards: out, html: tableGroup(t("champ_sub"), out, seed, qs.out) };
      });
      html += lowPanel("world", "world_panel", "world_note", G + 1, function (lc) {
        // sub-groups by group-stage wins: 4+ / 3 / 0–2 of 6 rounds; 3+ / 2 / 1 / 0 of 4 rounds (AoS, 40K: four labels)
        var nb = L.world_sub.length, top = nb === 4 ? 3 : 4, sub = L.world_sub.map(function () { return []; });
        var world = lc.filter(function (c) { return !champSet[c.a]; });
        world.forEach(function (c) { var w = P[c.a] ? P[c.a].gW + 0 : 0; sub[w >= top ? 0 : Math.min(nb - 1, top - w)].push(c); });
        return { cards: world, html: sub.map(function (s, i) { return tableGroup(L.world_sub[i], s, null, qs.world); }).join("") };
      });
    }
    return html;
  }
  function groupsHtml() {
    var cut = D.event.cut, pre = D.phase === "pre" || !D.cards.some(function (c) { return c.done; }), gs = {};
    D.players.forEach(function (p) { if (p.group) (gs[p.group] = gs[p.group] || []).push(p); });
    var html = Object.keys(gs).sort(byNum).map(function (g) {
      var rows = gs[g].slice().sort(pre ? function (a, b) { return b.pBracket - a.pBracket; } : function (a, b) { return a.gPlace - b.gPlace; });
      var avg = rows.reduce(function (s, p) { return s + (p.rating || 1500); }, 0) / rows.length;
      // wins of the group's last qualifier, averaged over the simulations (0 for a dropped player)
      var need = Math.round(Math.max.apply(null, rows.map(function (p) { return p.cutWins || 0; }))) || 4;
      return '<div class="panel">' + led('<span class="long">' + esc(t("group", { g: g })) + '</span><span class="short">' + esc(t("grp_short", { g: g })) + "</span>",
        esc(t("group_players", { n: rows.length }))) +
        '<div class="ginfo">' + esc(t("group_sub", { avg: nf(Math.round(avg)), need: need })) + '<span class="wins">' + esc(t("group_sub_wins")) + "</span>" + esc(t("group_sub_end")) + "</div>" +
        '<div class="tr head g4r"><span>' + t("col_rank") + "</span><span>" + esc(t("col_player_wb")) + "</span><span>" + t("col_tier") +
        '</span><span class="num">' + t("col_wdl") + '</span><span class="num">' + esc(t("col_adv")) + "</span></div>" +
        rows.map(function (p, i) {
          var cls = "tr g4r" + (i % 2 ? " alt" : "") + (i === cut ? " cut" : "");
          return '<div class="' + cls + '"' + (i === cut ? ' data-cut="' + esc(t("cut_label", { n: cut })) + '"' : "") + '><span class="dim">' + (i + 1) +
            '</span><span class="pl"><b>' + pn(p.id) + "</b><small>" + sw(p.wb, ";width:8px;height:8px;margin-right:5px") + wbHtml(p.warband) +
            '</small></span><span class="tier" style="--tc:' + (TIER[p.tier] || "var(--muted)") + '">' + esc(TIER_NO[p.tier] || "") +
            '</span><span class="num">' + rec(p.gW, p.gD, p.gL) + '</span><span class="pct" style="background:color-mix(in srgb, var(--c1) ' +
            Math.round(p.pBracket * 60) + '%, transparent)">' + advPct(p) + "</span></div>";
        }).join("") + "</div>";
    }).join("");
    return '<section class="g4" aria-label="groups">' + html + '</section><p class="note" style="margin:0 0 18px">' +
      esc(t(pre ? "groups_note_pre" : "groups_note", { n: cut })) + "</p>";
  }
  var ICON_TROPHY = '<svg class="ico" viewBox="0 0 16 16" aria-hidden="true"><path d="M4 2h8v4a4 4 0 0 1-8 0V2zM4 3.5H1.8c0 2.2 1 3.4 2.4 3.6M12 3.5h2.2c0 2.2-1 3.4-2.4 3.6M8 10v2.5M5.2 14h5.6" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  var ICON_MEDAL = '<svg class="ico" viewBox="0 0 16 16" aria-hidden="true"><path d="M4.5 1.5 7 6M11.5 1.5 9 6" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/><circle cx="8" cy="10.5" r="3.6" fill="none" stroke="currentColor" stroke-width="1.5"/></svg>';
  function thirdPlace() {
    var B = D.event.bracketRounds, inTree = {};
    (D.bracket[B - 1] || []).forEach(function (id) { inTree[id] = 1; });
    return D.cards.filter(function (c) { return c.round === D.event.groupRounds + B && c.pod === 1 && c.b && !inTree[c.id]; })[0] || null;
  }
  function bracketHtml() {
    var B = D.event.bracketRounds, cur = D.currentRound - D.event.groupRounds, seed = seeds(), byId = {};
    D.cards.forEach(function (c) { byId[c.id] = c; });
    var cols = "", bq = !!norm(qs.bracket).trim();
    // the bracket Shadow Round (AoS, 40K) is a column of its own after round SA; it is not on BCP, only its winners are known
    var SA = D.shadowAfter || 0, shadow = D.shadow || [], TB = B + (SA ? 1 : 0);
    function colPaired(c) { return SA && c === SA ? shadow.length > 0 : (D.bracket[SA && c > SA ? c - 1 : c] || []).length > 0; }
    for (var col = 0; col < TB; col++) {
      var sh = SA && col === SA, k = SA && col > SA ? col - 1 : col;      // k: the bracket round of the column
      var ids = sh ? [] : D.bracket[k] || [], slots = Math.pow(2, TB - 1 - col), matches = ids.map(function (id) { return byId[id]; }).filter(Boolean);
      var paired = colPaired(col), nextPaired = col + 1 < TB && colPaired(col + 1);
      var cards = [];
      for (var i = 0; i < slots; i++) {
        if (sh) cards.push(shadowCard(shadow[i], bq));
        else cards.push(matches[i] ? cardHtml(matches[i], seed, (k === B - 1 ? " final" : "") + (bq ? (cardMatch(matches[i], qs.bracket) ? " qhit" : " qdim") : "")) : tbdCard(bq));
      }
      var pairs = "";
      for (var j = 0; j < cards.length; j += (cards.length > 1 ? 2 : 1)) {
        pairs += '<div class="bpair">' + cards.slice(j, j + (cards.length > 1 ? 2 : 1)).map(function (h) { return '<div class="bslot">' + h + "</div>"; }).join("") + "</div>";
      }
      var isNow = !sh && k + 1 === cur;
      var cls = "bcol2" + (isNow ? " now" : "") + (col === TB - 1 ? " last" : "") + (nextPaired ? " lines" : "") + (col > 0 && paired ? " fed" : "");
      var third = col === TB - 1 ? thirdPlace() : null;
      if (third) pairs += '<div class="third"><div class="tlabel">' + ICON_MEDAL + esc(t("third_place")) + "</div>" + cardHtml(third, seed, " bronze" + (bq ? (cardMatch(third, qs.bracket) ? " qhit" : " qdim") : "")) + "</div>";
      cols += '<div class="' + cls + '" data-now="' + (isNow ? 1 : 0) + '"><div class="bhead">' + (col === TB - 1 ? ICON_TROPHY : "") +
        esc(sh ? t("shadow_col") : L.bracket_cols[L.bracket_cols.length - TB + col] || "") + '</div><div class="bbody">' + pairs + "</div></div>";
    }
    var bn = bq ? D.cards.filter(function (c) { return byId[c.id] && D.bracket.some(function (ids) { return ids.indexOf(c.id) >= 0; }) && c.b && cardMatch(c, qs.bracket); }).length : 0;
    var now = (D.bracket[Math.min(cur, B) - 1] || []).map(function (id) { return byId[id]; }).filter(function (c) { return c && c.b; });
    if (Math.min(cur, B) === B && thirdPlace()) now.push(thirdPlace());      // the third-place match belongs to the last round of the bracket
    var count = now.length ? esc(t("tables_done", { d: now.filter(function (c) { return c.done; }).length, n: now.length })) : "";
    return panel(led('<span class="blong">' + esc(t("bracket")) + '</span><span class="bshort">' + esc(t("to_bracket")) + "</span>", '<span class="bplayers' + (count ? " more" : "") + '">' + esc(t("bracket_players", { n: D.champ.length })) + "</span>" + count) + '<div class="controls qrow">' + searchHtml("bracket") +
      (bq ? '<span class="qinfo">' + esc(t("found", { n: plural(bn, L.tables_n), m: D.cards.filter(function (c) { return c.b && D.bracket.some(function (ids) { return ids.indexOf(c.id) >= 0; }); }).length })) + "</span>" : "") +
      '<button type="button" class="rbtn wide" data-rnav="groups"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="' + CHEV["-1"] +
      '" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>' + esc(t("to_group_tables")) + "</button></div>" +
      '<div class="controls legend">' + L.bracket_legend.map(function (s, i) { return "<span" + (i === 2 ? ' class="nophone"' : "") + ">" + esc(s) + "</span>"; }).join("") + tipLegend() + "</div>" + '<div class="bwrap" id="bwrap"><div class="bracket2">' + cols + "</div></div>",
      ' style="margin-bottom:18px"');
  }
  function shadowCard(id, q) {
    // a bracket Shadow Round match: only its winner is known (the next round's pairing), the opponent is not on BCP
    var a = id && P[id];
    if (!a) return tbdCard(q);
    var dim = q ? (cardMatch({ a: id }, qs.bracket) ? " qhit" : " qdim") : "";
    return '<div class="tcard done w-a shadowm' + dim + '"><div class="seat a win"><b>' + pn(id, short(a.name)) + "</b><small>" + sw(a.wb, ";width:8px;height:8px;margin-right:4px") +
      '<span class="wbn">' + wbHtml(a.warband) + '</span></small><span class="pp">–</span></div>' +
      '<div class="board"><span class="tno">–</span><span class="st">' + esc(t("shadow_won")) + '</span></div><div class="seat b lose"><b>?</b><small>&nbsp;</small><span class="pp">–</span></div></div>';
  }
  function tbdCard(dim) {
    return '<div class="tcard tbd' + (dim ? " qdim" : "") + '"><div class="seat a"><b>' + esc(t("tbd")) + '</b><small>&nbsp;</small><span class="pp">–</span></div>' +
      '<div class="board"><span class="tno">–</span><span class="st"></span></div><div class="seat b"><b>&nbsp;</b><small>&nbsp;</small><span class="pp">–</span></div></div>';
  }
  function centerBracket() {
    var w = document.getElementById("bwrap");
    if (!w || bracketCentered) return;
    var c = w.querySelector('[data-now="1"]');
    if (!c) return;
    w.scrollLeft = Math.max(0, c.offsetLeft + c.offsetWidth / 2 - w.clientWidth / 2);
    bracketCentered = true;
  }

  // ---------- tab: statistics ----------
  function accTotals() {
    var n = 0, h = 0, b = 0;
    D.accuracy.forEach(function (a) { n += a.n; h += a.hit; b += a.brier * a.n; });
    return { n: n, h: h, b: n ? b / n : null };
  }
  function tile(name, val, sub, color, on, segs) {
    var s = "";
    for (var i = 0; i < segs; i++) s += "<i" + (i < on ? ' class="on"' : "") + "></i>";
    return '<div class="tile" style="--tc:' + color + '"><div class="row"><span class="name">' + esc(name) + '</span><span class="val">' + esc(val) +
      '</span></div><div class="sub">' + esc(sub).replace(/(^|· )The /, "$1" + THE) + '</div><div class="segs">' + s + "</div></div>";
  }
  function tilesHtml() {
    var fav = D.players.slice().sort(function (a, b) { return b.pTitle - a.pTitle; })[0], acc = accTotals();
    var wbs = D.warbands.slice().sort(function (a, b) { return ((b.wr != null ? b.wr : b.exp) - (a.wr != null ? a.wr : a.exp)); }).filter(function (w) { return w.n >= 3; });
    var cs = D.countries.slice().sort(function (a, b) { return b.wcp - a.wcp; });
    var gAvg = {};
    D.players.forEach(function (p) { if (p.group) (gAvg[p.group] = gAvg[p.group] || []).push(p.rating || 1500); });
    var death = Object.keys(gAvg).map(function (g) { var r = gAvg[g]; return [g, r.reduce(function (s, x) { return s + x; }, 0) / r.length]; }).sort(function (a, b) { return b[1] - a[1]; })[0];
    var played = roundsPlayed(), r = D.currentRound || 0;
    // the group of death means nothing once the bracket is shown: its tile goes, five tiles in a row
    var showDeath = !isBracket();
    var html = '<section class="tiles' + (showDeath ? "" : " n5") + '">' +
      tile(t("tile_round"), (r || 0) + " / " + D.event.rounds, D.phase === "pre" ? t("round_sub_pre") : (r <= D.event.groupRounds ? t("round_sub_g") : t("round_sub_b")), "var(--c2)", played, D.event.rounds) +
      tile(t("tile_fav"), pct(fav.pTitle, 1), fav.name + " · " + fav.warband, "var(--c-gold)", Math.round(fav.pTitle * 24), 12) +
      tile(t("tile_acc"), acc.n ? pct(acc.h / acc.n) : "–", acc.n ? t("acc_sub", { h: acc.h, n: acc.n, b: nf(acc.b, 3) }) : t("acc_none"), "var(--c1)", acc.n ? Math.round(12 * acc.h / acc.n) : 0, 12) +
      (wbs[0] ? tile(t("tile_wb"), pct(wbs[0].wr != null ? wbs[0].wr : wbs[0].exp), t("wb_sub", { name: wbs[0].name, n: wbs[0].n }), "var(--c4)", Math.round(12 * (wbs[0].wr != null ? wbs[0].wr : wbs[0].exp)), 12) : "") +
      (cs[0] ? tile(t("tile_country"), nf(cs[0].wcp, 0), t("country_sub", { name: countryName(cs[0].key) }), "var(--accent)", 10, 12) : "") +
      (showDeath ? tile(t("tile_death"), t("grp_short", { g: death[0] }), t("death_sub", { avg: nf(Math.round(death[1])) }), "var(--c5)", 9, 12) : "") + "</section>";
    return html;
  }
  function renderStats() {
    var acc = accTotals(), played = roundsPlayed(), html = tilesHtml();
    html += '<div class="grid g-2">' + panel(led(esc(t("odds")), esc(t("odds_top"))) + '<div id="odds">' + oddsChart() + "</div>" + '<p class="note">' + esc(t("odds_note")) + "</p>") +
      panel(led(esc(t("top10")), null) + top10Html() + '<p class="note">' + esc(t("top10_note")) + "</p>", ' data-goto="players"', "goto") + "</div>";
    html += '<div class="grid g-2">' + panel(led(esc(t("wb_panel")), esc(plural(D.players.length, L.players_n))) + wbShort() + '<p class="note">' + esc(t("wb_note")) + "</p>") +
      panel(led(esc(t("country_panel")), esc(t("country_top"))) + countryShort() + '<p class="note">' + esc(t("country_note")) + "</p>") + "</div>";
    html += '<div class="grid g-2">' + panel(led(esc(t("acc_panel")), acc.n ? acc.h + " / " + acc.n : "–") + accHtml(acc)) +
      panel(led(esc(t("perf_panel")), esc(t("perf_after", { n: played }))) + perfHtml()) + "</div>";
    return html;
  }
  // side by side with the longer prediction table, the chart grows to fill its panel
  function fitOdds() {
    var box = document.getElementById("odds");
    if (!box) return;
    box.innerHTML = oddsChart();
    var mine = box.closest(".panel"), other = mine.nextElementSibling, svg = box.querySelector("svg");
    mine.style.minHeight = "";
    if (!other || other.offsetTop !== mine.offsetTop || !svg.clientWidth) return;
    var free = other.offsetHeight - mine.offsetHeight;
    if (free <= 0) return;
    box.innerHTML = oddsChart(Math.floor(free * 640 / svg.clientWidth));
    mine.style.minHeight = other.offsetHeight + "px";          // the rounding left over
  }
  function countryName(code) {
    try { return new Intl.DisplayNames([L.locale], { type: "region" }).of(code); } catch (e) { return code; }
  }
  // the bracket round in which each player of the Championship Bracket lost the chance of the title
  function titleOuts() {
    var champ = {}, out = {};
    D.champ.forEach(function (id) { champ[id] = 1; });
    if (D.champ.length) D.players.forEach(function (p) { if (!champ[p.id]) out[p.id] = D.event.groupRounds; });
    D.cards.filter(function (c) { return c.round > D.event.groupRounds && c.done && champ[c.a] && champ[c.b]; })
      .sort(function (x, y) { return x.round - y.round; }).forEach(function (c) {
        var loser = c.w === "a" ? c.b : c.w === "b" ? c.a : null;
        if (loser && !(loser in out)) out[loser] = c.round;
      });
    return out;
  }
  // six lines: those still in the race by their chance, then those knocked out last; `extra` makes the plot taller
  function oddsChart(extra) {
    extra = extra || 0;
    var H = D.titleHistory || [], last = H[H.length - 1] || { odds: {} }, outs = titleOuts(), ever = {};
    H.forEach(function (s) { Object.keys(s.odds).forEach(function (id) { ever[id] = Math.max(s.odds[id], 0); }); });
    function now(id) { return outs[id] ? 0 : last.odds[id] || 0; }
    var top = Object.keys(ever).sort(function (a, b) {
      return (outs[a] || 99) === (outs[b] || 99) ? now(b) - now(a) || ever[b] - ever[a] : (outs[b] || 99) - (outs[a] || 99);
    }).slice(0, 6);
    var X0 = 44, X1 = 624, Y0 = 230 + extra, YT = 30, max = 0.05;
    H.forEach(function (s) { top.forEach(function (id) { if ((s.odds[id] || 0) > max) max = s.odds[id]; }); });
    max = Math.ceil(max * 20) / 20;
    function sx(i) { return X0 + (X1 - X0) * i / D.event.rounds; }
    function sy(v) { return Y0 - (Y0 - YT) * v / max; }
    var colors = ["var(--c1)", "var(--c2)", "var(--c4)", "var(--c3)", "var(--accent)", "var(--c5)"];
    var g = "", lastR = H.length ? H[H.length - 1].round : 0;
    for (var k = 0; k <= 4; k++) { var v = max * k / 4, y = sy(v); g += '<line class="grid-l" x1="44" x2="624" y1="' + y + '" y2="' + y + '"></line><text class="axis" x="36" y="' + (y + 4) + '" text-anchor="end">' + pct(v) + "</text>"; }
    for (var i = 0; i <= D.event.rounds; i++) g += '<text class="axis" x="' + sx(i) + '" y="' + (Y0 + 22) + '" text-anchor="middle">' + (i === 0 ? "0" : i <= D.event.groupRounds ? t("r_short", { r: i }) : t("rb_short", { k: i - D.event.groupRounds })) + "</text>";
    var lines = top.map(function (id, k) {
      // a knocked out player's line stops at his last point before the round he lost in, without a drop to zero
      var line = H.filter(function (s) { return !outs[id] || s.round < outs[id]; });
      var val = function (s) { return s.odds[id] || 0; };
      var pts = line.map(function (s) { return sx(s.round) + "," + sy(val(s)); }).join(" ");
      var end = line[line.length - 1] || { round: 0, odds: {} };
      return '<polyline points="' + pts + '" fill="none" style="stroke:' + colors[k] + ';stroke-width:2.5"></polyline><circle cx="' + sx(end.round) + '" cy="' + sy(val(end)) + '" r="4" style="fill:' + colors[k] + '"></circle>';
    }).join("");
    var legend = top.map(function (id, k) { return '<span><i class="sw" style="background:' + colors[k] + ';margin-right:0"></i>' + pn(id) + " " + pct(now(id), 1) + "</span>"; }).join("");
    return '<svg class="chart" viewBox="0 0 640 ' + (270 + extra) + '" role="img" aria-label="' + esc(t("odds")) + '"><rect class="future" x="' + sx(lastR) + '" y="16" width="' + (X1 - sx(lastR) + 10) + '" height="' + (214 + extra) + '"></rect>' + g + lines + '</svg><div class="legend">' + legend + "</div>";
  }
  function top10Html() {
    var bracket = isBracket();
    var rows = D.players.slice().sort(function (a, b) { return a.dropped - b.dropped || b.pTitle - a.pTitle || a.expPlace - b.expPlace; }).slice(0, 10);
    return '<div class="tscroll"><div class="tbl" style="min-width:520px"><div class="tr head tt"><span>#</span><span>' + esc(t("col_player")) + "</span><span>" + esc(t("col_wb")) +
      '</span><span class="num">' + esc(t("col_title")) + '</span><span class="num">' + esc(t("col_top4")) + '</span><span class="num">' + esc(bracket ? t("col_place") : t("col_bracket")) + "</span></div>" +
      rows.map(function (p, i) {
        return '<div class="tr tt' + (i % 2 ? " alt" : "") + '"><span class="dim">' + (i + 1) + '</span><span class="ell">' + pn(p.id) + cc(p) + '</span><span class="ell">' + sw(p.wb) + wbHtml(p.warband) +
          '</span><span class="num"><b>' + pct(p.pTitle, 1) + '</b></span><span class="num">' + pct(p.pTop4) + '</span><span class="num dim">' + (bracket ? nf(p.expPlace, 1) : advPct(p)) + "</span></div>";
      }).join("") + "</div></div>";
  }
  function wrOf(x) { return x.wr != null ? x.wr : null; }
  function wbShort() {
    var rows = D.warbands.slice().sort(function (a, b) { return ((wrOf(b) != null ? wrOf(b) : b.exp) - (wrOf(a) != null ? wrOf(a) : a.exp)) || b.n - a.n; }).slice(0, 10);
    return '<div class="tscroll"><div class="tbl" style="min-width:520px"><div class="tr head wt"><span>' + esc(t("col_wb")) + '</span><span class="num">' + esc(t("col_n")) +
      '</span><span class="num">' + t("col_wdl") + '</span><span class="num">' + esc(t("col_wr")) + '</span><span class="num">' + esc(t("col_exp")) + '</span><span class="num">' + esc(t("col_diff")) + "</span></div>" +
      rows.map(function (w, i) {
        var d = w.wr != null ? Math.round(100 * (w.wr - w.exp)) : null;
        return '<div class="tr wt' + (i % 2 ? " alt" : "") + '"><span class="ell">' + sw(w.key) + wbHtml(w.name) + '</span><span class="num">' + w.n + '</span><span class="num">' + rec(w.W, w.D, w.L) +
          '</span><span class="num">' + pct(w.wr) + '</span><span class="num dim">' + pct(w.exp) + '</span><span class="num ' + (d > 0 ? "good" : d < 0 ? "bad" : "dim") + '">' + (d == null ? "–" : sign(d)) + "</span></div>";
      }).join("") + "</div></div>";
  }
  function countryShort() {
    var rows = D.countries.slice().sort(function (a, b) { return b.wcp - a.wcp; }).slice(0, 8);
    return '<div class="tscroll"><div class="tbl" style="min-width:460px"><div class="tr head ct"><span>' + esc(t("col_country")) + '</span><span class="num">' + esc(t("col_n")) +
      '</span><span class="num">' + t("col_wdl") + '</span><span class="num">' + esc(t("col_wr")) + '</span><span class="num">' + esc(t("col_wcp")) + "</span></div>" +
      rows.map(function (c, i) {
        return '<div class="tr ct' + (i % 2 ? " alt" : "") + '"><span class="ell">' + esc(countryName(c.key)) + '<span class="cc">' + esc(c.key) + '</span></span><span class="num">' + c.n +
          '</span><span class="num">' + rec(c.W, c.D, c.L) + '</span><span class="num">' + pct(c.wr) + '</span><span class="num"><b>' + nf(c.wcp, 1) + "</b></span></div>";
      }).join("") + "</div></div>";
  }
  function accHtml(acc) {
    if (!acc.n) return '<p class="empty">' + esc(t("no_results")) + "</p>";
    var rows = D.accuracy.map(function (a) {
      var p = a.n ? a.hit / a.n : 0, part = D.cards.some(function (c) { return c.round === a.round && !c.done; });
      return '<div class="acc"><span>' + esc(a.round <= D.event.groupRounds ? t("acc_round", { r: a.round }) : t("rb_short", { k: a.round - D.event.groupRounds })) +
        '</span><span class="ab"><i class="' + (part ? "part" : "") + '" style="width:' + Math.round(100 * p) + '%"></i></span><span class="num"><span class="p">' + pct(p) + '</span><span>·</span><span class="h">' + a.hit + "</span><span>/</span><span class=\"h\">" + a.n + "</span></span></div>";
    }).join("");
    return rows + '<div class="brier"><div><b>' + pct(acc.h / acc.n) + "</b><small>" + esc(t("acc_rate")) + "</small></div><div><b>" + nf(acc.b, 3) + "</b><small>" + esc(t("acc_brier")) +
      '</small></div></div><p class="note">' + esc(t("acc_note")) + "</p>";
  }
  function perfHtml() {
    var rows = D.players.filter(function (p) { return p.mPlayed; }).sort(function (a, b) { return (b.actW - b.expW) - (a.actW - a.expW); });
    if (!rows.length) return '<p class="empty">' + esc(t("no_results")) + "</p>";
    rows = rows.slice(0, 4).concat(rows.length > 8 ? rows.slice(-4) : []);
    return '<div class="tscroll"><div class="tbl" style="min-width:500px"><div class="tr head pt"><span>' + esc(t("col_player")) + "</span><span>" + esc(t("col_wb")) + '</span><span class="num">' + t("col_wdl") +
      '</span><span class="num">' + esc(t("col_expw")) + '</span><span class="num">' + esc(t("col_diff")) + "</span></div>" +
      rows.map(function (p, i) {
        var d = p.actW - p.expW;
        return '<div class="tr pt' + (i % 2 ? " alt" : "") + '"><span class="ell">' + pn(p.id) + cc(p) + '</span><span class="ell">' + sw(p.wb) + wbHtml(p.warband) + '</span><span class="num">' + rec(p.W, p.D, p.L) +
          '</span><span class="num dim">' + nf(p.expW, 1) + '</span><span class="num ' + (d > 0 ? "good" : "bad") + '">' + sign(d, 1) + "</span></div>";
      }).join("") + '</div></div><p class="note">' + esc(t("perf_note")) + "</p>";
  }

  // ---------- tab: warbands ----------
  function renderWarbands() {
    var rows = D.warbands.slice().sort(function (a, b) { return ((wrOf(b) != null ? wrOf(b) : b.exp) - (wrOf(a) != null ? wrOf(a) : a.exp)) || b.n - a.n; });
    var html = tilesHtml() + panel(led(esc(t("wb_panel")), esc(t("wb_all", { n: rows.length, p: D.players.length }))) + '<div class="controls"><span>' + esc(t("wb_click")) + "</span></div>" +
      '<div class="tscroll"><div class="tbl" style="min-width:980px"><div class="tr head wft"><span>' + esc(t("col_wb")) + '</span><span class="num">' + esc(t("col_n")) + '</span><span class="num">' + t("col_wdl") +
      "</span><span>" + esc(t("col_wr")) + '</span><span class="num">' + esc(t("col_exp")) + '</span><span class="num">' + esc(t("col_diff")) + '</span><span class="num">' + esc(t("col_advn")) + "</span><span>" + esc(t("col_best")) + "</span></div>" +
      rows.map(function (w, i) {
        var d = w.wr != null ? Math.round(100 * (w.wr - w.exp)) : null, open = openWb === w.key, best = P[w.best];
        var row = '<div class="tr wft click' + (i % 2 ? " alt" : "") + (open ? " open" : "") + '" data-wb="' + esc(w.key) + '" style="--tc:' + wbColor(w.key) + '"><span class="ell">' + sw(w.key) + wbHtml(w.name) +
          '</span><span class="num">' + w.n + '</span><span class="num">' + rec(w.W, w.D, w.L) + '</span><span class="wbar"><span><i style="width:' + Math.round(100 * (w.wr || 0)) + '%"></i></span><b>' + pct(w.wr) +
          '</b></span><span class="num dim">' + pct(w.exp) + '</span><span class="num ' + (d > 0 ? "good" : d < 0 ? "bad" : "dim") + '">' + (d == null ? "–" : sign(d)) + '</span><span class="num dim">' + nf(w.adv, 1) +
          '</span><span class="ell">' + (best && w.W + w.D + w.L ? pn(best.id) + " " + rec(best.W, best.D, best.L) : "–") + "</span></div>";
        if (open) row += '<div class="sub-rows">' + D.players.filter(function (p) { return p.wb === w.key; }).sort(function (a, b) { return b.tp - a.tp || (b.ow || 0) - (a.ow || 0) || b.pBracket - a.pBracket; }).map(function (p) {
          return '<div class="srow"><b>' + pn(p.id) + cc(p) + "</b><span>" + esc(t("player_group", { g: p.group || "–" })) + "</span><span>" + rec(p.W, p.D, p.L) + "</span><span>" + (isBracket() ? pct(p.pTitle, 1) : advPct(p)) + "</span><span>" + (p.rating || "") + "</span></div>";
        }).join("") + "</div>";
        return row;
      }).join("") + '</div></div><p class="note">' + esc(t("wb_note")) + "</p>", ' style="margin-bottom:18px"');
    html += '<div class="grid g-2">' + panel(led(esc(t("scatter")), esc(t("scatter_min"))) + scatter() + '<p class="note">' + esc(t("scatter_note")) + "</p>") +
      panel(led(esc(t("matrix")), esc(t("matrix_top"))) + matrix() + '<p class="note">' + esc(t("matrix_note")) + "</p>") + "</div>";
    return html;
  }
  function scatter() {
    var pts = D.warbands.filter(function (w) { return w.n >= 3 && w.wr != null; });
    if (!pts.length) return '<p class="empty">' + esc(t("no_results")) + "</p>";
    var X0 = 56, X1 = 620, Y0 = 310, Y1 = 20, LO = 0.2, HI = 0.8;
    function sx(v) { return X0 + (X1 - X0) * (Math.max(LO, Math.min(HI, v)) - LO) / (HI - LO); }
    function sy(v) { return Y0 - (Y0 - Y1) * (Math.max(LO, Math.min(HI, v)) - LO) / (HI - LO); }
    var g = "";
    [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8].forEach(function (v) {
      g += '<line class="grid-l" x1="56" x2="620" y1="' + sy(v) + '" y2="' + sy(v) + '"></line><line class="grid-l" x1="' + sx(v) + '" x2="' + sx(v) + '" y1="20" y2="310"></line>' +
        '<text class="axis" x="48" y="' + (sy(v) + 4) + '" text-anchor="end">' + pct(v) + '</text><text class="axis" x="' + sx(v) + '" y="328" text-anchor="middle">' + pct(v) + "</text>";
    });
    // labels must not cover each other (or other dots): try right, left, then above / below; the rightmost dot picks first,
    // so of two dots on top of each other one is labelled to the right and the other to the left
    var items = pts.map(function (w) {
      return { w: w, x: sx(w.exp), y: sy(w.wr), r: 5 + w.n * 1.2, name: w.name.replace(/^The /, "") };
    }).sort(function (a, b) { return b.x - a.x; });
    var boxes = items.map(function (p) { return { l: p.x - p.r, r: p.x + p.r, t: p.y - p.r, b: p.y + p.r, own: p }; });
    items.forEach(function (p) {
      var tw = p.name.length * 6.3, best = null;
      [["start", 0], ["end", 0], ["start", -14], ["start", 14], ["end", -14], ["end", 14], ["start", -28], ["start", 28], ["end", -28], ["end", 28]].some(function (c) {
        var x = c[0] === "start" ? p.x + p.r + 4 : p.x - p.r - 4, l = c[0] === "start" ? x : x - tw;
        var box = { l: l, r: l + tw, t: p.y + c[1] - 7, b: p.y + c[1] + 7 };
        var bad = boxes.reduce(function (sum, o) {
          if (o.own === p) return sum;
          return sum + Math.max(0, Math.min(box.r, o.r) - Math.max(box.l, o.l)) * Math.max(0, Math.min(box.b, o.b) - Math.max(box.t, o.t));
        }, 0) + (box.l < 0 || box.r > 640 ? 1e6 : 0);
        if (!best || bad < best.bad) best = { bad: bad, box: box, x: x, y: p.y + c[1] + 4, anchor: c[0] };
        return !bad;
      });
      p.label = best;
      boxes.push(best.box);
    });
    var dots = items.map(function (p) {
      return '<circle cx="' + p.x + '" cy="' + p.y + '" r="' + p.r + '" style="fill:' + wbColor(p.w.key) + ';fill-opacity:.75;stroke:' + wbColor(p.w.key) + '"></circle>';
    }).join("") + items.map(function (p) {   // all labels above all dots
      return '<text class="axis" x="' + p.label.x + '" y="' + p.label.y + '" text-anchor="' + p.label.anchor + '" style="fill:var(--ink)">' + esc(p.name) + "</text>";
    }).join("");
    return '<svg class="chart" viewBox="0 0 640 360" role="img" aria-label="' + esc(t("scatter")) + '">' + g + '<line x1="' + sx(LO) + '" y1="' + sy(LO) + '" x2="' + sx(HI) + '" y2="' + sy(HI) + '" style="stroke:var(--ink-2);stroke-dasharray:5 5"></line>' +
      '<text class="axis" x="338" y="352" text-anchor="middle">' + esc(t("scatter_x")) + '</text><text class="axis" x="14" y="165" text-anchor="middle" transform="rotate(-90 14 165)">' + esc(t("scatter_y")) + "</text>" + dots + "</svg>";
  }
  function matrix() {
    var res = {};
    D.cards.forEach(function (c) {
      if (!c.done || !c.b || !P[c.a] || !P[c.b]) return;
      var a = P[c.a].wb, b = P[c.b].wb, s = c.w === "a" ? 1 : c.w === "b" ? 0 : 0.5;
      (res[a + "|" + b] = res[a + "|" + b] || [0, 0]); res[a + "|" + b][0] += s; res[a + "|" + b][1] += 1;
      (res[b + "|" + a] = res[b + "|" + a] || [0, 0]); res[b + "|" + a][0] += 1 - s; res[b + "|" + a][1] += 1;
    });
    var top = D.warbands.slice().sort(function (a, b) { return b.n - a.n; }).slice(0, 6);
    var head = '<span class="h"></span>' + top.map(function (w) { return '<span class="h" title="' + esc(w.name) + '">' + esc(w.name.replace(/^The /, "").split(" ")[0].replace(/'s$/, "")) + "</span>"; }).join("");
    var body = top.map(function (r) {
      return '<span class="rh">' + sw(r.key) + "<span>" + esc(r.name.replace(/^The /, "")) + "</span></span>" + top.map(function (c) {
        if (r.key === c.key) return '<span class="c self">–</span>';
        var v = res[r.key + "|" + c.key];
        if (!v) return '<span class="c" style="background:var(--row-alt)">–</span>';
        var p = v[0] / v[1], small = v[1] < 3, col = p > 0.5 ? "var(--c1)" : p < 0.5 ? "var(--c5)" : "var(--ink-2)";
        return '<span class="c" style="background:' + (small ? "var(--row-alt)" : "color-mix(in srgb, " + col + " " + Math.round(Math.abs(p - 0.5) * 70 + 8) + "%, transparent)") + '">' + pct(p) + "<small>" + esc(t("games_n", { n: v[1] })) + "</small></span>";
      }).join("");
    }).join("");
    return '<div class="mx">' + head + body + "</div>";
  }

  // ---------- tab: countries ----------
  function renderCountries() {
    var rows = D.countries.slice().sort(function (a, b) { return b.wcp - a.wcp; });
    var html = tilesHtml() + panel(led(esc(t("country_panel")), esc(t("countries_all", { n: rows.length, p: D.players.length }))) + '<div class="controls"><span>' + esc(t("country_click")) + "</span></div>" +
      '<div class="tscroll"><div class="tbl" style="min-width:1040px"><div class="tr head cft"><span>' + esc(t("col_country")) + '</span><span class="num">' + esc(t("col_n")) + '</span><span class="num">' + t("col_wdl") +
      "</span><span>" + esc(t("col_wr")) + '</span><span class="num">' + esc(t("col_exp")) + '</span><span class="num">' + esc(t("col_diff")) + '</span><span class="num">' + esc(t("col_wcp")) + '</span><span class="num">' + esc(t("col_advn")) + "</span><span>" + esc(t("col_best")) + "</span></div>" +
      rows.map(function (c, i) {
        var d = c.wr != null ? Math.round(100 * (c.wr - c.exp)) : null, open = openCountry === c.key, best = P[c.best];
        var row = '<div class="tr cft click' + (i % 2 ? " alt" : "") + (open ? " open" : "") + '" data-country="' + esc(c.key) + '"><span class="ell">' + esc(countryName(c.key)) + '<span class="cc">' + esc(c.key) +
          '</span></span><span class="num">' + c.n + '</span><span class="num">' + rec(c.W, c.D, c.L) + '</span><span class="wbar"><span><i style="width:' + Math.round(100 * (c.wr || 0)) + '%"></i></span><b>' + pct(c.wr) +
          '</b></span><span class="num dim">' + pct(c.exp) + '</span><span class="num ' + (d > 0 ? "good" : d < 0 ? "bad" : "dim") + '">' + (d == null ? "–" : sign(d)) + '</span><span class="num"><b>' + nf(c.wcp, 1) +
          '</b></span><span class="num dim">' + nf(c.adv, 1) + '</span><span class="ell">' + (best && c.W + c.D + c.L ? pn(best.id) + " " + rec(best.W, best.D, best.L) : "–") + "</span></div>";
        if (open) row += '<div class="sub-rows">' + D.players.filter(function (p) { return p.country === c.key; }).sort(function (a, b) { return b.tp - a.tp || (b.ow || 0) - (a.ow || 0) || b.expWcp - a.expWcp; }).map(function (p) {
          return '<div class="srow"><b>' + pn(p.id) + "</b><span>" + sw(p.wb) + wbHtml(p.warband) + "</span><span>" + esc(t("player_group", { g: p.group || "–" })) + "</span><span>" + rec(p.W, p.D, p.L) + "</span><span>" + nf(p.expWcp, 1) + " WCP</span></div>";
        }).join("") + "</div>";
        return row;
      }).join("") + '</div></div><p class="note">' + esc(t("country_note")) + " " + esc(t("country_how")) + "</p>", ' style="margin-bottom:18px"');
    html += '<div class="grid g-2">' + panel(led(esc(t("wcp_panel")), null) + wcpBars(rows.slice(0, 8)) + '<p class="note">' + esc(t("wcp_note")) + "</p>") +
      panel(led(esc(t("regions")), esc(t("regions_by"))) + regions() + '<p class="note">' + esc(t("regions_note")) + "</p>") + "</div>";
    return html;
  }
  function wcpBars(rows) {
    var shades = ["var(--c2)", "color-mix(in srgb, var(--c2) 78%, var(--panel))", "color-mix(in srgb, var(--c2) 58%, var(--panel))",
      "color-mix(in srgb, var(--c2) 40%, var(--panel))", "color-mix(in srgb, var(--c2) 26%, var(--panel))"];
    var max = rows.length ? rows[0].wcp : 1;
    return rows.map(function (c) {
      var ps = D.players.filter(function (p) { return p.country === c.key; }).sort(function (a, b) { return b.expWcp - a.expWcp; }).slice(0, 5);
      return '<div class="wcp"><span class="ell">' + esc(countryName(c.key)) + '<span class="cc">' + esc(c.key) + '</span></span><span class="stack">' +
        ps.map(function (p, i) { return '<i title="' + esc(p.name + ": " + nf(p.expWcp, 1)) + '" style="width:' + (100 * p.expWcp / max).toFixed(1) + "%;background:" + shades[i] + '"></i>'; }).join("") +
        '</span><span class="num"><b>' + nf(c.wcp, 1) + "</b></span></div>";
    }).join("");
  }
  function regions() {
    var r = {};
    D.players.forEach(function (p) { var x = r[p.region] = r[p.region] || { n: 0, W: 0, D: 0, L: 0, adv: 0 }; x.n++; x.W += p.W; x.D += p.D; x.L += p.L; x.adv += p.pBracket; });
    return '<div class="tbl"><div class="tr head rgt"><span>Region</span><span class="num">' + esc(t("col_n")) + '</span><span class="num">' + t("col_wdl") + "</span><span>" + esc(t("col_wr")) + '</span><span class="num">' + esc(t("col_advn")) + "</span></div>" +
      Object.keys(r).sort(function (a, b) { return r[b].n - r[a].n; }).map(function (k, i) {
        var x = r[k], n = x.W + x.D + x.L, wr = n ? (x.W + x.D / 2) / n : null;
        return '<div class="tr rgt' + (i % 2 ? " alt" : "") + '"><span class="ell">' + esc(k) + '</span><span class="num">' + x.n + '</span><span class="num">' + rec(x.W, x.D, x.L) +
          '</span><span class="pbar"><span><i style="width:' + Math.round(100 * (wr || 0)) + '%"></i></span><b>' + pct(wr) + '</b></span><span class="num dim">' + nf(x.adv, 1) + "</span></div>";
      }).join("") + "</div>";
  }

  // ---------- tab: players ----------
  function playerRows() {
    var bracket = isBracket();
    var rows = D.players.slice().sort(function (a, b) { return (b.tp - a.tp) || ((b.ow || 0) - (a.ow || 0)) || (b.glory - a.glory) || (a.expPlace - b.expPlace); });
    rows.forEach(function (p, i) { p.rank = i + 1; });
    var q = search.trim().toLowerCase();
    if (q) rows = rows.filter(function (p) { return (p.name + " " + p.warband + " " + (p.country || "") + " " + countryName(p.country || "") + " " + p.aliases.join(" ") + " " + (p.hidden || []).join(" ")).toLowerCase().indexOf(q) >= 0; });
    if (groupFilter) rows = rows.filter(function (p) { return p.group === groupFilter; });
    var key = { rank: function (p) { return p.rank; }, name: function (p) { return p.name.toLowerCase(); }, wb: function (p) { return p.warband; }, group: function (p) { return p.group; },
      rec: function (p) { return -p.tp; }, ow: function (p) { return -(p.ow || 0); }, chance: function (p) { return -(bracket ? p.pTitle : p.pBracket); }, pm: function (p) { return -(p.actW - p.expW); } }[sortKey];
    rows.sort(function (a, b) { var x = key(a), y = key(b); return (x < y ? -1 : x > y ? 1 : 0) * sortDir; });
    return rows;
  }
  function renderPlayers() {
    var bracket = isBracket(), rows = playerRows(), gs = {};
    D.players.forEach(function (p) { if (p.group) gs[p.group] = 1; });
    function th(k, label, num) { return '<span class="sort' + (sortKey === k ? " on" : "") + (num ? " num" : "") + '" data-sort="' + k + '">' + esc(label) + (sortKey === k ? (sortDir > 0 ? " ▾" : " ▴") : "") + "</span>"; }
    var table = panel(led(esc(t("players")), D.players.length) + '<div class="controls"><input class="search" id="search" type="search" aria-label="' + esc(t("search")) + '" placeholder="' + esc(t("search")) + '" value="' + esc(search) + '">' +
      '<span class="seg">' + ['<a href="#players" data-grp="0" class="' + (groupFilter ? "" : "on") + '">' + esc(t("all")) + "</a>"].concat(Object.keys(gs).sort(byNum).map(function (g) { return '<a href="#players" data-grp="' + g + '" class="' + (groupFilter === +g ? "on" : "") + '">' + esc(t("grp_short", { g: g })) + "</a>"; })).join("") + "</span></div>" +
      '<div class="tscroll"><div class="tbl" style="min-width:680px"><div class="tr head plt">' + th("rank", "#") + th("name", t("col_player")) + th("wb", t("col_wb")) + th("group", t("col_grp")) + th("rec", t("col_wdl"), 1) + th("ow", t("col_ow"), 1) +
      th("chance", bracket ? t("col_chance_b") : t("col_chance"), 1) + th("pm", t("col_pm"), 1) + "</div>" +
      rows.map(function (p, i) {
        var d = p.mPlayed ? p.actW - p.expW : null;
        return '<div class="tr plt click' + (i % 2 ? " alt" : "") + (selPlayer === p.id ? " sel" : "") + '" data-pid="' + esc(p.id) + '"><span class="dim">' + p.rank + '</span><span class="ell">' + esc(p.name) + cc(p) +
          '</span><span class="ell">' + sw(p.wb) + wbHtml(p.warband) + "</span><span>" + (p.group || "–") + '<span class="tier" style="--tc:' + (TIER[p.tier] || "var(--muted)") + ';display:inline-block;margin-left:6px;width:20px">' + esc(TIER_NO[p.tier] || "") + "</span></span>" +
          '<span class="num">' + rec(p.W, p.D, p.L) + '</span><span class="num dim">' + (p.ow == null ? "–" : pct(p.ow)) + '</span><span class="num"><b>' + (bracket ? pct(p.pTitle, 1) : advPct(p)) +
          '</b></span><span class="num ' + (d > 0 ? "good" : d < 0 ? "bad" : "dim") + '">' + (d == null ? "–" : sign(d, 1)) + "</span></div>";
      }).join("") + '</div></div><p class="note">' + esc(t("players_note")) + "</p>");
    return tilesHtml() + '<div class="grid g-ov1">' + table + detailHtml() + "</div>";
  }
  function detailHtml() {
    var p = P[selPlayer];
    if (!p) return panel(led(esc(t("detail")), null) + '<p class="empty">' + esc(t("detail_pick")) + "</p>");
    var pr = (D.profiles || {})[p.id] || {}, d = p.mPlayed ? p.actW - p.expW : null;
    var mt = D.cards.filter(function (c) { return c.a === p.id || c.b === p.id; }).sort(function (a, b) { return a.round - b.round; });
    var matches = mt.map(function (c, i) {
      var me = c.a === p.id ? "a" : "b", o = P[me === "a" ? c.b : c.a], chance = c.p == null ? null : (me === "a" ? c.p : 1 - c.p);
      var res = !c.done ? t("playing") : c.w === "d" ? "R" : (c.w === me ? (lang === "cs" ? "V" : "W") : (lang === "cs" ? "P" : "L"));
      var scr = c.score ? (me === "a" ? c.score : c.score.split(":").reverse().join(":")) : "";
      return '<div class="tr mt' + (i % 2 ? " alt" : "") + '"><span class="dim">' + (c.round <= D.event.groupRounds ? t("r_short", { r: c.round }) : t("rb_short", { k: c.round - D.event.groupRounds })) +
        '</span><span class="ell">' + (o ? pn(o.id) : "–") + '</span><span class="ell">' + (o ? sw(o.wb) + wbHtml(o.warband) : "") + '</span><span class="num ' + (c.w === me ? "good" : c.done && c.w !== "d" ? "bad" : "dim") + '">' + esc(scr || res) +
        '</span><span class="num dim">' + (chance == null ? "–" : pct(chance)) + "</span><span>" + (c.hit == null ? "" : icon(c.hit, "mark")) + "</span></div>";
    }).join("");
    var h2h = (pr.h2h || []).filter(function (h) { return P[h[0]]; }).slice(0, 10).map(function (h, i) {
      return '<div class="tr ht' + (i % 2 ? " alt" : "") + '"><span class="ell">' + pn(h[0]) + '</span><span class="num">' + rec(h[1], h[2], h[3]) + '</span><span class="ell dim">' + esc(h[5] || "") + (h[4] ? " · " + esc(h[4]) : "") + "</span></div>";
    }).join("");
    var bracket = isBracket();
    return panel(led(esc(t("detail")), esc(t("player_group", { g: p.group || "–" }))) +
      '<div class="pname"><h2>' + esc(p.name) + "</h2>" + cc(p) + '<span class="tier" style="--tc:' + (TIER[p.tier] || "var(--muted)") + ';display:inline-block;width:22px">' + esc(TIER_NO[p.tier] || "") + "</span></div>" +
      '<div class="psub"><span>' + sw(p.wb) + wbHtml(p.warband) + "</span>" + (p.aliases.length ? "<span>" + esc(t("aliases", { a: p.aliases.join(", ") })) + "</span>" : "") +
      "<span>" + esc(p.sources.map(function (s) { return { bcp: "BCP", sg: "Shadeglass", ch: "ChampionsHub" }[s] || s; }).join(" · ")) + "</span>" + (p.team ? "<span>" + esc(p.team) + "</span>" : "") + "</div>" +
      '<div class="prof"><div><b>' + (p.rating || "–") + "</b><small>" + esc(t("p_rating")) + "</small></div>" +
      "<div><b>" + (pr.events || 0) + "</b><small>" + esc(t("p_events", { wr: pct(pr.wr) })) + "</small></div>" +
      "<div><b>" + (pr.eventsW || 0) + "</b><small>" + esc(t("p_eventsw", { wb: p.warband, wr: pct(pr.wrW) })) + "</small></div>" +
      "<div><b>" + advPct(p) + "</b><small>" + esc(t("p_adv")) + "</small></div>" +
      "<div><b>" + pct(p.pTitle, 1) + "</b><small>" + esc(t("p_title")) + "</small></div>" +
      '<div><b class="' + (d > 0 ? "good" : d < 0 ? "bad" : "") + '">' + (d == null ? "–" : sign(d, 1)) + "</b><small>" + esc(t("p_perf")) + "</small></div></div>" +
      "<h3>" + esc(t("matches")) + "</h3>" + (matches ? '<div class="tbl" style="margin-bottom:14px"><div class="tr head mt"><span>' + esc(t("col_round")) + "</span><span>" + esc(t("col_opp")) + "</span><span>" + esc(t("col_wb")) +
        '</span><span class="num">' + esc(t("col_res")) + '</span><span class="num">' + esc(t("col_p")) + "</span><span></span></div>" + matches + "</div>" : '<p class="empty">' + esc(t("no_results")) + "</p>") +
      "<h3>" + esc(t("h2h")) + "</h3>" + (h2h ? '<div class="tbl"><div class="tr head ht"><span>' + esc(t("col_opp")) + '</span><span class="num">' + t("col_vp") + "</span><span>" + esc(t("col_last")) + "</span></div>" + h2h + "</div>" : '<p class="empty">' + esc(t("none")) + "</p>") +
      '<p class="note">' + esc(t("detail_note")) + "</p>");
  }

  // ---------- events ----------
  function lightPlayer(on, ev) {
    if (D.currentRound <= D.event.groupRounds + 1) return;       // in the first round of the bracket a player has no path yet
    var seat = ev.target.closest && ev.target.closest(".bracket2 .seat");
    if (!seat) return;
    var link = seat.querySelector("a.pn");
    if (!link) return;
    var id = link.getAttribute("href").split("/").pop();
    Array.prototype.forEach.call(document.querySelectorAll(".bracket2 .seat"), function (s) {
      var l = s.querySelector("a.pn");
      s.classList.toggle("lit", on && !!l && l.getAttribute("href").split("/").pop() === id);
    });
  }
  document.addEventListener("mouseover", function (ev) { lightPlayer(true, ev); });
  document.addEventListener("mouseout", function (ev) { lightPlayer(false, ev); });
  document.addEventListener("click", function (ev) {
    var rn = ev.target.closest("[data-rnav]");
    if (rn) {
      if (!rn.disabled) {
        var a = rn.getAttribute("data-rnav");
        if (a === "groups") viewRound = D.event.groupRounds; else navRound(+a);
        bracketCentered = false;
        render();
      }
      return;
    }
    var ln = ev.target.closest("[data-lnav]");
    if (ln) {
      if (!ln.disabled) {
        var pr = ln.getAttribute("data-lnav").split(":"), key = pr[0], G = D.event.groupRounds, cur = D.currentRound;
        var n = (lowRound[key] == null ? cur : lowRound[key]) + (+pr[1]);
        n = Math.max(key === "out" ? G + 2 : G + 1, Math.min(cur, n));
        lowRound[key] = n === cur ? null : n;
        render();
      }
      return;
    }
    var tg = ev.target.closest("[data-tgrp]");
    if (tg) {
      var g = tg.getAttribute("data-tgrp");
      if (hiddenGroups[g]) delete hiddenGroups[g]; else hiddenGroups[g] = 1;
      try { localStorage.setItem(HIDE_KEY, JSON.stringify(hiddenGroups)); } catch (e) { /* storage blocked: only for this visit */ }
      render();
      return;
    }
    var tip = ev.target.closest("button[data-tip]");
    if (tip) { toggleTip(tip); return; }
    if (ev.target.closest(".mk")) return;   // a tap on a badge only shows its hint
    var card = ev.target.closest("[data-card]");
    if (card && !ev.target.closest("a")) { toggleMark(card); return; }
    var el = ev.target.closest("[data-wb],[data-country],[data-sort],[data-grp],[data-pid],[data-goto]");
    if (!el) return;
    if (el.hasAttribute("data-wb")) { openWb = openWb === el.getAttribute("data-wb") ? null : el.getAttribute("data-wb"); render(); }
    else if (el.hasAttribute("data-country")) { openCountry = openCountry === el.getAttribute("data-country") ? null : el.getAttribute("data-country"); render(); }
    else if (el.hasAttribute("data-sort")) { var k = el.getAttribute("data-sort"); sortDir = sortKey === k ? -sortDir : 1; sortKey = k; render(); }
    else if (el.hasAttribute("data-grp")) { ev.preventDefault(); groupFilter = +el.getAttribute("data-grp"); render(); }
    else if (el.hasAttribute("data-pid") && !ev.target.closest("a")) { location.hash = "players/" + el.getAttribute("data-pid"); }
    else if (el.hasAttribute("data-goto") && ev.target.closest(".led")) { location.hash = el.getAttribute("data-goto"); }
  });
  document.addEventListener("input", function (ev) {
    if (ev.target.id === "search") { search = ev.target.value; render(); }
    else if (ev.target.getAttribute && ev.target.getAttribute("data-q")) { qs[ev.target.getAttribute("data-q")] = ev.target.value; render(); }
  });
  window.addEventListener("hashchange", function () { route(); if (tab === "players" && selPlayer) window.scrollTo(0, 0); });
  route();
  load();
  setInterval(load, REFRESH);
  setInterval(function () { if (tab === "now") tick(); showUpdated(); }, 1000);
})();
