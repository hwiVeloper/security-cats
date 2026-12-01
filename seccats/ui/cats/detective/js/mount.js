/* 탐정냥 화면 틀: 머리줄·탭(로그 점검 / 점검 이력 / 서버 설정)·위치 이동. 전역 DetApp.
 * 본체 약속: SecCats.registerCat({id, mount(el, api, info), show(target)}). mount 는 처음 열 때 한 번만.
 * 위치(target): "history" → 점검 이력, "history/<id>" → 점검 이력의 그 점검.
 */
(function (root) {
  "use strict";
  var U = root.DetUI;
  var app = { api: null, host: null, st: null, tab: "check", running: false, tabs: {}, views: {} };
  var TABS = [["check", "로그 점검"], ["history", "점검 이력"], ["settings", "⚙ 서버 설정"]];

  function modules() {
    return { check: root.DetCheck, history: root.DetHistory, settings: root.DetSettings };
  }

  function refreshState() {
    return app.api.get_state().then(function (st) {
      if (st && st.ok) app.st = st;
      renderTabs();
      return app.st;
    });
  }

  function renderTabs() {
    TABS.forEach(function (t) {
      var b = app.tabs[t[0]];
      b.classList.toggle("on", app.tab === t[0]);
      b.setAttribute("aria-selected", app.tab === t[0] ? "true" : "false");
      b.disabled = app.running && t[0] !== "check";   // 점검 중에는 다른 탭으로 가지 못한다
    });
    var n = app.st ? app.st.servers.length : 0;
    app.count.className = "srv-count" + (n ? "" : " none");
    U.clear(app.count);
    U.append(app.count, [U.el("i", { text: "●" }), " 서버 " + n + "대 등록"]);
  }

  function goto(tab) {
    if (app.running && tab !== "check") return;
    app.tab = tab;
    Object.keys(app.views).forEach(function (k) { app.views[k].hidden = k !== tab; });
    renderTabs();
    var m = modules()[tab];
    if (m && m.show) m.show();
  }

  function mount(el, shellApi) {
    app.api = shellApi.detective;
    var det = U.el("div", { class: "detective" });
    el.appendChild(det);
    app.host = det;
    U.init(det, app.api);
    var tabs = U.el("div", { class: "tabs", role: "tablist" });
    TABS.forEach(function (t) {
      var b = U.el("button", { class: "tab", type: "button", role: "tab", text: t[1], onclick: function () { goto(t[0]); } });
      app.tabs[t[0]] = b;
      tabs.appendChild(b);
    });
    app.count = U.el("span", { class: "srv-count" });
    tabs.appendChild(app.count);
    var body = U.el("div", { class: "det-body" });
    TABS.forEach(function (t) {
      var v = U.el("div", { class: "det-view", "data-tab": t[0], role: "tabpanel", hidden: true });
      app.views[t[0]] = v;
      body.appendChild(v);
    });
    U.append(det, [
      U.el("div", { class: "det-head" },
        root.SecArt ? U.svg(root.SecArt.face("detective")) : null,
        U.el("h2", { text: "탐정냥" }),
        U.el("span", { class: "muted", text: "서버 원본 로그는 PC로 내려받지 않습니다 (서버에서 걸러 분석)" })),
      tabs, body]);
    return refreshState().then(function (st) {
      var m = modules();
      Object.keys(m).forEach(function (k) { if (m[k] && m[k].mount) m[k].mount(app.views[k]); });
      // 등록된 서버가 없으면 서버 설정부터 연다
      goto(st && st.servers.length ? "check" : "settings");
    });
  }

  var ready = null;

  root.DetApp = {
    app: app,
    api: function () { return app.api; },
    st: function () { return app.st; },
    refreshState: refreshState,
    goto: goto,
    setRunning: function (on) { app.running = !!on; renderTabs(); },
    running: function () { return app.running; }
  };

  root.SecCats.registerCat({
    id: "detective",
    mount: function (el, shellApi) { ready = mount(el, shellApi); },
    show: function (target) {
      if (!target || !ready) return;
      ready.then(function () {
        var parts = String(target).split("/");
        if (parts[0] === "history") {
          goto("history");
          if (parts[1] && root.DetHistory && root.DetHistory.select) root.DetHistory.select(parts[1]);
        }
      });
    }
  });
})(window);
