/* 탐정냥 [로그 점검] 탭: 왼쪽 입력 칸(IP·기간·서버), 오른쪽 빈 화면·점검 중·결과. 전역 DetCheck.
 * 문구는 iptrace main_window.py (build_left·build_empty·build_running·start_check·DoneDialog) 원본 그대로.
 */
(function (root) {
  "use strict";
  var U = root.DetUI, el = U.el;
  var PERIODS = [["today", "오늘"], ["yesterday", "어제"], ["7", "7일"], ["custom", "직접"]];
  var STATE_CLS = { "완료": "green", "부분 분석": "amber", "연결 실패": "red", "수집 실패": "red" };
  var S = { ioc: "", includePrivate: false, period: null, lastPeriod: null, startText: "", endText: "",
            selected: {}, local: "", localSources: [], view: "empty", iv: null, pv: null, lastStatus: {},
            busy: false, job: null };
  var E = {};          // 화면 부품
  var timer = null;

  function api() { return root.DetApp.api(); }
  function st() { return root.DetApp.st(); }
  function servers() { return (st() && st().servers) || []; }
  function selectedNames() {
    if (S.local) return [];
    return servers().filter(function (s) { return S.selected[s.name] !== false; }).map(function (s) { return s.name; });
  }

  // ------------------------------------------------------------ 왼쪽: 1. 침해의심 IP 입력
  function scheduleValidate(ms) {
    clearTimeout(timer);
    timer = setTimeout(validate, ms);
  }

  function validate() {
    S.ioc = E.txt.value;
    return api().parse_iocs(S.ioc, S.includePrivate, selectedNames().length, S.local).then(function (iv) {
      if (!iv || !iv.ok) return;
      S.iv = iv;
      E.count.textContent = String(iv.count);
      E.stats.textContent = "중복 " + iv.dup + " · 제외 " + iv.excluded + " · 오류 " + iv.errors;
      E.msg.textContent = iv.message;
      E.msg.className = "ioc-msg " + (iv.message_level === "error" ? "red" : "amber");
      E.msg.hidden = !iv.message;
      refreshStart();
    });
  }

  function refreshStart() {
    var why = S.iv ? S.iv.hint : "침해의심 IP를 입력하세요.";
    E.start.disabled = !!why || S.busy;
    E.hint.textContent = why;
    E.hint.hidden = !why;
  }

  function loadFile() {
    api().read_ioc_file().then(function (r) {
      if (!r.ok) { if (r.error) U.alert(r.error, "파일 불러오기", "error"); return; }
      E.txt.value = r.text;
      validate();
    });
  }

  function showIssues() {
    if (!S.iv) return;
    U.listDialog({ title: "제외·오류 목록", heading: "점검에서 빠지는 입력",
      columns: [{ key: "line", label: "줄" }, { key: "value", label: "값", cls: "mono" }, { key: "reason", label: "사유" }],
      rows: S.iv.issues, rowClass: function (r) { return r.kind === "error" ? "bad" : ""; } });
  }

  // ------------------------------------------------------------ 왼쪽: 2. 조회 기간
  function pickPeriod(k) {
    var go = Promise.resolve();
    if (k === "custom" && S.lastPeriod && S.lastPeriod !== "custom") {
      // [직접]을 누르면 보고 있던 기간(시작 00:00 ~ 그날 23:59)으로 채워, 고칠 곳만 고치게 한다
      go = api().custom_prefill(S.lastPeriod).then(function (r) {
        if (r.ok && r.start_text) { S.startText = r.start_text; S.endText = r.end_text; }
      });
    }
    S.period = k;
    go.then(renderPeriod);
  }

  function updatePeriod() {
    S.lastPeriod = S.period;
    S.startText = E.start_in.value;
    S.endText = E.end_in.value;
    return api().period(S.period, S.startText, S.endText, S.local).then(function (r) {
      S.pv = r;
      E.range.textContent = r.ok ? r.label : r.error;
      E.range.className = "range " + (r.ok ? "muted" : "red");
    });
  }

  function tidy(inp, end) {
    api().tidy_when(inp.value, end).then(function (r) {
      if (r.ok && r.text !== inp.value) { inp.value = r.text; }
      updatePeriod();
    });
  }

  function calendar(inp, end) {
    var picker = el("input", { type: "date", "aria-hidden": "true", tabindex: "-1" });
    var m = /^(\d{4}-\d{2}-\d{2})/.exec(inp.value);
    if (m) picker.value = m[1];
    picker.addEventListener("change", function () {
      if (!picker.value) return;
      // 시각은 지금 적힌 것을 유지 (없으면 시작 00:00, 끝 23:59)
      var hm = /(\d{1,2}:\d{2})$/.exec(inp.value);
      inp.value = picker.value + " " + (hm ? hm[1] : (end ? "23:59" : "00:00"));
      updatePeriod();
    });
    inp.parentNode.appendChild(picker);
    try { picker.showPicker(); } catch (e) { picker.focus(); picker.click(); }
    setTimeout(function () { if (picker.parentNode) picker.parentNode.removeChild(picker); }, 60000);
  }

  function renderPeriod() {
    U.clear(E.seg);
    PERIODS.forEach(function (p) {
      U.append(E.seg, el("button", { type: "button", class: S.period === p[0] ? "on" : "", text: p[1], disabled: S.busy,
        onclick: function () { pickPeriod(p[0]); } }));
    });
    E.custom.hidden = S.period !== "custom";
    E.start_in.value = S.startText;
    E.end_in.value = S.endText;
    updatePeriod();
  }

  // ------------------------------------------------------------ 왼쪽: 3. 대상 서버
  function toggleLocal() {
    if (S.local) { S.local = ""; S.localSources = []; renderServers(); renderPeriod(); validate(); return; }
    api().local_folder().then(function (r) {
      if (!r.ok) { if (r.error) U.alert(r.error, "로컬 폴더", "error"); return; }
      S.local = r.path;
      S.localSources = r.sources;
      renderServers();
      renderPeriod();
      validate();
    });
  }

  function renderServers() {
    var box = E.servers;
    U.clear(box);
    E.localBtn.textContent = S.local ? "서버로 전환" : "로컬 폴더...";
    E.localBtn.disabled = S.busy;
    E.allBtn.hidden = true;
    if (S.local) {
      U.append(box, [el("div", { class: "small", text: "로컬 폴더: " + S.local }),
        el("div", { class: "small muted", text: S.localSources.length ? "서버: " + S.localSources.join(", ") : "(로그 파일 없음)" })]);
      return;
    }
    var list = servers();
    if (!list.length) {
      box.appendChild(el("div", { class: "muted small", text: "등록된 서버가 없습니다. [서버 설정] 탭에서 추가하세요." }));
      return;
    }
    if (list.length > 1) {
      E.allBtn.hidden = false;
      E.allBtn.disabled = S.busy;
      E.allBtn.textContent = selectedNames().length === list.length ? "전체 해제" : "전체 선택";
    }
    var long = list.some(function (s) { return s.name.length > 11; });
    var grid = el("div", { class: "srv-grid" + (long ? " one" : "") });
    list.forEach(function (s) {
      var cb = el("input", { type: "checkbox", disabled: S.busy });
      cb.checked = S.selected[s.name] !== false;
      cb.addEventListener("change", function () { S.selected[s.name] = cb.checked; renderServers(); validate(); });
      var stt = S.lastStatus[s.name];
      grid.appendChild(el("label", { class: "check", title: s.host },
        cb, el("span", { text: s.name }), stt ? el("span", { class: "state " + (STATE_CLS[stt] || "muted"), text: stt }) : null));
    });
    box.appendChild(grid);
  }

  function toggleAll() {
    var on = selectedNames().length < servers().length;
    servers().forEach(function (s) { S.selected[s.name] = on; });
    renderServers();
    validate();
  }

  // ------------------------------------------------------------ 왼쪽 칸 만들기
  function buildLeft(left) {
    E.txt = el("textarea", { spellcheck: "false", "aria-label": "침해의심 IP 입력",
      placeholder: "203.0.113.45\n198.51.100.0/24" });
    E.txt.addEventListener("input", function () { scheduleValidate(500); });
    E.txt.addEventListener("paste", function () { scheduleValidate(50); });
    E.count = el("b", { text: "0" });
    E.stats = el("span", { class: "muted small", text: "중복 0 · 제외 0 · 오류 0" });
    E.msg = el("div", { class: "ioc-msg", hidden: true });
    E.priv = el("input", { type: "checkbox" });
    E.priv.addEventListener("change", function () { S.includePrivate = E.priv.checked; validate(); });
    E.seg = el("div", { class: "seg", role: "group", "aria-label": "조회 기간" });
    E.start_in = el("input", { class: "inp mono", "aria-label": "시작" });
    E.end_in = el("input", { class: "inp mono", "aria-label": "끝" });
    [[E.start_in, false], [E.end_in, true]].forEach(function (x) {
      x[0].addEventListener("keyup", function (e) { if (e.key === "Enter") tidy(x[0], x[1]); else updatePeriod(); });
      x[0].addEventListener("blur", function () { tidy(x[0], x[1]); });
    });
    E.custom = el("div", { class: "custom", hidden: true },
      el("span", { class: "small", text: "시작" }), E.start_in,
      el("button", { class: "btn small", type: "button", text: "달력", onclick: function () { calendar(E.start_in, false); } }),
      el("span", { class: "small", text: "끝" }), E.end_in,
      el("button", { class: "btn small", type: "button", text: "달력", onclick: function () { calendar(E.end_in, true); } }));
    E.range = el("div", { class: "range muted" });
    E.servers = el("div");
    E.localBtn = el("button", { class: "btn small", type: "button", text: "로컬 폴더...", onclick: toggleLocal });
    E.allBtn = el("button", { class: "btn small", type: "button", text: "전체 선택", onclick: toggleAll, hidden: true });
    E.test = el("button", { class: "btn", type: "button", text: "연결 테스트", onclick: connectionTest });
    E.start = el("button", { class: "btn pri", type: "button", text: "▶  점검 시작", onclick: function () { startCheck(null); } });
    E.cancel = el("button", { class: "btn pri", type: "button", text: "■  점검 중지", hidden: true, onclick: cancelCheck });
    E.hint = el("div", { class: "start-hint", hidden: true });
    E.inputs = [E.txt, E.priv, E.start_in, E.end_in];
    U.append(left, [
      el("div", { class: "left-scroll" },
        el("div", { class: "sec" },
          el("div", { class: "sec-head" }, el("span", { class: "n", text: "1" }), el("b", { text: "침해의심 IP 입력" }),
            el("span", { class: "sec-right muted small", text: "한 줄에 하나" })),
          el("div", { class: "ioc-box" }, E.txt),
          el("div", { class: "ioc-count" }, E.count, el("span", { text: "개 IP" }), E.stats),
          E.msg,
          el("div", { class: "tools" },
            el("button", { class: "btn small", type: "button", text: "파일 불러오기", onclick: loadFile }),
            el("button", { class: "btn small", type: "button", text: "지우기", onclick: function () { E.txt.value = ""; validate(); } }),
            el("button", { class: "btn small", type: "button", text: "제외·오류 목록", onclick: showIssues })),
          el("label", { class: "check" }, E.priv, el("span", { class: "small", text: "사설·자사 대역 IP도 점검 (내부 테스트용)" }))),
        el("div", { class: "sec" },
          el("div", { class: "sec-head" }, el("span", { class: "n", text: "2" }), el("b", { text: "조회 기간" })),
          E.seg, E.custom, E.range,
          el("div", { class: "help", text: "예) 10/21 · 1021 · 어제 · 2026-10-21 13:00\n날짜만 쓰면 시작 00:00, 끝 23:59 · 서버 점검은 최대 7일" })),
        el("div", { class: "sec" },
          el("div", { class: "sec-head" }, el("span", { class: "n", text: "3" }), el("b", { text: "대상 서버" }),
            el("span", { class: "sec-right" }, E.allBtn, E.localBtn)),
          E.servers)),
      el("div", { class: "left-foot" },
        el("div", { class: "row" }, E.test, E.start, E.cancel), E.hint)]);
  }

  function setBusy(on) {
    S.busy = !!on;
    E.inputs.forEach(function (i) { i.disabled = S.busy; });
    E.test.hidden = E.start.hidden = S.busy;
    E.cancel.hidden = !S.busy;
    E.cancel.disabled = false;
    E.cancel.textContent = "■  점검 중지";
    root.DetApp.setRunning(S.busy);
    renderPeriod();
    renderServers();
    refreshStart();
  }

  // ------------------------------------------------------------ 오른쪽
  function renderRight() {
    var r = E.right;
    U.clear(r);
    if (S.view === "result" && root.DetResult) return root.DetResult.render(r);
    if (S.view === "running") { buildRunning(r); return; }
    var steps = ["왼쪽 칸에 보안팀이 알려준 침해의심 IP 입력 (한 줄에 하나)", "조회 기간과 대상 서버 확인", "[점검 시작] 누르기"];
    U.append(r, el("div", { class: "empty-guide" },
      root.SecArt ? U.svg(root.SecArt.full("detective")) : null,
      el("h2", { text: "점검 결과가 여기에 표시됩니다" }),
      el("div", { class: "muted", text: "아래 순서대로 진행하세요." }),
      steps.map(function (t, i) { return el("div", { class: "step" }, el("span", { class: "n", text: String(i + 1) }), el("span", { text: t })); }),
      el("div", { class: "notice note", text: "· 서버의 원본 로그는 PC로 내려받지 않습니다. 서버에서 의심 IP가 든 줄만 걸러 받습니다.\n" +
        "· 결과 파일은 [보고서 저장]을 눌러야 만들어집니다. 점검 요약은 [점검 이력]에 남습니다." })));
  }

  function buildRunning(r) {
    E.runMeta = el("span", { class: "muted small" });
    E.runPct = el("b", { text: "0%" });
    E.runBar = el("div", { class: "bar" }, el("i"));
    E.runTime = el("div", { class: "muted small" });
    E.runRows = el("div", { class: "run-rows" });
    E.runFound = el("div", { class: "amber small" });
    U.append(r, [
      el("div", { class: "run-head" }, el("h2", { text: "점검 중..." }), E.runMeta),
      el("div", { class: "run-total" }, E.runPct, E.runBar), E.runTime, E.runRows,
      el("div", { class: "card", style: "padding:12px 14px;margin-top:6px" },
        el("div", { class: "card-title", text: "진행 방식" }),
        el("div", { class: "small muted pre", style: "white-space:pre-line",
          text: "서버마다 로그 파일을 차례로 열어, 서버 안에서 의심 IP가 든 줄만 골라 받습니다.\n원본 로그는 서버에 그대로 있고 PC로 내려받지 않습니다." }),
        E.runFound)]);
  }

  function updateRunning(stj) {
    var p = stj.progress || {};
    if (!E.runPct || !E.runPct.isConnected || !p.servers) return;
    E.runMeta.textContent = p.meta || "";
    E.runPct.textContent = p.total_pct + "%";
    E.runBar.firstChild.style.width = p.total_pct + "%";
    E.runTime.textContent = "경과 " + U.mmss(stj.elapsed_sec) +
      (p.remaining_sec !== null && p.remaining_sec !== undefined ? " · 남은 시간 약 " + U.mmss(p.remaining_sec) : "");
    U.clear(E.runRows);
    p.servers.forEach(function (s) {
      U.append(E.runRows, [el("span", { class: "name", text: s.name }),
        el("div", { class: "bar" + (s.state === "fail" ? " fail" : s.state === "done" ? " done" : "") },
          el("i", { style: "width:" + s.pct + "%" })),
        el("span", { class: "text " + (s.state === "fail" ? "red" : s.state === "done" ? "green" : "muted"), text: s.text })]);
    });
    E.runFound.textContent = p.matched_lines ? "지금까지 의심 IP가 기록된 로그 " + p.matched_lines + "줄" : "";
  }

  function setView(v) { S.view = v; return Promise.resolve(renderRight()); }

  // ------------------------------------------------------------ 점검 시작·중지
  function askPasswords(names, draft, passwords) {
    if (!names.length) return Promise.resolve(true);
    return api().missing_passwords(names, draft || null).then(function (r) {
      if (!r.ok) { U.alert(r.error, "탐정냥", "error"); return false; }
      if (!r.items.length) return true;
      return U.passwordDialog(r.items).then(function (got) {
        if (!got) return false;
        return api().set_passwords(got).then(function (s) {
          if (!s.ok) { U.alert(s.error, "SSH 비밀번호", "error"); return false; }
          return true;
        });
      });
    });
  }

  function startCheck(retry) {
    if (S.busy) return;
    var pre = Promise.resolve(true);
    if (!retry) {
      pre = validate().then(function () {
        if (!S.iv || !S.iv.count) { U.alert("점검할 IP가 없습니다.", "로그 점검"); return false; }
        if (st().unsaved && st().has_result) {
          return U.confirm("이전 결과를 보고서로 저장하지 않았습니다 (요약은 점검 이력에 있습니다).\n새로 점검할까요?",
            { title: "새 점검", yes: "새로 점검" });
        }
        return true;
      });
    }
    var names = retry ? (S.local ? [] : retry) : selectedNames();
    var prevView = S.view;
    return pre.then(function (ok) { return ok && askPasswords(names); }).then(function (ok) {
      if (!ok) return;
      return api().start_check({ iocs_text: S.ioc, include_private: S.includePrivate, period: S.period,
        start_text: S.startText, end_text: S.endText, servers: retry ? [] : selectedNames(), local_folder: S.local,
        retry: retry || null }).then(function (r) {
        if (!r.ok) { U.alert(r.error, "로그 점검", "error"); return; }
        S.job = r.job;
        setBusy(true);
        setView("running");
        return U.poll(r.job, updateRunning).then(function (stj) {
          S.job = null;
          setBusy(false);
          return root.DetApp.refreshState().then(function () { finish(stj, retry, prevView); });
        });
      });
    });
  }

  function finish(stj, retry, prevView) {
    var back = retry && prevView === "result" ? "result" : (st().has_result && prevView === "result" ? "result" : "empty");
    if (stj.state === "cancelled") { setView(back); return; }
    if (stj.state !== "done") {
      setView(back);
      U.alert("점검하지 못했습니다.\n" + (stj.error || ""), "로그 점검", "error");
      return;
    }
    var v = stj.value;
    if (root.DetResult) root.DetResult.reset();
    setView("result").then(function () {
      // 서버 체크 칸 옆에 지난 점검의 서버 상태를 보여 준다
      S.lastStatus = {};
      if (root.DetResult) root.DetResult.servers().forEach(function (s) { S.lastStatus[s.name] = s.state; });
      renderServers();
    });
    doneDialog(v).then(function () {
      if (v.history_error) U.alert(v.history_error, "점검 이력", "error");
    });
  }

  function doneDialog(v) {
    var stats = el("div", { class: "stats" }, [["로그 발견", v.accessed, "found"], ["404 있음", v.with_404, "c404"],
      ["500 있음", v.with_500, "c500"], ["위험", v.danger, "danger"]].map(function (x) {
      return el("div", { class: "stat " + x[2] }, el("span", { class: "small muted", text: x[0] }), el("b", { text: String(x[1]) }),
        el("span", { class: "small muted", text: "개" }));
    }));
    var warns = v.failed.map(function (f) {
      return el("div", { class: "warnbox", style: "margin-bottom:4px",
        text: "⚠  " + f.name + " 서버는 수집에 실패해 확인되지 않았습니다. (" + f.reason.slice(0, 60) + ")" });
    });
    if (v.parse_lines) {
      warns.push(el("div", { class: "warnbox", text: "⚠  로그 형식과 맞지 않는 줄이 " + v.parse_lines + "줄 있습니다." +
        (v.parse_in_result ? " 의심 IP가 든 " + v.parse_in_result + "줄은 결과에 '해석 실패'로 넣었으니 원문을 확인하세요."
          : " 결과 화면의 [읽지 못한 줄 보기]에서 확인하세요.") }));
    }
    var m = U.modal({ title: "점검 완료", heading: "IP " + v.ip_count + "개 점검을 마쳤습니다",
      sub: v.duration ? "소요 시간 " + v.duration : "", icon: "✔", iconClass: "ok", mid: true,
      body: [stats, warns], escValue: null,
      buttons: [{ text: "닫기", value: null }, { text: "결과 보기", cls: "pri", value: "show" }] });
    m.msg("결과는 아직 파일로 저장되지 않았습니다.", "");
    return m.done;
  }

  function cancelCheck() {
    if (!S.job) return;
    E.cancel.textContent = "중지하는 중...";
    E.cancel.disabled = true;
    api().cancel_job(S.job);
  }

  function connectionTest() {
    var names = selectedNames();
    if (S.local || !names.length) {
      U.alert("연결 테스트할 서버를 고르세요 (로컬 폴더 모드에서는 필요 없습니다).", "연결 테스트");
      return;
    }
    askPasswords(names).then(function (ok) {
      if (!ok) return;
      return api().start_connection_test(names).then(function (r) {
        if (!r.ok) { U.alert(r.error, "연결 테스트", "error"); return; }
        E.test.disabled = E.start.disabled = true;
        E.test.textContent = "연결 테스트 중...";
        return U.poll(r.job).then(function (stj) {
          E.test.disabled = false;
          E.test.textContent = "연결 테스트";
          refreshStart();
          if (stj.state !== "done") { U.alert(stj.error || "연결 테스트를 하지 못했습니다.", "연결 테스트", "error"); return; }
          U.listDialog({ title: "연결 테스트", heading: "연결 테스트 결과",
            columns: [{ key: "name", label: "서버" }, { key: "host", label: "주소" }, { key: "text", label: "결과" }],
            rows: stj.value, rowClass: function (x) { return x.ok ? "good" : "bad"; } });
        });
      });
    });
  }

  // ------------------------------------------------------------ 밖에서 부르는 것
  function mount(view) {
    var wrap = el("div", { class: "det-check" });
    var left = el("div", { class: "left" });
    E.right = el("div", { class: "det-right" });
    buildLeft(left);
    U.append(wrap, [left, E.right]);
    view.appendChild(wrap);
    S.period = (st() && st().config.general.default_period) || "7";
    renderPeriod();
    renderServers();
    renderRight();
    validate();
  }

  root.DetCheck = {
    mount: mount,
    show: function () { if (!S.busy) { renderServers(); validate(); } },
    setIocs: function (text) { E.txt.value = text; root.DetApp.goto("check"); validate(); },
    retry: function (names) { return startCheck(names); },
    busy: function () { return S.busy; },
    local: function () { return S.local; },
    showView: setView,
    onConfigChanged: function () { renderServers(); renderPeriod(); validate(); }
  };
})(window);
