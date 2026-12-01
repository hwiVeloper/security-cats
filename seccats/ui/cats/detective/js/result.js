/* 탐정냥 결과 화면 (로그 점검 탭의 오른쪽). 전역 DetResult.
 * 문구는 iptrace main_window.py (build_result·fill_detail·show_parse_errors·show_server_status·save_report·copy_*)
 * 원본 그대로. 정렬·거르기·검색은 JS 에서, 집계·문구는 Python(get_result·get_ip)에서 한다.
 */
(function (root) {
  "use strict";
  var U = root.DetUI, el = U.el;
  var STATUS_FILTERS = [["all", "전체"], ["2", "2xx"], ["3", "3xx"], ["4", "4xx"], ["404", "404"], ["5", "5xx"],
    ["500", "500"], ["atk", "공격 태그"], ["unp", "해석 실패"]];
  var GRADES = ["CRITICAL", "HIGH", "MEDIUM", "LOW", "NONE"];
  var STATE_CLS = { "완료": "green", "부분 분석": "amber", "연결 실패": "red", "수집 실패": "red" };
  var COLS = [["sev", "위험도"], ["ip", "의심 IP"], ["req", "요청", 1], ["c2", "2xx", 1], ["c3", "3xx", 1], ["c4", "4xx", 1],
    ["c404", "404", 1], ["c5", "5xx", 1], ["c500", "500", 1], ["why", "판정"]];
  var GET = { sev: function (r) { return GRADES.indexOf(r.grade); }, ip: function (r) { return r.ip; },
    req: function (r) { return r.requests; }, c2: function (r) { return r.c2xx; }, c3: function (r) { return r.c3xx; },
    c4: function (r) { return r.c4xx; }, c404: function (r) { return r.c404; }, c5: function (r) { return r.c5xx; },
    c500: function (r) { return r.c500; }, why: function (r) { return r.verdict; } };
  var R = { data: null, server: "", filter: null, search: "", hideNone: false, sort: null, ip: null, status: "all",
            note: "", savedPath: "", aiRunning: false };
  var E = {};

  function api() { return root.DetApp.api(); }

  // ------------------------------------------------------------ 아래 안내 줄 (원본 toast)
  function note(text, cls) {
    R.note = text;
    if (E.note && E.note.isConnected) { E.note.textContent = text; E.note.className = "small " + (cls || "muted"); }
    U.attention(text);
  }

  function defaultNote() {
    return R.data && R.data.unsaved ? "파일은 [보고서 저장]을 눌러야 만들어집니다. 요약은 [점검 이력]에 저장됐습니다."
      : "저장됨: " + R.savedPath;
  }

  // ------------------------------------------------------------ 위쪽: 카드·서버 상태·해석 실패
  function cards(d) {
    var defs = [["점검한 IP", d.cards.iocs, "개", "total", null], ["로그 발견", d.cards.accessed, "개 IP", "found", "accessed"],
      ["404 있음", d.cards.with_404, "개 IP", "c404", "404"], ["500 있음", d.cards.with_500, "개 IP", "c500", "500"],
      ["위험 (CRITICAL·HIGH)", d.cards.danger, "개 IP", "danger", "danger"]];
    return el("div", { class: "res-cards" }, defs.map(function (c) {
      var on = c[4] && R.filter === c[4];
      return el(c[4] ? "button" : "div", { class: "stat " + c[3] + (on ? " on" : "") + (c[4] ? " click" : ""), type: c[4] ? "button" : null,
        onclick: c[4] ? function () { R.filter = R.filter === c[4] ? null : c[4]; draw(); } : null },
        el("span", { class: "small muted", text: c[0] + (on ? " ▼" : "") }), el("b", { text: String(c[1]) }),
        el("span", { class: "small muted", text: c[2] }));
    }));
  }

  function serverChip(s) {
    return el("span", { class: "chip" + (s.ok ? "" : " bad") },
      el("i", { class: STATE_CLS[s.state] || "muted", text: "●" }), el("b", { text: s.name }),
      el("span", { class: "muted", text: s.detail }),
      s.ok ? null : el("button", { class: "btn small", type: "button", text: "다시 점검",
        onclick: function () { root.DetCheck.retry([s.name]); } }));
  }

  function summaryChip(list) {
    var counts = {}, order = [];
    list.forEach(function (s) { if (!(s.state in counts)) { counts[s.state] = 0; order.push(s.state); } counts[s.state]++; });
    var failed = list.filter(function (s) { return !s.ok; }).map(function (s) { return s.name; });
    var col = failed.length ? "red" : list.some(function (s) { return s.state === "부분 분석"; }) ? "amber" : "green";
    return el("span", { class: "chip" + (failed.length ? " bad" : "") },
      el("i", { class: col, text: "●" }), el("b", { text: "서버 " + list.length + "대" }),
      el("span", { class: "muted", text: order.map(function (k) { return k + " " + counts[k]; }).join(" · ") }),
      el("button", { class: "btn small", type: "button", text: "서버별 보기", onclick: showServerStatus }),
      failed.length ? el("button", { class: "btn small", type: "button", text: "실패 " + failed.length + "대 다시 점검",
        onclick: function () { root.DetCheck.retry(failed); } }) : null);
  }

  function serverRow(d) {
    var row = el("div", { class: "chips" });
    if (d.servers.length <= 3) {
      d.servers.forEach(function (s) { row.appendChild(serverChip(s)); });
      // 서버 상태 칩이 한 줄에 들어가지 않으면 요약 칩 하나로 (원본 _chips_fit)
      setTimeout(function () {
        if (row.isConnected && row.scrollWidth > row.clientWidth + 2) { U.clear(row); row.appendChild(summaryChip(d.servers)); }
      }, 0);
    } else {
      row.appendChild(summaryChip(d.servers));
    }
    return row;
  }

  function showServerStatus() {
    var list = R.data.servers;
    U.listDialog({ title: "서버별 상태", heading: "서버 " + list.length + "대 점검 상태",
      columns: [{ key: "name", label: "서버" }, { key: "state", label: "상태", cls: "state" }, { key: "content", label: "내용" }],
      rows: list, rowClass: function (s) { return s.ok ? "good" : "bad"; } });
  }

  function showParseErrors() {
    api().parse_errors().then(function (p) {
      if (!p.ok) { U.alert(p.error, "읽지 못한 줄", "error"); return; }
      U.listDialog({ title: p.title, heading: p.heading, sub: p.subtitle, note: p.note, copyText: p.copy_text,
        columns: [{ key: "server", label: "서버" }, { key: "where", label: "위치", cls: "nowrap" }, { key: "raw", label: "원문", cls: "mono" }],
        rows: p.rows, rowClass: function (r) { return r.red ? "bad" : ""; } });
    });
  }

  // ------------------------------------------------------------ IP별 결과 표
  function visibleRows() {
    var q = R.search.trim();
    var out = R.data.rows.filter(function (s) {
      var f = R.filter;
      if (f === "accessed" && !s.accessed || f === "404" && !s.c404 || f === "500" && !s.c500 ||
          f === "danger" && s.grade !== "CRITICAL" && s.grade !== "HIGH") return false;
      if (R.hideNone && !s.accessed) return false;
      if (q && s.ip.indexOf(q) < 0 && !s.matched_ips.some(function (m) { return m.indexOf(q) >= 0; })) return false;
      return true;
    });
    if (R.sort) {
      var g = GET[R.sort.col], rev = R.sort.rev ? -1 : 1;
      out.sort(function (a, b) { var x = g(a), y = g(b); return (x < y ? -1 : x > y ? 1 : 0) * rev; });
    }
    return out;
  }

  function sortBy(col) {
    // 같은 열을 다시 누르면 순서를 뒤집는다. 숫자 열은 큰 값부터 시작한다.
    var rev = R.sort && R.sort.col === col ? !R.sort.rev : ["sev", "ip", "why"].indexOf(col) < 0;
    R.sort = { col: col, rev: rev };
    fillTable();
  }

  function fillTable() {
    var tb = E.tbody;
    U.clear(tb);
    var rows = visibleRows();
    if (!rows.some(function (r) { return r.ip === R.ip; })) { R.ip = null; }
    rows.forEach(function (s) {
      var vals = s.accessed ? [s.c2xx, s.c3xx, s.c4xx, s.c404, s.c5xx, s.c500] : ["", "", "", "", "", ""];
      var tr = el("tr", { class: "row g-" + (s.accessed ? s.grade : "NONE") + (s.ip === R.ip ? " sel" : ""), tabindex: "0" },
        el("td", null, s.accessed ? el("span", { class: "grade " + s.grade, text: s.grade }) : "-"),
        el("td", { class: "mono nowrap", text: s.ip }), el("td", { class: "num", text: String(s.requests) }),
        vals.map(function (v) { return el("td", { class: "num", text: String(v) }); }),
        el("td", { class: "long", title: s.verdict, text: s.verdict }));
      tr.addEventListener("click", function () { selectIp(s.ip); });
      tr.addEventListener("keydown", function (e) { if (e.key === "Enter") selectIp(s.ip); });
      tb.appendChild(tr);
    });
    if (!rows.length) tb.appendChild(el("tr", null, el("td", { class: "empty", colspan: "10", text: "조건에 맞는 IP가 없습니다." })));
    Array.prototype.forEach.call(E.thead.querySelectorAll("th"), function (th) {
      var k = th.getAttribute("data-col");
      th.textContent = th.getAttribute("data-label") + (R.sort && R.sort.col === k ? (R.sort.rev ? " ▼" : " ▲") : "");
    });
    updateAiButton();
    fillDetail();
  }

  function selectIp(ip) {
    if (ip !== R.ip) R.status = "all";
    R.ip = ip;
    Array.prototype.forEach.call(E.tbody.querySelectorAll("tr.row"), function (tr) {
      tr.classList.toggle("sel", tr.querySelector("td.mono").textContent === ip);
    });
    updateAiButton();
    fillDetail();
  }

  function currentRow() {
    return R.data && R.data.rows.filter(function (r) { return r.ip === R.ip; })[0];
  }

  function updateAiButton() {
    var b = E.aiBtn;
    if (!b) return;
    if (R.aiRunning) { b.textContent = "AI 분석 중…"; b.disabled = true; return; }
    var s = currentRow();
    // 이미 분석한 IP는 [AI 결과 보기]. 누르면 받은 결과를 다시 연다 (창 안의 [다시 분석]으로 새로 보냄)
    b.textContent = s && s.ai ? "AI 결과 보기" : "AI 분석";
    b.disabled = !(s && s.accessed);
  }

  // ------------------------------------------------------------ 상세 (고른 IP)
  function fillDetail() {
    var d = E.detail;
    U.clear(d);
    if (!R.ip) {
      d.appendChild(el("div", { class: "muted", style: "padding:18px 4px",
        text: "위 표에서 IP를 고르면 그 IP의 로그와 확인 근거가 여기에 표시됩니다." }));
      return;
    }
    var ip = R.ip;
    api().get_ip(ip, R.server, R.status).then(function (v) {
      if (ip !== R.ip || !d.isConnected) return;
      U.clear(d);
      if (!v.ok) { d.appendChild(el("div", { class: "red", text: v.error })); return; }
      var h = v.head;
      U.append(d, [
        el("div", { class: "det-ip-head" }, el("b", { class: "mono", text: h.ip }),
          el("span", { class: "grade " + (h.accessed ? h.grade : "NONE"), text: h.accessed ? h.grade : "미발견" }),
          el("span", { class: "muted small", text: [h.servers_text, h.seen_text, h.found_text].filter(Boolean).join(" · ") })),
        el("div", { class: "muted small", text: v.verdict })]);
      if (!v.accessed) { d.appendChild(el("div", { class: "muted", style: "padding:12px 0", text: v.note })); return; }
      var seg = el("div", { class: "seg", style: "margin:6px 0" });
      STATUS_FILTERS.forEach(function (f) {
        if (f[0] === "unp" && !v.status_counts.unp) return;   // '해석 실패' 칸은 그런 줄이 있을 때만
        seg.appendChild(el("button", { type: "button", class: R.status === f[0] ? "on" : "",
          text: f[1] + " " + (v.status_counts[f[0]] || 0), onclick: function () { R.status = f[0]; fillDetail(); } }));
      });
      var line = el("div", { class: "mono small muted log-line", text: "줄을 고르면 원문 전체가 여기에 나옵니다." });
      var tbody = el("tbody");
      v.logs.forEach(function (x) {
        var tr = el("tr", { class: "row " + x.kind },
          el("td", { class: "nowrap mono", text: x.time }), el("td", { class: "nowrap", text: x.server }),
          el("td", { class: "nowrap mono", text: x.where }), el("td", { text: x.method }), el("td", { class: "code", text: x.status }),
          el("td", { class: "num", text: x.size }), el("td", { class: "nowrap", text: x.tags }),
          el("td", { class: "long mono", title: x.url, text: x.url }));
        tr.addEventListener("click", function () {
          Array.prototype.forEach.call(tbody.children, function (t) { t.classList.toggle("sel", t === tr); });
          line.textContent = x.line;
          line.className = "mono small log-line";
        });
        tbody.appendChild(tr);
      });
      U.append(d, [seg,
        el("div", { class: "tbl-wrap", style: "max-height:300px" }, el("table", { class: "tbl" },
          el("thead", null, el("tr", null, ["시간", "서버", "원본 위치", "메서드", "응답", "크기", "태그", "URL"].map(function (t) {
            return el("th", { text: t }); }))), tbody)),
        el("div", { class: "log-foot" }, line, el("span", { class: "amber small", text: v.more_text }))]);
    });
  }

  // ------------------------------------------------------------ 아래: 복사·보고서
  function copyLogs() {
    api().copy_logs(R.ip || "", R.server, R.status).then(function (r) {
      if (!r.ok) { note(r.error, "amber"); return; }
      U.copy(r.text);
      note("로그 " + r.count + "줄을 복사했습니다.", "green");
    });
  }

  function copyReply() {
    api().reply_text().then(function (r) {
      if (!r.ok) { note(r.error, "red"); return; }
      U.copy(r.text);
      note("회신 요약을 복사했습니다. 메일이나 메신저에 붙여넣으세요.", "green");
    });
  }

  function savedDialog(path) {
    U.modal({ title: "저장 완료", heading: "저장했습니다", sub: path, icon: "✔", iconClass: "ok", mid: true, escValue: null,
      buttons: [{ text: "닫기", value: null },
        { text: "폴더 열기", onClick: function (close) { api().open_path(path, true); close(); } },
        { text: "파일 열기", cls: "pri", onClick: function (close) { api().open_path(path, false); close(); } }] });
  }

  function writeReport(path) {
    return api().save_report(path).then(function (r) {
      if (!r.ok) { U.alert(r.error, "보고서 저장", "error"); return; }
      R.savedPath = r.shown;
      R.data.unsaved = false;
      var go = r.note ? U.alert(r.note, "보고서 저장") : Promise.resolve();
      return go.then(function () {
        note("저장됨: " + r.shown, "green");
        savedDialog(r.path);
        root.DetApp.refreshState();
      });
    });
  }

  function saveReport() {
    // 파일 이름을 먼저 고르고, AI 분석을 켰으면 아직 분석하지 않은 IP를 분석한 뒤 저장한다 (원본 순서)
    api().pick_report_path().then(function (p) {
      if (!p.ok) { if (p.error) U.alert(p.error, "보고서 저장", "error"); return; }
      if (root.DetAI) return root.DetAI.before("save", function () { return writeReport(p.path); }, p.path);
      return writeReport(p.path);
    });
  }

  // ------------------------------------------------------------ 그리기
  function draw() {
    var d = R.data, box = E.box;
    if (!box || !box.isConnected) return;
    U.clear(box);
    E.thead = el("tr", null, COLS.map(function (c) {
      return el("th", { class: "sortable" + (c[2] ? " num" : ""), "data-col": c[0], "data-label": c[1], text: c[1],
        onclick: function () { sortBy(c[0]); } });
    }));
    E.tbody = el("tbody");
    var serverSel = el("select", { class: "sel", "aria-label": "서버" },
      el("option", { value: "", text: "전체 서버" }), d.server_names.map(function (n) { return el("option", { value: n, text: n }); }));
    serverSel.value = R.server;
    serverSel.addEventListener("change", function () { R.server = serverSel.value; load(); });
    var search = el("input", { class: "inp", style: "width:150px", placeholder: "IP 검색", "aria-label": "IP 검색", value: R.search });
    search.addEventListener("keyup", function () { R.search = search.value; fillTable(); });
    var hide = el("input", { type: "checkbox" });
    hide.checked = R.hideNone;
    hide.addEventListener("change", function () { R.hideNone = hide.checked; fillTable(); });
    E.aiBtn = d.ai_enabled ? el("button", { class: "btn small", type: "button", text: "AI 분석",
      onclick: function () { if (root.DetAI && R.ip) root.DetAI.run(R.ip, false); } }) : null;
    E.detail = el("div", { class: "card det-detail" });
    E.note = el("span", { class: "small muted", text: R.note || defaultNote() });
    U.append(box, [
      el("div", { class: "run-head" }, el("h2", { text: "점검 결과" }), el("span", { class: "muted small", text: d.header })),
      cards(d), serverRow(d),
      d.parse_banner ? el("div", { class: "warnbox banner" }, el("span", { text: d.parse_banner }),
        el("button", { class: "btn small", type: "button", text: "읽지 못한 줄 보기", onclick: showParseErrors })) : null,
      el("div", { class: "card ip-card" },
        el("div", { class: "ip-head" }, el("span", { class: "card-title", text: "IP별 결과" }), E.aiBtn,
          R.filter ? el("button", { class: "btn small", type: "button", text: "필터 해제",
            onclick: function () { R.filter = null; draw(); } }) : null,
          el("span", { class: "grow" }),
          el("span", { class: "muted small", text: "서버" }), serverSel, search,
          el("label", { class: "check" }, hide, el("span", { class: "small", text: "미발견 숨기기" }))),
        el("div", { class: "tbl-wrap", style: "max-height:260px" }, el("table", { class: "tbl" }, el("thead", null, E.thead), E.tbody)),
        el("div", { class: "muted small", style: "padding:6px 2px 0", text: "분석 범위: " + d.coverage })),
      E.detail,
      el("div", { class: "res-foot" }, E.note, el("span", { class: "grow" }),
        el("button", { class: "btn", type: "button", text: "선택 로그 복사", onclick: copyLogs }),
        d.email_enabled ? el("button", { class: "btn", type: "button", text: "이메일 보내기",
          onclick: function () { if (root.DetMail) root.DetMail.open(); } })
          : el("button", { class: "btn", type: "button", text: "회신 요약 복사", onclick: copyReply }),
        el("button", { class: "btn pri", type: "button", text: "보고서 저장...", onclick: saveReport }))]);
    fillTable();
  }

  function load() {
    return api().get_result(R.server).then(function (d) {
      if (!d.ok) { U.clear(E.box); E.box.appendChild(el("div", { class: "red", text: d.error })); return null; }
      R.data = d;
      if (R.ip === null && d.first_ip) R.ip = d.first_ip;
      draw();
      return d;
    });
  }

  root.DetResult = {
    render: function (host) {
      E.box = el("div", { class: "res" });
      host.appendChild(E.box);
      return load();
    },
    reload: load,
    reset: function () {
      // 새 결과: 처음 발견된 IP를 고르고 거르기·서버·상태 거르기를 처음으로 (원본 on_done)
      R.server = ""; R.filter = null; R.search = ""; R.status = "all"; R.ip = null; R.note = ""; R.sort = null;
    },
    servers: function () { return (R.data && R.data.servers) || []; },
    note: note,
    setAiRunning: function (on, text) { R.aiRunning = !!on; updateAiButton(); if (text) note(text, "muted"); },
    selected: function () { return R.ip; }
  };
})(window);
