/* 메인 화면: 사이드바(서비스 목록), 냅냥 요약, 상태 탭, 표, 상세·메모 패널. 전역 NapiApp.
 * 보안냥이 안에서는 mount.js 가 NapiApp.start(pywebview.api.sleepy, 냅냥 영역)으로 시작한다
 * (?mock=1 이면 mock-api.js 가 같은 이름으로 대신한다). 대화상자는 냅냥 영역 안에 붙인다.
 * onScan → scan.js(NapiScan), onAddService / onSettings → settings.js(NapiSettings).
 * openModal은 두 화면이 함께 쓰는 대화상자다.
 */
(function (root) {
  "use strict";
  var R = root.NapiRender;
  var el = R.el;
  var doc = root.document;
  var WINDOWS = [["90", "90일"], ["180", "180일"], ["365", "1년"], ["all", "전체"]];

  var state = {
    config: null,
    configPath: "",
    results: {},
    error: null,
    defaultProbePatterns: [], // get_state의 default_probe_patterns (설정 화면의 스캐너 패턴 기본값)
    current: null,
    result: null,
    window: "365",
    view: { status: "all", query: "", method: "", tag: "", notedOnly: false, sort: null, fresh: true },
    detailKey: null,
    legacy: null,          // 예전 napi 데이터 가져오기 안내 (legacy_status 결과)
    legacyDismissed: false
  };
  var api = null;
  var rootEl = null;       // 냅냥 영역(.sleepy). 대화상자를 여기에 붙인다
  var toastTimer = null;
  var tableBox = null;
  var rowCount = null;

  function $(id) { return doc.getElementById(id); }

  // 냅냥 화면이 숨어 있으면(홈·설정을 보는 중) 본체 레일과 알림으로 불러 준다.
  function hidden() { return !!(rootEl && rootEl.closest("[hidden]")); }
  function callShell(text) {
    if (hidden() && root.SecCats && root.SecCats.attention) root.SecCats.attention("sleepy", text);
  }

  function toast(text) {
    callShell(text);
    var t = $("toast");
    t.textContent = text;
    t.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { t.classList.remove("show"); }, 2600);
  }

  function isError(res) { return res && typeof res === "object" && res.ok === false && "error" in res; }

  function clear(n) { while (n.firstChild) n.removeChild(n.firstChild); }

  function svgNode(markup) {
    var t = doc.createElement("template");
    t.innerHTML = markup; // NapiCat 고정 SVG
    return t.content.firstChild;
  }

  function services() { return (state.config && state.config.services) || []; }

  // ------------------------------------------------------------ load

  function loadState() {
    return api.get_state().then(function (st) {
      if (isError(st)) {
        state.error = st.error;
        state.config = { services: [], settings: {} };
        state.results = {};
      } else {
        state.config = st.config || { services: [], settings: {} };
        state.configPath = st.config_path || "";
        state.results = st.results || {};
        state.error = st.error || null;
        if (Array.isArray(st.default_probe_patterns)) state.defaultProbePatterns = st.default_probe_patterns.slice();
      }
      var settings = state.config.settings || {};
      if (!state.windowTouched && settings.default_window) state.window = String(settings.default_window);
      var names = services().map(function (s) { return s.name; });
      if (names.indexOf(state.current) < 0) state.current = names.length ? names[0] : null;
      renderSidebar();
      if (names.length || !api.legacy_status) { state.legacy = null; return; }
      return api.legacy_status().then(function (res) { state.legacy = isError(res) ? null : res; });
    });
  }

  // 예전 napi 데이터 가져오기 카드 (서비스가 하나도 없고 가져올 게 있을 때)
  function legacyCard() {
    var lg = state.legacy;
    if (!lg || !lg.available || state.legacyDismissed) return null;
    var card = el("section", { class: "legacy-card", id: "legacy-card", "aria-label": "예전 napi 설정 가져오기" },
      el("h3", null, "예전 napi 설정이 있어요"),
      el("p", null, lg.path + " 에서 서비스·결과·메모를 가져와요. 원본은 그대로 둬요."));
    var go = el("button", { type: "button", class: "btn pri", onclick: function () {
      go.disabled = true;
      api.import_legacy().then(function (res) {
        go.disabled = false;
        if (isError(res)) { toast(res.error); return; }
        toast("가져왔어요: " + res.copied + "개 (이미 있어서 건너뜀 " + res.skipped + "개)");
        return refresh();
      });
    } }, "가져오기");
    var skip = el("button", { type: "button", class: "btn", onclick: function () {
      state.legacyDismissed = true;
      renderMain();
    } }, "새로 시작");
    card.appendChild(el("div", { class: "legacy-btns" }, go, skip));
    return card;
  }

  function loadResult() {
    if (!state.current) { state.result = null; return Promise.resolve(); }
    var name = state.current;
    return api.get_result(name).then(function (r) {
      if (name !== state.current) return;
      if (isError(r)) { state.result = null; toast(r.error); return; }
      state.result = r || null;
    });
  }

  function refresh() {
    return loadState().then(loadResult).then(function () { renderMain(); renderDetailFor(state.detailKey); });
  }

  function selectService(name) {
    if (name === state.current) return Promise.resolve();
    state.current = name;
    state.view = { status: "all", query: "", method: "", tag: "", notedOnly: false, sort: null, fresh: true };
    closeDetail();
    renderSidebar();
    return loadResult().then(renderMain);
  }

  // ------------------------------------------------------------ sidebar

  function renderSidebar() {
    var logo = $("logo");
    if (!logo.querySelector("svg")) logo.insertBefore(svgNode(root.NapiCat.face("asleep")), logo.firstChild);
    var list = $("svc-list");
    clear(list);
    services().forEach(function (s) {
      var r = state.results[s.name];
      var badge = r ? el("span", { class: "zz", title: "잠든 API " + r.sleeping + "개" }, R.fmtNum(r.sleeping))
        : el("small", null, "미스캔");
      var on = s.name === state.current;
      list.appendChild(el("button", {
        type: "button", class: "svc" + (on ? " on" : ""), "aria-current": on ? "true" : null, title: s.name,
        onclick: function () { selectService(s.name); }
      }, el("span", { class: "name" }, s.name), badge));
    });
    $("cfg-path").textContent = state.configPath || "—";
  }

  // ------------------------------------------------------------ main

  var LOCK_TITLE = "스캔 중이에요";

  function scanRunning(name) {
    return !!(name && root.NapiScan && root.NapiScan.isRunning && root.NapiScan.isRunning(name));
  }

  // 스캔 버튼·기간 선택 잠금. 원래 title은 data-title에 두고 풀 때 되돌린다.
  function setLock(node, on) {
    node.disabled = on;
    if (on) node.setAttribute("aria-disabled", "true");
    else node.removeAttribute("aria-disabled");
    var orig = node.getAttribute("data-title");
    if (on) node.setAttribute("title", LOCK_TITLE);
    else if (orig) node.setAttribute("title", orig);
    else node.removeAttribute("title");
  }

  // 화면의 스캔 버튼·기간 선택을 각자 서비스의 스캔 상태에 맞춘다 (scan.js가 시작·끝날 때 부른다).
  function syncScanLock() {
    var nodes = $("content").querySelectorAll("[data-scan-lock]");
    for (var i = 0; i < nodes.length; i++) setLock(nodes[i], scanRunning(nodes[i].getAttribute("data-scan-lock")));
  }

  function windowSelect() {
    var sel = el("select", { class: "sel", "aria-label": "분석 기간", title: "분석 기간", "data-title": "분석 기간", "data-scan-lock": state.current,
      onchange: function (e) { state.window = e.target.value; state.windowTouched = true; } });
    WINDOWS.forEach(function (w) {
      var o = el("option", { value: w[0] }, w[1]);
      if (w[0] === state.window) o.selected = true;
      sel.appendChild(o);
    });
    return sel;
  }

  function actionButtons(withExport) {
    var name = state.current;
    var sel = windowSelect();
    var scan = el("button", { type: "button", class: "btn pri", "data-scan-lock": name,
      onclick: function () { if (!scanRunning(name)) NapiApp.onScan(name, state.window); } }, "▶ 스캔");
    if (scanRunning(name)) { setLock(sel, true); setLock(scan, true); }
    return el("div", { class: "btns" },
      sel,
      scan,
      withExport ? el("button", { type: "button", class: "btn", onclick: function () { NapiApp.onExport(name, "html"); } }, "HTML") : null,
      withExport ? el("button", { type: "button", class: "btn", onclick: function () { NapiApp.onExport(name, "xlsx"); } }, "엑셀") : null,
      withExport ? el("button", { type: "button", class: "btn", onclick: function () { NapiApp.onExport(name, "pdf"); } }, "PDF") : null);
  }

  function renderMain() {
    var content = $("content");
    var keepScroll = content.scrollTop;
    clear(content);
    tableBox = null;
    rowCount = null;
    if (state.error) content.appendChild(el("div", { class: "banner", role: "alert" }, "⚠ 설정 파일을 읽지 못했어요: " + state.error));

    if (!state.current) {
      var card = legacyCard();
      if (card) content.appendChild(card);
      content.appendChild(el("div", { class: "empty-state" },
        svgNode(root.NapiCat.full({ animated: true })),
        el("h2", null, "아직 등록된 서비스가 없어요"),
        el("p", null, "왼쪽의 ＋ 서비스 추가를 눌러 주세요")));
      return;
    }
    var r = state.result;
    if (!r) {
      content.appendChild(el("div", { class: "empty-state" },
        svgNode(root.NapiCat.full({ animated: true })),
        el("h2", null, state.current),
        el("p", null, "아직 스캔하지 않았어요. ▶ 스캔을 눌러 주세요"),
        actionButtons(false)));
      return;
    }

    var hero = el("section");
    content.appendChild(hero);
    var parts = R.renderSummary(hero, r, { print: false });
    parts.actions.appendChild(actionButtons(true));

    var v = state.view;
    if (v.fresh) { v.status = R.defaultTab(r.counts); delete v.fresh; }
    var tabs = el("div");
    var line = el("p");
    content.appendChild(tabs);
    content.appendChild(line);
    var th = awakeDaysFor(r);
    function drawTabs() {
      R.renderTabs(tabs, r.counts, v.status, onTab, { thresholds: th, onHelp: openStatusHelp });
      R.renderStatusLine(line, v.status, th);
    }
    function onTab(k) { v.status = k; drawTabs(); drawTable(); }
    drawTabs();

    var main = el("div", { class: "main" });
    main.appendChild(filterBar(r));
    tableBox = el("div");
    main.appendChild(tableBox);
    content.appendChild(main);
    drawTable();
    content.scrollTop = keepScroll;
  }

  // 최근 기준 일수: 결과에 남은 값 → 설정의 thresholds → 모름(null, 기본 문구)
  function awakeDaysFor(r) {
    var n = R.awakeDays(r);
    if (n) return n;
    var svc = services().filter(function (s) { return s.name === state.current; })[0];
    return R.awakeDays(svc && svc.thresholds);
  }

  function openStatusHelp() {
    openModal({ title: "상태 설명", body: R.statusHelpTable(awakeDaysFor(state.result)), cls: "help-modal" });
  }

  function uniq(list) {
    var seen = {};
    return list.filter(function (x) { if (seen[x]) return false; seen[x] = true; return true; }).sort();
  }

  function filterBar(r) {
    var v = state.view;
    var apis = r.apis || [];
    var search = el("input", { class: "inp", type: "search", placeholder: "🔍 경로·summary·태그 검색", "aria-label": "검색" });
    search.value = v.query;
    search.addEventListener("input", function () { v.query = search.value; drawTable(); });

    function select(label, values, key) {
      var s = el("select", { class: "sel", "aria-label": label,
        onchange: function () { v[key] = s.value; drawTable(); } });
      s.appendChild(el("option", { value: "" }, label + " ▾"));
      values.forEach(function (x) {
        var o = el("option", { value: x }, x);
        if (x === v[key]) o.selected = true;
        s.appendChild(o);
      });
      return s;
    }
    var methods = uniq(apis.map(function (a) { return a.method; }));
    var tags = uniq([].concat.apply([], apis.map(function (a) { return a.tags || []; })));
    if (methods.indexOf(v.method) < 0) v.method = "";
    if (tags.indexOf(v.tag) < 0) v.tag = "";

    var noted = el("button", { type: "button", class: "btn" + (v.notedOnly ? " on" : ""), "aria-pressed": v.notedOnly ? "true" : "false" }, "메모 있는 것만");
    noted.addEventListener("click", function () {
      v.notedOnly = !v.notedOnly;
      noted.classList.toggle("on", v.notedOnly);
      noted.setAttribute("aria-pressed", v.notedOnly ? "true" : "false");
      drawTable();
    });
    rowCount = el("span", { class: "rowcount", "aria-live": "polite" });
    return el("div", { class: "filter" }, search, select("메서드", methods, "method"), select("태그", tags, "tag"), noted, rowCount);
  }

  function drawTable() {
    if (!tableBox || !state.result) return;
    var v = state.view;
    var n = R.renderTable(tableBox, state.result.apis || [], {
      status: v.status, query: v.query, method: v.method, tag: v.tag, notedOnly: v.notedOnly, sort: v.sort,
      probeRest: state.result.probe_rest,
      onSort: function (s) { v.sort = s; markSelected(); }
    }, function (a) { openDetail(R.opKey(a)); });
    if (rowCount) rowCount.textContent = R.fmtNum(n) + "개";
    markSelected();
  }

  function markSelected() {
    if (!tableBox) return;
    var rows = tableBox.querySelectorAll("tr.row");
    for (var i = 0; i < rows.length; i++) rows[i].classList.toggle("sel", rows[i].getAttribute("data-key") === state.detailKey);
  }

  // ------------------------------------------------------------ detail

  function findApi(key) {
    var apis = (state.result && state.result.apis) || [];
    for (var i = 0; i < apis.length; i++) if (R.opKey(apis[i]) === key) return apis[i];
    return null;
  }

  function openDetail(key) {
    state.detailKey = key;
    renderDetailFor(key);
    markSelected();
  }

  function renderDetailFor(key) {
    var a = key ? findApi(key) : null;
    if (!a) { closeDetail(); return; }
    var panel = $("detail");
    var service = state.current;
    R.renderDetail(panel, a,
      function (reason, author) {
        return api.save_note(service, key, reason, author).then(function (res) {
          if (isError(res)) return res;
          toast("메모를 저장했어요");
          return refresh().then(function () { return res; });
        });
      },
      function () {
        return api.delete_note(service, key).then(function (res) {
          if (isError(res)) return res;
          toast("메모를 지웠어요");
          return refresh().then(function () { return res; });
        });
      });
    var close = panel.querySelector(".detail-close");
    if (close) close.addEventListener("click", closeDetail);
    panel.classList.add("open");
    panel.setAttribute("aria-hidden", "false");
    $("backdrop").classList.add("open");
  }

  function closeDetail() {
    state.detailKey = null;
    var panel = $("detail");
    panel.classList.remove("open");
    panel.setAttribute("aria-hidden", "true");
    $("backdrop").classList.remove("open");
    markSelected();
  }

  // ------------------------------------------------------------ modal

  // 화면 위에 뜨는 대화상자. 여러 개가 겹칠 수 있고, 맨 위 것만 키보드를 받는다.
  // opts: { title, body, foot, wide, cls, initialFocus, onDismiss }
  //   onDismiss: ✕ 또는 Esc로 닫을 때 불린다. false를 돌려주면 닫지 않는다 (직접 close한 경우 등).
  var modals = [];
  var modalSeq = 0;

  // inert는 포커스와 접근성 트리에서 함께 빠진다 (aria-hidden은 건드리지 않는다: 상세 패널이 따로 쓴다).
  function setInert(node, on) {
    if (node) node.inert = on;
  }

  function focusables(box) {
    var list = box.querySelectorAll("button, input, select, textarea, a[href], [tabindex]:not([tabindex='-1'])");
    return Array.prototype.filter.call(list, function (n) { return !n.disabled && n.offsetParent !== null; });
  }

  function openModal(opts) {
    var prevFocus = doc.activeElement;
    var titleId = "modal-title-" + (++modalSeq);
    var closed = false;
    var handle = {};
    var box = el("div", { class: "modal" + (opts.wide ? " wide" : "") + (opts.cls ? " " + opts.cls : ""), role: "dialog", "aria-modal": "true",
      "aria-labelledby": titleId, tabindex: "-1" },
      el("div", { class: "modal-head" },
        el("h3", { id: titleId }, opts.title),
        el("button", { type: "button", class: "modal-x", "aria-label": "닫기", title: "닫기", onclick: dismiss }, "✕")),
      el("div", { class: "modal-body" }, opts.body),
      opts.foot ? el("div", { class: "modal-foot" }, opts.foot) : null);
    var back = el("div", { class: "modal-back" }, box);
    box.addEventListener("keydown", function (e) {
      if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); dismiss(); return; }
      if (e.key !== "Tab") return;
      var f = focusables(box);
      if (!f.length) { e.preventDefault(); return; }
      var first = f[0], last = f[f.length - 1];
      if (e.shiftKey && doc.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && doc.activeElement === last) { e.preventDefault(); first.focus(); }
    });

    if (modals.length) setInert(modals[modals.length - 1].back, true);
    else { setInert($("app"), true); setInert($("detail"), true); }
    (rootEl || doc.body).appendChild(back);
    modals.push(handle);
    callShell("확인을 기다려요: " + opts.title);  // 예: 호스트 키 확인 (답하지 않으면 시간이 지나 거절된다)

    function close() {
      if (closed) return;
      closed = true;
      var i = modals.indexOf(handle);
      if (i >= 0) modals.splice(i, 1);
      if (back.parentNode) back.parentNode.removeChild(back);
      if (modals.length) setInert(modals[modals.length - 1].back, false);
      else { setInert($("app"), false); setInert($("detail"), false); }
      if (prevFocus && prevFocus.focus && doc.contains(prevFocus)) prevFocus.focus();
    }
    function dismiss() {
      if (closed) return;
      if (opts.onDismiss && opts.onDismiss() === false) return;
      close();
    }
    handle.back = back;
    handle.box = box;
    handle.close = close;
    handle.dismiss = dismiss;
    handle.isOpen = function () { return !closed; };
    (opts.initialFocus || focusables(box)[0] || box).focus();
    return handle;
  }

  // ------------------------------------------------------------ hooks

  var NapiApp = {
    state: state,
    refresh: refresh,
    toast: toast,
    isError: isError,
    selectService: selectService,
    openModal: openModal,
    hasModal: function () { return modals.length > 0; },
    syncScanLock: syncScanLock,
    onScan: function (service, window) { return root.NapiScan.run(service, window); },
    onExport: function (service, kind) {
      return api.export(service, kind).then(function (res) {
        if (isError(res)) toast(res.error);
        else if (res && res.ok) toast("저장했어요: " + res.path);
      });
    },
    onAddService: function () { root.NapiSettings.open({ add: true }); },
    onSettings: function () { root.NapiSettings.open({}); }
  };
  root.NapiApp = NapiApp;

  // ------------------------------------------------------------ start

  // 보안냥이 mount.js 가 부른다. 로딩 표시는 본체 것을 쓴다.
  var started = false;
  var ready = null;
  function start(sleepyApi, el) {
    if (started) return ready;
    started = true;
    api = sleepyApi;
    rootEl = el;
    $("add-service").addEventListener("click", function () { NapiApp.onAddService(); });
    $("open-settings").addEventListener("click", function () { NapiApp.onSettings(); });
    $("backdrop").addEventListener("click", closeDetail);
    doc.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && state.detailKey && !modals.length && rootEl && !rootEl.closest("[hidden]")) closeDetail();
    });
    ready = refresh().catch(function () { toast("화면을 불러오지 못했어요"); });
    return ready;
  }

  // 홈의 [보기] 등으로 들어올 때: "service/<이름>" 이면 그 서비스를, "import" 면 가져오기 카드를 보여 준다.
  function show(target) {
    var p = ready || Promise.resolve();
    return p.then(function () {
      if (!target) return;
      if (target.indexOf("service/") === 0) {
        var name = target.slice("service/".length);
        if (services().some(function (s) { return s.name === name; })) return selectService(name);
        toast("서비스를 찾을 수 없어요: " + name);
        return;
      }
      if (target === "import") {
        state.legacyDismissed = false;
        renderMain();
        var card = $("legacy-card");
        if (card) card.scrollIntoView({ block: "start" });
      }
    });
  }

  NapiApp.start = start;
  NapiApp.show = show;
  NapiApp.api = function () { return api; };
})(window);
