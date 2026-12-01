/* 브라우저 단독 미리보기용 가짜 api. 주소에 ?mock=1 이 있을 때만 켜진다.
 * window.pywebview.api 에 seccats/api.py 와 같은 이름의 Promise 함수를 둔다.
 * - 홈: 시안(home-v3.html)과 같은 세 항목. ?mock=1&empty=1 이면 항목 없음.
 * - 서버: 예시 두 대. save_server 는 servers.py 의 검증 중 이름 비었음·호스트 비었음·이름 중복을 같은 문구로 흉내 낸다.
 */
(function (root) {
  "use strict";
  var q = root.location.search;
  if (!/[?&]mock=1(&|$)/.test(q)) return;
  var empty = /[?&]empty=1(&|$)/.test(q);

  var CATS = [
    { id: "sleepy", name: "냅냥", role: "잠든 API 찾기", legacy: "napi.exe" },
    { id: "detective", name: "탐정냥", role: "침해의심 IP 점검", legacy: "iptrace.exe" }
  ];
  var ITEMS = empty ? [] : [
    { cat: "detective", level: "action", title: "조치 필요", detail: "203.0.113.7 이 웹쉘 경로에 200 응답을 받았어요",
      source: "11/25 14:20 점검 · WAS-03", target: "check/2026-11-25T14:20" },
    { cat: "sleepy", level: "warn", title: "잠꼬대 2개", detail: "deprecated 인데 아직 호출되는 API가 있어요",
      source: "정산 API · 11/24 스캔", target: "service/정산 API" },
    { cat: "detective", level: "review", title: "검토 전 2건", detail: "확인 완료 표시를 안 한 점검이 있어요",
      source: "점검 이력", target: "history" }
  ];
  var servers = [
    { name: "WAS-01", host: "10.0.0.11", port: 22, user: "app", auth: "password", key_file: null },
    { name: "WEB-01", host: "10.0.0.21", port: 22, user: "web", auth: "key", key_file: "C:\\keys\\web01" }
  ];

  function reply(v) {
    return new Promise(function (resolve) { setTimeout(function () { resolve(JSON.parse(JSON.stringify(v))); }, 80); });
  }
  function key(name) { return String(name || "").trim().toLowerCase(); }

  function home() {
    var badges = {};
    CATS.forEach(function (c) { badges[c.id] = { action: 0, warn: 0, review: 0 }; });
    ITEMS.forEach(function (i) { badges[i.cat][i.level] += 1; });
    var names = {};
    CATS.forEach(function (c) { names[c.id] = c.name; });
    var summary = ITEMS.length
      ? "확인할 게 " + ITEMS.length + "건 있어요. 가장 급한 것부터 볼게요: " + names[ITEMS[0].cat] + " · " + ITEMS[0].title
      : "지금은 확인할 게 없어요. 고양이들이 조용히 지키고 있어요.";
    return { ok: true, today: "11월 26일 목요일", summary: summary, items: ITEMS, badges: badges, cats: CATS };
  }

  var api = {
    app_info: function () {
      return reply({ ok: true, name: "보안냥이", version: "0.1.0",
        data_dir: "C:\\Users\\me\\AppData\\Roaming\\security-cats",
        log_file: "C:\\Users\\me\\AppData\\Roaming\\security-cats\\security-cats.log" });
    },
    open_data_folder: function () { return reply({ ok: true }); },
    get_home: function () { return reply(home()); },
    list_servers: function () { return reply({ ok: true, servers: servers }); },
    save_server: function (server, original_name) {
      var s = {
        name: String(server.name || "").trim(), host: String(server.host || "").trim(),
        port: Number(server.port || 22), user: String(server.user || "").trim(),
        auth: server.auth || "password", key_file: server.auth === "key" ? (server.key_file || null) : null
      };
      var errors = [];
      if (!s.name) errors.push("서버 이름을 넣어 주세요.");
      else if (servers.some(function (o) { return key(o.name) === key(s.name) && key(o.name) !== key(original_name); })) {
        errors.push("같은 이름의 서버가 이미 있어요: " + s.name);
      }
      if (!s.host) errors.push("호스트를 넣어 주세요.");
      if (errors.length) return reply({ ok: false, error: errors.join("\n") });
      var idx = -1;
      servers.forEach(function (o, i) { if (original_name && key(o.name) === key(original_name)) idx = i; });
      if (idx >= 0) servers[idx] = s; else servers.push(s);
      return reply({ ok: true, servers: servers });
    },
    delete_server: function (name) {
      var before = servers.length;
      servers = servers.filter(function (o) { return key(o.name) !== key(name); });
      if (servers.length === before) return reply({ ok: false, error: "서버를 찾을 수 없어요: " + name });
      return reply({ ok: true, servers: servers });
    }
  };

  root.pywebview = { api: api, seccatsMock: true };
  root.addEventListener("DOMContentLoaded", function () {
    root.dispatchEvent(new Event("pywebviewready"));
  });
})(window);
