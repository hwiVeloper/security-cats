/* 탐정냥 [서버 설정] 탭: 서버 / 판정 기준 / 일반 / AI 분석 / 이메일. 전역 DetSettings.
 * 문구는 iptrace settings_page.py 원본 그대로 (화면 테마는 본체에 어두운 화면이 없어 옮기지 않았다).
 * 고친 값은 초안(draft)에만 두고 [저장]해야 반영된다. 탭을 오가도 초안은 남는다.
 * 비밀번호·API 키·메일 토큰은 초안과 따로(secrets) 보내고, 설정 파일에는 쓰지 않는다 ([키 저장]·[토큰 저장]만 암호화해 저장).
 */
(function (root) {
  "use strict";
  var U = root.DetUI, el = U.el;
  var PAGES = [["server", "서버"], ["rule", "판정 기준"], ["general", "일반"], ["ai", "AI 분석"], ["email", "이메일"]];
  var T = { draft: null, cur: 0, page: "server", secrets: null, tests: {}, lastRow: 0, msg: "", msgCls: "muted", histCount: null };
  var E = {};

  function api() { return root.DetApp.api(); }
  function st() { return root.DetApp.st(); }
  function clone(v) { return JSON.parse(JSON.stringify(v)); }

  function resetDraft() {
    T.draft = clone(st().config);
    T.cur = Math.min(T.cur, Math.max(0, T.draft.servers.length - 1));
    T.secrets = { passwords: {}, ai_key: "", ai_save: !!T.draft.ai.key_saved, mail_token: "", mail_save: !!T.draft.email.token_saved };
  }

  function setMsg(text, cls) {
    T.msg = text; T.msgCls = cls || "muted";
    if (E.msg) { E.msg.textContent = text; E.msg.className = "small pre " + T.msgCls; }
  }

  // ------------------------------------------------------------ 입력 칸 도우미
  function input(obj, key, opts) {
    opts = opts || {};
    var i = el("input", { class: "inp" + (opts.mono ? " mono" : "") + (opts.width ? " fixed" : ""), value: obj[key] === undefined || obj[key] === null ? "" : String(obj[key]),
      style: opts.width ? "width:" + opts.width : null, type: opts.type || "text", "aria-label": opts.label || key });
    i.addEventListener("input", function () { obj[key] = opts.list ? split(i.value) : i.value; if (opts.onInput) opts.onInput(i.value); });
    if (opts.list) i.value = (obj[key] || []).join(", ");
    return i;
  }

  function checkbox(obj, key, label, hint) {
    var c = el("input", { type: "checkbox" });
    c.checked = !!obj[key];
    c.addEventListener("change", function () { obj[key] = c.checked; });
    // 안내가 없으면 체크 글이 안내 칸까지 쓴다 (긴 글이 옆 칸으로 넘쳐 겹치지 않게)
    return el("div", { class: "frow" }, el("span"), el("label", { class: "check" + (hint ? "" : " span2") }, c, el("span", { text: label })),
      hint ? el("span", { class: "muted small", text: hint }) : null);
  }

  function row(label, control, hint) {
    return el("div", { class: "frow" }, el("b", { text: label }), control, hint ? el("span", { class: "muted small", text: hint }) : el("span"));
  }

  function textArea(obj, key) {
    var t = el("textarea", { rows: "3", class: "mono" });
    t.value = obj[key] || "";
    t.addEventListener("input", function () { obj[key] = t.value; });
    return t;
  }

  function secretInput(kind) {
    var i = el("input", { class: "inp", type: "password", autocomplete: "off", value: T.secrets[kind] || "" });
    U.asciiInput(i, setMsg);
    i.addEventListener("input", function () { T.secrets[kind] = i.value; });
    return i;
  }

  function split(text) { return String(text || "").replace(/\n/g, ",").split(",").map(function (x) { return x.trim(); }).filter(Boolean); }

  function seg(items, value, onPick) {
    var s = el("div", { class: "seg" });
    items.forEach(function (it) {
      s.appendChild(el("button", { type: "button", class: value === it[0] ? "on" : "", text: it[1], onclick: function () {
        Array.prototype.forEach.call(s.children, function (b) { b.classList.remove("on"); });
        this.classList.add("on");
        onPick(it[0]);
      } }));
    });
    return s;
  }

  function section(title) { return el("div", { class: "card-title set-sec", text: title }); }

  // ------------------------------------------------------------ 서버
  function serverPage(body) {
    var d = T.draft, list = d.servers;
    var tbody = el("tbody");
    list.forEach(function (s, i) {
      var tr = el("tr", { class: "row" + (i === T.cur ? " sel" : "") },
        el("td", { class: "nowrap", text: s.name || "(새 서버)" }), el("td", { class: "nowrap", text: s.user || d.ssh.user || "" }),
        el("td", { class: "nowrap mono", text: s.host }));
      tr.addEventListener("click", function () { T.cur = i; render(); });
      tbody.appendChild(tr);
    });
    var left = el("div", { class: "srv-list" },
      el("div", { class: "tbl-wrap", style: "flex:1" }, el("table", { class: "tbl" },
        el("thead", null, el("tr", null, el("th", { text: "이름" }), el("th", { text: "계정" }), el("th", { text: "SSH 주소" }))), tbody)),
      el("button", { class: "btn", type: "button", text: "+ 서버 추가", onclick: function () { addServer(null); } }),
      el("button", { class: "btn", type: "button", text: "+ 같은 서버에 계정 추가", disabled: !list.length,
        onclick: function () { addServer(list[T.cur] && list[T.cur].name); } }));
    var right = el("div", { class: "srv-form" });
    U.append(body, el("div", { class: "srv-page" }, left, right));
    if (!list.length) {
      right.appendChild(el("div", { class: "muted", style: "padding:20px", text: "등록된 서버가 없습니다. 왼쪽 아래 [+ 서버 추가]를 누르세요." }));
      return;
    }
    var s = list[T.cur];
    var oldName = s.name;
    var title = el("h3", { text: s.name || "(새 서버)" });
    var pw = el("input", { class: "inp", type: "password", autocomplete: "off", value: T.secrets.passwords[s.name] || "", "aria-label": "비밀번호" });
    U.asciiInput(pw, setMsg);
    pw.addEventListener("input", function () { T.secrets.passwords[s.name] = pw.value; });
    var keyFile = input(s, "key_file", { mono: true });
    var auth = s.auth || d.ssh.auth || "password";
    function authState(a) { pw.disabled = a === "key"; keyFile.disabled = a !== "key"; }
    authState(auth);
    var nameIn = input(s, "name", { onInput: function (v) { title.textContent = v || "(새 서버)"; } });
    nameIn.addEventListener("blur", function () {   // 이름을 바꾸면 그 서버의 비밀번호 칸 값도 새 이름으로
      if (s.name !== oldName && T.secrets.passwords[oldName] !== undefined) {
        T.secrets.passwords[s.name] = T.secrets.passwords[oldName];
        delete T.secrets.passwords[oldName];
      }
      oldName = s.name;
      render();
    });
    // 로그 위치 (경로마다 형식)
    if (!s.logs || !s.logs.length) s.logs = (s.log_paths || []).map(function (p) { return { path: p, format: s.format }; });
    if (!s.logs.length) s.logs.push({ path: "", format: s.format || "webtob_combined" });
    var logBox = el("div", { class: "log-rows" });
    function fmtSelect(l, idx) {
      var sel = el("select", { class: "sel" }, Object.keys(d.log_formats).map(function (n) { return el("option", { value: n, text: n }); }));
      if (!(l.format in d.log_formats)) sel.appendChild(el("option", { value: l.format, text: l.format }));
      sel.value = l.format;
      sel.addEventListener("change", function () { l.format = sel.value; T.lastRow = idx; });
      sel.addEventListener("focus", function () { T.lastRow = idx; });
      return sel;
    }
    function drawLogs() {
      U.clear(logBox);
      U.append(logBox, el("div", { class: "log-row head" }, el("span", { class: "small muted", text: "로그 경로 (* 사용 가능)" }),
        el("span", { class: "small muted", text: "로그 형식" }), el("span")));
      s.logs.forEach(function (l, idx) {
        var p = input(l, "path", { mono: true, label: "로그 경로" });
        p.addEventListener("focus", function () { T.lastRow = idx; });
        logBox.appendChild(el("div", { class: "log-row" }, p, fmtSelect(l, idx),
          el("button", { class: "btn small", type: "button", text: "×", "aria-label": "경로 지우기", onclick: function () {
            if (s.logs.length > 1) s.logs.splice(idx, 1); else s.logs[0].path = "";   // 마지막 줄은 지우지 않고 비운다
            T.lastRow = 0;
            drawLogs();
          } })));
      });
    }
    drawLogs();
    var testBox = el("div", { class: "test-box" });
    drawTest(testBox, s);
    U.append(right, [
      el("div", { class: "srv-title" }, title, el("span", { class: "grow" }),
        el("button", { class: "btn danger", type: "button", text: "삭제", onclick: function () {
          U.confirm(s.name + " 서버를 삭제할까요? ([저장]해야 반영됩니다)", { title: "서버 삭제", yes: "삭제" }).then(function (yes) {
            if (!yes) return;
            list.splice(T.cur, 1);
            T.cur = Math.max(0, T.cur - 1);
            render();
          });
        } })),
      el("div", { class: "warnbox", text: "⚠  서비스 계정은 절대 사용하지 마세요. 인프라팀을 통해 개인 계정으로 로그에 접근할 수 있도록 권한을 받아 사용하세요." }),
      section("접속 정보"),
      el("div", { class: "fgrid" },
        row("이름", nameIn), row("SSH 주소", input(s, "host", { mono: true })),
        row("포트", input(s, "port", { width: "90px" })),
        row("계정", input(s, "user"), "비우면 공통 계정(" + (d.ssh.user || "미설정") + ")"),
        row("인증 방식", seg([["password", "비밀번호"], ["key", "키 파일"]], auth, function (v) { s.auth = v; authState(v); })),
        row("비밀번호", pw, "저장 안 함 · 프로그램이 켜져 있는 동안만 사용"),
        row("키 파일", el("span", { class: "inline" }, keyFile, el("button", { class: "btn small", type: "button", text: "...",
          onclick: function () { api().pick_key_file().then(function (r) { if (r.ok) { s.key_file = r.path; keyFile.value = r.path; } }); } })))),
      section("로그 위치"), logBox,
      el("div", { class: "tools" },
        el("button", { class: "btn small", type: "button", text: "+ 경로 추가", onclick: function () {
          var last = s.logs[s.logs.length - 1];
          s.logs.push({ path: "", format: last ? last.format : "webtob_combined" });   // 새 줄은 위 줄의 형식
          drawLogs();
        } }),
        el("button", { class: "btn small", type: "button", text: "형식 편집", onclick: function () {
          var l = s.logs[T.lastRow] || s.logs[0];
          formatDialog(l.format, function (name) { l.format = name; drawLogs(); });
        } }),
        el("button", { class: "btn small", type: "button", text: "+ 새 형식", onclick: function () {
          var l = s.logs[T.lastRow] || s.logs[0];
          formatDialog(null, function (name) { l.format = name; drawLogs(); });
        } })),
      el("div", { class: "help", text: "예) /data/webserver/APP/log/*_ssl/access*.log*\n[형식 편집]·[+ 새 형식]은 마지막으로 고른 줄에 적용됩니다" }),
      testBox,
      el("div", { class: "tools" }, el("button", { class: "btn", type: "button", text: "연결 테스트", onclick: function () { testServer(s, testBox, pw); } }),
        el("span", { class: "muted small", text: "연결 테스트는 접속·로그 폴더·파일 목록을 확인하고, 형식 확인을 위해 최근 로그 앞 5줄만 받습니다." }))]);
  }

  function addServer(after) {
    api().new_server(T.draft, after || null).then(function (r) {
      if (!r.ok) { U.alert(r.error, "서버 설정", "error"); return; }
      T.draft.servers.splice(r.index, 0, r.server);
      T.cur = r.index;
      render();
      if (r.message) setMsg(r.message, "amber");
    });
  }

  function drawTest(box, s, running) {
    U.clear(box);
    var r = T.tests[s.name];
    if (running) { box.appendChild(el("div", { class: "muted", text: "연결 테스트 중..." })); return; }
    if (!r) { box.appendChild(el("div", { class: "muted", text: "연결 테스트 결과가 여기에 표시됩니다." })); return; }
    box.appendChild(el("div", { class: r.ok ? "green" : "red", style: "font-weight:700", text: r.text }));
    (r.paths || []).forEach(function (p) {
      box.appendChild(el("div", { class: "test-path" }, el("span", { class: "mono small", text: "· " + p.short }),
        el("span", { class: "small " + (p.good ? "green" : "amber"), text: p.line }),
        p.recommend ? el("span", { class: "small amber", text: "추천: " + p.recommend.name + " (" + p.recommend.matched + "/" + p.recommend.total + ")" }) : null,
        p.recommend ? el("button", { class: "btn small", type: "button", text: "이 형식 적용", onclick: function () {
          applyFormat(s, p.path, p.recommend);
        } }) : null));
    });
  }

  function applyFormat(s, path, rec) {
    if (!(rec.name in T.draft.log_formats)) T.draft.log_formats[rec.name] = rec.pattern;
    (s.logs || []).forEach(function (l) { if (l.path === path) l.format = rec.name; });
    render();
    setMsg("'" + path + "'의 로그 형식을 '" + rec.name + "'(으)로 바꿨습니다. [저장]해야 반영됩니다.", "amber");
  }

  function testServer(s, box, pwInput) {
    var typed = {};
    if (T.secrets.passwords[s.name]) typed[s.name] = T.secrets.passwords[s.name];
    var ready = Object.keys(typed).length ? Promise.resolve(true) :
      api().missing_passwords([s.name], T.draft).then(function (m) {
        if (!m.ok) { U.alert(m.error, "연결 테스트", "error"); return false; }
        if (!m.items.length) return true;
        return U.passwordDialog(m.items).then(function (got) {
          if (!got) return false;
          return api().set_passwords(got).then(function (r) { if (!r.ok) { U.alert(r.error, "SSH 비밀번호", "error"); return false; } return true; });
        });
      });
    ready.then(function (ok) {
      if (!ok) return;
      api().start_connection_test([s.name], T.draft, typed).then(function (r) {
        if (!r.ok) { U.alert(r.error, "연결 테스트", "error"); return; }
        drawTest(box, s, true);
        U.poll(r.job).then(function (stj) {
          if (stj.state !== "done") { T.tests[s.name] = { ok: false, text: "✖ " + (stj.error || "연결 테스트를 하지 못했습니다."), paths: [] }; }
          else {
            T.tests[s.name] = stj.value[0];
            if (stj.value[0].auth_failed) { delete T.secrets.passwords[s.name]; pwInput.value = ""; }
          }
          if (box.isConnected) drawTest(box, s);
        });
      });
    });
  }

  // ------------------------------------------------------------ 형식 편집 (원본 FormatDialog)
  function formatDialog(name, onSaved) {
    api().format_help().then(function (h) {
      var d = T.draft;
      var nameIn = el("input", { class: "inp", value: name || "" });
      var fmt = el("input", { class: "inp mono", value: name ? (d.log_formats[name] || "") : '%h %l %u %t "%r" %s %b' });
      var ex = el("select", { class: "sel" }, el("option", { value: "", text: "예시 넣기 ▾" }),
        h.examples.map(function (e, i) { return el("option", { value: String(i), text: e.name + " · " + e.label }); }));
      var sample = el("textarea", { rows: "5", class: "mono", placeholder: "샘플 로그 (마스킹한 실제 로그 1~5줄)" });
      var out = el("div", { class: "small pre", style: "min-height:2.6em" });
      function test() {
        return api().try_format(fmt.value, sample.value).then(function (r) {
          out.textContent = r.line;
          out.className = "small pre " + (r.level === "ok" ? "green" : r.level === "warn" ? "amber" : "red");
          return r;
        });
      }
      ex.addEventListener("change", function () {
        var e = h.examples[+ex.value];
        if (!e) return;
        fmt.value = e.pattern;
        if (!nameIn.value.trim()) nameIn.value = e.name;
        ex.value = "";
        if (sample.value.trim()) test();
      });
      var m = U.modal({ title: name ? "로그 형식 편집" : "새 로그 형식", heading: name ? "로그 형식 편집" : "새 로그 형식", wide: true,
        icon: "%", escValue: null,
        body: [
          el("div", { class: "fgrid" }, row("형식 이름", nameIn), row("형식", el("span", { class: "inline" }, ex, fmt))),
          el("div", { class: "tbl-wrap", style: "margin:8px 0;max-height:180px" }, el("table", { class: "tbl" }, el("tbody", null,
            h.help.map(function (x) { return el("tr", null, el("td", { class: "mono nowrap", text: x.token }), el("td", { text: x.text })); })))),
          el("div", { class: "muted small", text: "IP와 시간만 읽혀도 점검됩니다. 요청·응답 코드가 없는 로그(에러·업무 로그)는 404·500·공격 판정을 하지 않습니다." }),
          el("b", { style: "display:block;margin-top:8px", text: "샘플 로그 (마스킹한 실제 로그 1~5줄)" }), sample, out],
        buttons: [
          { text: "자동 확인", onClick: function () {
            api().auto_format(sample.value, d.log_formats).then(function (r) {
              if (!r.ok) { out.textContent = r.error; out.className = "small pre red"; return; }
              fmt.value = r.pattern;
              if (r.is_new) nameIn.value = r.name;
              out.textContent = r.line;
              out.className = "small pre " + (r.level === "ok" ? "green" : "amber");
            });
            return false;
          } },
          { text: "시험", onClick: function () { test(); return false; } },
          { text: "닫기", value: null },
          { text: "저장", cls: "pri", onClick: function (close) {
            var n = nameIn.value.trim();
            if (!n) return false;
            api().try_format(fmt.value, "").then(function (r) {
              if (r.line.indexOf("형식 오류") === 0) { U.alert(r.line, "로그 형식", "error"); return; }
              d.log_formats[n] = fmt.value;
              close(n);
              onSaved(n);
            });
            return false;
          } }] });
    });
  }

  // ------------------------------------------------------------ 판정 기준·일반
  function rulePage(body) {
    var g = T.draft.general, det = T.draft.detect;
    var sigInfo = el("div", { class: "small" });
    function showSig() {
      api().signature_info(det.signature_file).then(function (r) {
        sigInfo.textContent = r.error || r.text;
        sigInfo.className = "small " + (r.error ? "red" : "green");
      });
    }
    var sig = input(det, "signature_file", { mono: true });
    sig.addEventListener("blur", showSig);
    showSig();
    U.append(body, [
      section("IP 대역"),
      el("div", { class: "fgrid" },
        row("자사 대역", input(g, "own_networks", { list: true, mono: true }), "입력한 IP 중 이 대역은 자동으로 뺍니다. 자사 공인 대역도 넣어 두세요."),
        row("L4/프록시 IP", input(g, "trusted_proxies", { list: true, mono: true }), "로그에서 이 IP는 매칭하지 않습니다 (헬스체크 등).")),
      section("판정 기준"),
      el("div", { class: "fgrid" },
        row("경로 스캔 기준", el("span", { class: "inline" }, "404 응답이 ", input(det, "scan_404_threshold", { width: "80px" }),
          " 건 이상이면 '경로 스캔'으로 판정")),
        row("공격 시그니처", el("span", { class: "inline" }, sig, el("button", { class: "btn small", type: "button", text: "...",
          onclick: function () { api().pick_signature_file().then(function (r) { if (r.ok) { det.signature_file = r.path; sig.value = r.path; showSig(); } }); } }))),
        row("", sigInfo)),
      section("위험도는 이렇게 정합니다"),
      el("div", { class: "legend" }, [["CRITICAL", "공격 요청이 200으로 성공 (웹셸·명령 실행·SQLi)"], ["HIGH", "그 밖의 공격 200 성공, 민감 파일 노출"],
        ["MEDIUM", "500 유발, 공격 시도(4xx), 404 다수(경로 스캔), 스캐너 도구"], ["LOW", "일반 접속"]].map(function (x) {
        return el("div", null, el("span", { class: "grade " + x[0], text: x[0] }), " ", x[1]);
      }))]);
  }

  function generalPage(body) {
    var g = T.draft.general, ssh = T.draft.ssh;
    var saveDir = input(g, "save_dir", { mono: true });
    var fmtList = el("datalist", { id: "det-fmt-names" }, Object.keys(T.draft.log_formats).map(function (n) { return el("option", { value: n }); }));
    var localFmt = input(g, "local_log_format");
    localFmt.setAttribute("list", "det-fmt-names");
    U.append(body, [
      section("점검"),
      el("div", { class: "fgrid" },
        row("기본 조회 기간", seg([["today", "오늘"], ["yesterday", "어제"], ["7", "7일"]], g.default_period, function (v) { g.default_period = v; })),
        row("기본 저장 폴더", el("span", { class: "inline" }, saveDir, el("button", { class: "btn small", type: "button", text: "...",
          onclick: function () { api().pick_folder("기본 저장 폴더").then(function (r) { if (r.ok) { g.save_dir = r.path; saveDir.value = r.path; } }); } }))),
        row("SSH 공통 계정", input(ssh, "user"), "서버별 계정이 비어 있을 때 사용 · 서비스 계정 금지, 로그 접근 권한을 받은 개인 계정"),
        row("SSH 시간 제한", el("span", { class: "inline" }, input(ssh, "connect_timeout", { width: "80px" }), " 초")),
        row("동시 점검 서버 수", input(ssh, "workers", { width: "80px" }), "SSH 주소가 같은 항목(api·fe 등)은 이 값과 상관없이 한 대씩 차례로 점검"),
        row("로컬 로그 형식", el("span", { class: "inline" }, localFmt, fmtList), "[로컬 폴더...]로 점검할 때 쓰는 형식")),
      section("서버 부하"),
      el("div", { class: "fgrid" },
        row("파일당 최대 줄 수", input(ssh, "max_lines_per_file", { width: "120px" }), "의심 IP가 든 줄을 파일마다 이만큼만 받음. 넘으면 '부분 분석'으로 표시"),
        row("서버 작업 시간 제한", input(ssh, "server_timeout", { width: "80px" }), "초. 파일 하나를 읽다 이 시간이 지나면 서버가 스스로 멈추고 그 파일은 '부분 분석'으로 표시"),
        checkbox(ssh, "evidence_hash", "증적 해시(sha256) 계산", "켜면 파일을 한 번 더 끝까지 읽음 (디스크 읽기 2배)")),
      section("예전 iptrace 데이터"),
      el("div", { class: "tools" }, el("button", { class: "btn", type: "button", text: "iptrace 폴더에서 가져오기", onclick: importIptrace }),
        el("span", { class: "muted small", text: "탐정냥에 서버나 점검 이력이 없을 때만 가져와요. 원본은 그대로 둬요." }))]);
  }

  // ------------------------------------------------------------ AI 분석·이메일
  function aiPage(body) {
    var a = T.draft.ai;
    var header = input(a, "key_header"), prefix = input(a, "key_prefix");
    var testLine = el("span", { class: "small" });
    var testBtn = el("button", { class: "btn", type: "button", text: "연결 테스트", onclick: function () {
      testBtn.disabled = true;
      testLine.textContent = "연결 중… (최대 " + a.timeout + "초)";
      testLine.className = "small muted";
      api().test_ai(a, T.secrets.ai_key || "").then(function (r) {
        if (!r.ok) { testBtn.disabled = false; testLine.textContent = "연결 실패: " + r.error; testLine.className = "small red"; return; }
        U.poll(r.job).then(function (stj) {
          testBtn.disabled = false;
          var v = stj.value || { ok: false, line: "연결 실패: " + (stj.error || "") };
          testLine.textContent = v.line;
          testLine.className = "small " + (v.ok ? "green" : "red");
        });
      });
    } });
    var keyIn = secretInput("ai_key");
    U.append(body, [
      el("div", { class: "muted small pre", text: "결과 화면에서 IP를 고르고 [AI 분석]을 누르면, 그 IP의 로그 줄(같은 요청은 묶음)과 규칙 판정을 사내 AI에 보내 " +
        "분석 결과를 받습니다. 위험도 판정은 규칙 기준 그대로이고 AI 분석은 참고용입니다. 서버의 원본 로그 파일은 보내지 않습니다." }),
      section("AI 분석 (선택)"),
      el("div", { class: "fgrid" },
        checkbox(a, "enabled", "AI 분석 사용 (결과 화면에 [AI 분석] 버튼 표시)"),
        row("API 방식", seg([["openai", "OpenAI 호환"], ["anthropic", "Anthropic"]], a.api, function (v) {
          // 방식을 바꾸면 키 헤더 기본값도 맞춘다 (사용자가 직접 바꾼 값은 그대로 둔다)
          var now = [a.key_header.trim(), a.key_prefix];
          if (v === "anthropic" && now[0] === "Authorization" && now[1] === "Bearer ") { a.key_header = "x-api-key"; a.key_prefix = ""; }
          else if (v !== "anthropic" && now[0] === "x-api-key" && now[1] === "") { a.key_header = "Authorization"; a.key_prefix = "Bearer "; }
          a.api = v; header.value = a.key_header; prefix.value = a.key_prefix;
        }), "게이트웨이가 알려준 방식 (Claude는 Anthropic)"),
        row("주소 (URL)", input(a, "url", { mono: true }), "예: https://ai-gw.회사/v1  ·  /v1로 끝나면 OpenAI는 /chat/completions, Anthropic은 /messages를 붙임"),
        row("모델 이름", input(a, "model"), "OpenAI 호환은 비워도 됨. Anthropic은 꼭 넣어야 함"),
        row("키 헤더 이름", header, "예: Authorization, x-api-key, apikey"),
        row("키 앞 글자", prefix, "Authorization이면 'Bearer ' (뒤 빈칸 포함), x-api-key면 비움"),
        row("API 키", keyIn, st().has_ai_key ? "입력됨 (바꿀 때만 다시 입력)" : "프로그램을 끄면 지워짐 (저장하려면 아래 체크)"),
        checkbox(T.secrets, "ai_save", "이 PC에 키 저장 (Windows 계정으로 암호화, 다른 PC·계정에서는 못 씀)"),
        row("추가 헤더", textArea(a, "extra_headers"), "게이트웨이가 더 요구하는 헤더. 한 줄에 '이름: 값'")),
      section("보낼 양·연결"),
      el("div", { class: "fgrid" },
        row("보낼 최대 줄 수", input(a, "max_lines", { width: "80px" }), "IP 하나당. 같은 요청은 한 줄로 묶고 공격 태그, 많이 반복된 요청부터 보냄"),
        row("시간 제한", el("span", { class: "inline" }, input(a, "timeout", { width: "80px" }), " 초")),
        checkbox(a, "mask", "민감값 가리고 보내기", "토큰·세션·비밀번호 값, 주민번호, 전화번호, 카드번호, 이메일 → ***"),
        checkbox(a, "verify_tls", "TLS 인증서 확인", "사내 인증서 오류가 나면 끄기"),
        checkbox(a, "use_proxy", "시스템 프록시 사용", "보통 끔 (사내 주소는 바로 접속)"),
        checkbox(a, "anthropic_fallback", "Anthropic: 거절되면 대체 모델 사용", "Claude API에 바로 연결할 때만. 게이트웨이는 지원하지 않을 수 있음")),
      el("div", { class: "tools" }, testBtn, testLine),
      el("div", { class: "muted small", text: "저장하지 않아도 지금 입력한 값으로 시험합니다." })]);
  }

  function emailPage(body) {
    var em = T.draft.email;
    var testLine = el("span", { class: "small" });
    var testBtn = el("button", { class: "btn", type: "button", text: "시험 메일 보내기", onclick: function () {
      var sender = el("input", { class: "inp", value: em.sender || "" }), to = el("input", { class: "inp", value: em.to || "" });
      var host = String(em.url || "").split("/")[2] || em.url;
      var m = U.modal({ title: "시험 메일 보내기", heading: "시험 메일을 보낼 주소를 넣으세요", icon: "@", mid: true, escValue: null,
        body: [el("div", { class: "fgrid" }, row("발신자", sender, "'주소;이름' 가능 (예: secu@회사.co.kr;보안팀)"),
          row("받는 사람", to, "여러 명은 , 또는 ; 로 구분")), el("div", { class: "muted small", text: "발송 주소: " + host })],
        buttons: [{ text: "취소", value: null }, { text: "보내기", cls: "pri", onClick: function (close) {
          api().send_test_mail(em, sender.value, to.value, T.secrets.mail_token || "").then(function (r) {
            if (!r.ok) { m.msg(r.error, "red"); return; }
            close(true);
            testBtn.disabled = true;
            testLine.textContent = "보내는 중… (최대 " + em.timeout + "초)";
            testLine.className = "small muted";
            U.poll(r.job).then(function (stj) {
              testBtn.disabled = false;
              var v = stj.value || { ok: false, line: "보내기 실패: " + (stj.error || "") };
              testLine.textContent = v.line;
              testLine.className = "small " + (v.ok ? "green" : "red");
            });
          });
          return false;
        } }] });
    } });
    U.append(body, [
      el("div", { class: "muted small pre", text: "켜면 결과 화면의 [회신 요약 복사]가 [이메일 보내기]로 바뀝니다. 회신 요약을 본문으로, HTML 보고서를 첨부해 " +
        "사내 메일 API(POST /email/send)로 보냅니다. 제목·본문의 개인정보는 가리고 보냅니다." }),
      section("이메일로 결과 보내기 (선택)"),
      el("div", { class: "fgrid" },
        checkbox(em, "enabled", "이메일 보내기 사용"),
        row("발송 주소 (URL)", input(em, "url", { mono: true }), "예: https://mail-api.회사  ·  /email/send로 끝나지 않으면 자동으로 붙임"),
        row("서비스코드", input(em, "service_seq"), "필수. 헤더 appServiceSeq (관리자에게 발급받은 기준정보)"),
        row("토큰 헤더 이름", input(em, "token_header"), "규격: Authorization. apiVersion(1.0)은 자동으로 넣음"),
        row("토큰 앞 글자", input(em, "token_prefix"), "규격은 토큰만 보냄 (비움). 'Bearer '가 필요하면 넣음"),
        row("인증 토큰", secretInput("mail_token"), st().has_mail_token ? "입력됨 (바꿀 때만 다시 입력)" : "프로그램을 끄면 지워짐 (저장하려면 아래 체크)"),
        checkbox(T.secrets, "mail_save", "이 PC에 토큰 저장 (Windows 계정으로 암호화, 다른 PC·계정에서는 못 씀)"),
        row("추가 헤더", textArea(em, "extra_headers"), "발송 API가 더 요구하는 헤더. 한 줄에 '이름: 값'")),
      section("보내는 사람·받는 사람"),
      el("div", { class: "fgrid" },
        row("발신자", input(em, "sender"), "필수. '주소;이름' 가능 (예: secu@회사.co.kr;보안팀)"),
        row("기본 받는 사람", input(em, "to"), "필수. 여러 명은 , 또는 ; 로 구분. 보낼 때 바꿀 수 있음"),
        row("기본 참조", input(em, "cc")),
        row("제목 앞말", input(em, "title_prefix"), "메일 제목과 첨부 파일 이름 맨 앞에 붙음")),
      section("응답·연결"),
      el("div", { class: "fgrid" },
        row("성공 응답 코드", input(em, "success_code", { width: "100px" }), "응답 resCode가 이 값이면 성공. 비우면 처리 상태(transStatus = O)만 봄"),
        row("시간 제한", el("span", { class: "inline" }, input(em, "timeout", { width: "80px" }), " 초")),
        checkbox(em, "mask_report", "첨부 보고서의 URL 민감값 가리기", "토큰·세션 같은 쿼리 값을 *** 로"),
        checkbox(em, "verify_tls", "TLS 인증서 확인", "사내 인증서 오류가 나면 끄기"),
        checkbox(em, "use_proxy", "시스템 프록시 사용", "보통 끔 (사내 주소는 바로 접속)")),
      el("div", { class: "tools" }, testBtn, testLine),
      el("div", { class: "muted small", text: "저장하지 않아도 지금 입력한 값으로 보냅니다. 보낼 때 발신자·받는 사람을 묻습니다." })]);
  }

  // ------------------------------------------------------------ 가져오기·저장
  function importIptrace() {
    api().import_iptrace().then(function (r) {
      if (!r.ok) { if (r.error) U.alert(r.error, "iptrace 데이터 가져오기", "error"); return; }
      return root.DetApp.refreshState().then(function () {
        resetDraft();
        T.histCount = null;
        render();
        setMsg("가져왔어요: " + r.copied.join(", ") + (r.replaced_rules ? ", rules/signatures.json" : "") +
          (r.secrets_note ? "\n" + r.secrets_note : ""), r.secrets_note ? "amber" : "green");
        if (root.DetCheck) root.DetCheck.onConfigChanged();
      });
    });
  }

  function save() {
    api().save_config(T.draft, T.secrets).then(function (r) {
      if (!r.ok) {
        U.alert(r.error + (r.errors ? "\n\n" + r.errors.join("\n") : ""), "서버 설정", "error");
        return;
      }
      return root.DetApp.refreshState().then(function () {
        var page = T.page, cur = T.cur;
        resetDraft();
        T.page = page; T.cur = cur;
        render();
        setMsg(r.message, "green");
        if (root.DetCheck) root.DetCheck.onConfigChanged();
      });
    });
  }

  function revert() {
    resetDraft();
    T.tests = {};
    render();
    setMsg("저장된 값으로 되돌렸습니다.", "muted");
  }

  function render() {
    var v = E.view;
    U.clear(v);
    var hasServers = st().servers.length > 0;
    var body = el("div", { class: "set-body" });
    E.msg = el("span", { class: "small pre " + T.msgCls, text: T.msg });
    var importCard = null;
    if (!hasServers && T.histCount === 0) {
      importCard = el("div", { class: "card import-card" },
        el("b", { text: "예전 iptrace 데이터가 있나요?" }),
        el("div", { class: "small muted", text: "iptrace.exe 가 있던 폴더를 고르면 서버 설정·점검 이력·규칙을 가져와요. 원본은 그대로 둬요." }),
        el("div", null, el("button", { class: "btn pri", type: "button", text: "iptrace 폴더에서 가져오기", onclick: importIptrace })));
    }
    U.append(v, el("div", { class: "set" },
      el("div", { class: "set-head" }, el("h2", { text: "서버 설정" }),
        el("span", { class: "small " + (hasServers ? "muted" : "amber"), text: hasServers
          ? "서버를 등록하면 [로그 점검] 탭에서 고를 수 있습니다. 비밀번호는 저장하지 않습니다."
          : "먼저 점검할 서버를 추가하세요. 이미 받아 둔 로그 파일만 볼 때는 [로그 점검] 탭의 [로컬 폴더...]를 쓰면 됩니다." })),
      importCard,
      seg(PAGES, T.page, function (p) { T.page = p; render(); }),
      body,
      el("div", { class: "set-foot" }, E.msg, el("span", { class: "grow" }),
        el("button", { class: "btn", type: "button", text: "되돌리기", onclick: revert }),
        el("button", { class: "btn pri", type: "button", text: "저장", onclick: save }))));
    ({ server: serverPage, rule: rulePage, general: generalPage, ai: aiPage, email: emailPage })[T.page](body);
  }

  root.DetSettings = {
    mount: function (view) { E.view = view; resetDraft(); },
    show: function () {
      if (!T.draft) resetDraft();
      // 가져오기 카드는 탐정냥이 비어 있을 때만 (서버 0대 · 이력 0건)
      api().list_history("").then(function (r) { T.histCount = r.ok ? r.rows.length : null; render(); });
      render();
    }
  };
})(window);
