/* 브라우저 단독 미리보기용 탐정냥 가짜 API (?mock=1). pywebview.api.detective 에 붙는다.
 * 모양은 seccats/cats/detective/api.py 의 "API 약속"과 같다 (docs/superpowers/plans/2026-12-01-stage4-detective.md).
 * - 서버 3대: web01, web02, M-web01-api. 점검은 약 3초. web02 는 처음에 호스트 키를 묻고(신뢰하면 다시 안 물음),
 *   M-web01-api 는 "접속 실패"로 끝난다. 비밀번호는 web01 계정만 처음에 묻는다.
 * - 결과: IP 6개 (CRITICAL 1, HIGH 1, MEDIUM 1, LOW 1, 미발견 2), 해석 실패 3줄, 192.0.2.10 은 로그 620줄(500줄 넘음).
 * - &empty=1: 서버 0대·이력 0건 (iptrace 가져오기 카드 확인용). &ai=1: AI 분석 켬. &mail=1: 이메일 켬.
 */
(function (root) {
  "use strict";
  if (!/[?&]mock=1(&|$)/.test(root.location.search)) return;
  var q = root.location.search;
  var EMPTY = /[?&]empty=1(&|$)/.test(q);

  function reply(v) { return new Promise(function (r) { setTimeout(function () { r(JSON.parse(JSON.stringify(v))); }, 60); }); }
  function clone(v) { return JSON.parse(JSON.stringify(v)); }
  function pad(n) { return (n < 10 ? "0" : "") + n; }
  function ymd(d) { return d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" + pad(d.getDate()); }
  function hm(d) { return pad(d.getHours()) + ":" + pad(d.getMinutes()); }
  var NOW = new Date(2026, 9, 22, 9, 30);
  var ASCII = "영문·숫자·기호만 입력할 수 있습니다. 한/영 키를 확인하세요.";

  function server(name, host, user) {
    return { name: name, host: host, port: 22, user: user, auth: "", key_file: "",
      log_paths: ["/data/webserver/APP/log/*_ssl/access*.log*"], format: "webtob_combined",
      logs: [{ path: "/data/webserver/APP/log/*_ssl/access*.log*", format: "webtob_combined" }] };
  }
  var config = {
    version: 2,
    general: { theme: "light", timezone: "Asia/Seoul", default_period: "7", save_dir: "out", local_log_format: "webtob_combined",
      own_networks: ["10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"], trusted_proxies: [] },
    detect: { signature_file: "rules/signatures.json", scan_404_threshold: 20,
      upload_paths: ["/upload", "/uploads", "/files", "/attach", "/data", "/fileupload"] },
    report: { mask_query: false },
    ssh: { user: "logviewer", auth: "password", key_file: "", known_hosts: "config/known_hosts", connect_timeout: 10,
      command_timeout: 600, server_timeout: 180, max_lines_per_file: 100000, workers: 2, use_ionice: true, evidence_hash: false },
    log_formats: { webtob_default: '%h %l %u %t "%r" %s %b',
      webtob_combined: '%h %l %u %t "%r" %s %b "%{Referer}i" "%{User-Agent}i"',
      webtob_error: "[%{%Y-%m-%dT%H:%M:%S}t] [CLIENT(%h)] %*" },
    ai: { enabled: /[?&]ai=1(&|$)/.test(q), api: "openai", url: "https://ai.foo.bar/v1", model: "gw-model", key_header: "Authorization",
      key_prefix: "Bearer ", key_saved: false, extra_headers: "", max_lines: 60, timeout: 120, mask: true, verify_tls: true,
      use_proxy: false, anthropic_fallback: false },
    email: { enabled: /[?&]mail=1(&|$)/.test(q), url: "https://internal.mailapi.com", token_header: "Authorization", token_prefix: "",
      token_saved: false, service_seq: "S-001", extra_headers: "", sender: "secu@foo.bar;보안팀", to: "security@foo.bar", cc: "",
      title_prefix: "[IPtrace]", success_code: "0", timeout: 30, mask_report: true, verify_tls: true, use_proxy: false },
    servers: EMPTY ? [] : [server("web01", "10.0.0.11", "me"), server("web02", "10.0.0.12", ""), server("M-web01-api", "10.0.0.13", "")]
  };
  var session = { passwords: { "logviewer@10.0.0.12:22": "x", "logviewer@10.0.0.13:22": "x" }, failed: {},
    aiKey: "", mailToken: "", aiHosts: {}, trusted: {} };
  var unsaved = false, result = null, ioc = null, job = null, jobs = {}, seq = 0;

  function eff(s) { return { user: s.user || config.ssh.user, auth: s.auth || config.ssh.auth }; }
  function pkey(s) { return eff(s).user + "@" + s.host + ":" + (s.port || 22); }
  function byName(n) { return config.servers.filter(function (s) { return s.name === n; })[0]; }

  // ------------------------------------------------------------ IP 입력 (ioc.parse_text 를 줄인 판)
  function parse(text, includePrivate) {
    var seen = {}, out = { entries: [], dup: 0, excluded: [], errors: [], warnings: [] };
    (text || "").split(/\n/).forEach(function (line, i) {
      line.replace(/#.*/, "").split(/[,\s;|]+/).forEach(function (tok) {
        if (!tok) return;
        var t = tok.replace(/\[\.\]/g, ".");
        if (!/^[0-9a-fA-F:.\-\/]+$/.test(t)) return;
        var m = /^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})(\/(\d{1,2}))?$/.exec(t);
        if (!m || [m[1], m[2], m[3], m[4]].some(function (x) { return +x > 255; })) { out.errors.push([i + 1, tok]); return; }
        if (seen[t]) { out.dup++; return; }
        seen[t] = 1;
        var a = +m[1], b = +m[2];
        var priv = a === 10 || (a === 172 && b >= 16 && b < 32) || (a === 192 && b === 168);
        if (priv && !includePrivate) { out.excluded.push([i + 1, t, "사설·특수 대역(" + (a === 10 ? "10.0.0.0/8" : a === 172 ? "172.16.0.0/12" : "192.168.0.0/16") + ")"]); return; }
        if (m[6] && +m[6] < 16) out.warnings.push((i + 1) + "번째 줄: " + t + "는 넓은 대역이라 서버에서 받는 줄이 많고, 파일마다 최대 줄 수까지만 확인합니다");
        out.entries.push(t);
      });
    });
    return out;
  }

  function iocView(text, includePrivate, selected, local) {
    var r = parse(text, includePrivate);
    var lines = r.errors.map(function (e) { return e[0]; }).filter(function (v, i, a) { return a.indexOf(v) === i; });
    var message = "", level = "";
    if (lines.length) { message = "⚠ " + lines[0] + "번째 줄" + (lines.length > 1 ? " 외 " + (lines.length - 1) + "줄" : "") + ": IP 형식 오류 (점검에서 빠짐)"; level = "error"; }
    else if (r.warnings.length) { message = "⚠ " + r.warnings[0]; level = "warn"; }
    var hint = "";
    if (!r.entries.length) {
      hint = r.excluded.length && !includePrivate ? "IP " + r.excluded.length + "개가 모두 사설·자사 대역이라 제외됨\n→ 점검하려면 '사설·자사 대역 IP도 점검'을 켜세요"
        : r.errors.length ? "점검할 IP가 없습니다. IP 형식을 확인하세요." : "침해의심 IP를 입력하세요.";
    } else if (!(selected || local)) {
      hint = !config.servers.length && !local ? "[서버 설정] 탭에서 서버를 먼저 추가하세요." : "대상 서버를 하나 이상 선택하세요.";
    }
    var issues = r.excluded.map(function (x) { return { line: String(x[0]), value: x[1], reason: x[2], kind: "excluded" }; })
      .concat(r.errors.map(function (x) { return { line: String(x[0]), value: x[1], reason: "IP 형식 오류", kind: "error" }; }))
      .concat(r.warnings.map(function (w) { return { line: "", value: w, reason: "경고", kind: "warning" }; }));
    return { ok: true, count: r.entries.length, dup: r.dup, excluded: r.excluded.length, errors: lines.length, error_lines: lines,
      message: message, message_level: level, issues: issues, hint: hint, _entries: r.entries };
  }

  // ------------------------------------------------------------ 기간
  function parseWhen(s, end) {
    s = (s || "").trim();
    var base = new Date(NOW);
    if (/^오늘/.test(s)) s = ymd(base) + s.slice(2);
    if (/^어제/.test(s)) { base.setDate(base.getDate() - 1); s = ymd(base) + s.slice(2); }
    var m = /^(?:(\d{4})[-.\/]?)?(\d{1,2})[-.\/]?(\d{1,2})(?:[ T]+(\d{1,2})(?::?(\d{2}))?)?$/.exec(s);
    if (!m) return null;
    var d = new Date(m[1] ? +m[1] : NOW.getFullYear(), +m[2] - 1, +m[3], m[4] ? +m[4] : (end ? 23 : 0), m[5] ? +m[5] : (end && !m[4] ? 59 : 0));
    return isNaN(d) ? null : d;
  }
  function periodRange(kind, a, b, local) {
    var t0 = new Date(NOW); t0.setHours(0, 0, 0, 0);
    if (kind === "today") return [t0, NOW];
    if (kind === "yesterday") { var y = new Date(t0); y.setDate(y.getDate() - 1); var ye = new Date(t0.getTime() - 60000); return [y, ye]; }
    if (/^\d+$/.test(kind)) { var s = new Date(t0); s.setDate(s.getDate() - (+kind - 1)); return [s, NOW]; }
    var st = parseWhen(a, false), en = parseWhen(b, true);
    if (!st || !en) throw new Error("날짜 형식: 2026-10-21 13:00 (시작이 끝보다 앞이어야 함)");
    if (st > en) throw new Error("시작이 끝보다 앞이어야 합니다");
    var days = Math.ceil((en - st) / 86400000);
    if (!local && days > 7) throw new Error("조회 기간은 최대 7일입니다 (지금 " + days + "일). 서버 부하를 줄이려고 막아 두었습니다. 기간을 나눠서 점검하세요.");
    return [st, en];
  }

  // ------------------------------------------------------------ 결과 (고정 예시)
  var IPS = [
    { ip: "203.0.113.45", grade: "CRITICAL", n: [6, 6, 0, 0, 0, 0, 0], verdict: "웹셸 의심 경로에 200 응답 · 명령 실행 시도 (RCE)", srv: { web01: 4, web02: 2 } },
    { ip: "198.51.100.23", grade: "HIGH", n: [4, 3, 0, 1, 1, 0, 0], verdict: "민감 파일 노출 (/.env 200)", srv: { web01: 4 } },
    { ip: "198.51.100.7", grade: "MEDIUM", n: [10, 0, 0, 8, 6, 2, 2], verdict: "SQLi 시도 · 5xx 유발 · 404 다수(경로 스캔) · 스캐너 도구(sqlmap)", srv: { web01: 5, web02: 5 } },
    { ip: "192.0.2.10", grade: "LOW", n: [620, 618, 2, 0, 0, 0, 0], verdict: "단순 접속", srv: { web02: 620 } },
    { ip: "198.51.100.200", grade: "NONE", n: [0, 0, 0, 0, 0, 0, 0], verdict: "조회 범위 내 미발견", srv: {} },
    { ip: "203.0.113.50", grade: "NONE", n: [0, 0, 0, 0, 0, 0, 0], verdict: "조회 범위 내 미발견", srv: {} }
  ];
  function logsFor(x) {
    var out = [], i, n = x.n[0];
    var urls = { "203.0.113.45": ["/upload/fileUpload.do", "/upload/files/x.jsp", "/upload/files/x.jsp?cmd=whoami"],
      "198.51.100.23": ["/.env", "/index.jsp", "/login.jsp", "/favicon.ico"],
      "198.51.100.7": ["/board/view.jsp?id=1%27%20OR%20%271", "/admin/login.jsp", "/.env", "/backup.sql", "/wp-login.php"] }[x.ip] || ["/main.do", "/img/logo.png"];
    var srvs = Object.keys(x.srv);
    for (i = 0; i < n; i++) {
      var st = x.ip === "198.51.100.7" ? [500, 404, 404, 404, 403][i % 5] : x.ip === "198.51.100.23" && i === 3 ? 404 : (x.ip === "192.0.2.10" && i < 2 ? 304 : 200);
      var srv = srvs[i % srvs.length], url = urls[i % urls.length];
      var tags = x.ip === "203.0.113.45" && i % 3 === 2 ? "명령 실행, 웹셸" : x.ip === "198.51.100.7" && i % 5 === 0 ? "SQL 인젝션" : "";
      out.push({ time: "10-" + pad(3 + (i % 5)) + " 02:" + pad(14 + (i % 40)) + ":" + pad(i % 60), server: srv,
        where: "access_20261003.log:" + (1200 + i * 7).toLocaleString("en-US"), method: i % 4 === 0 ? "POST" : "GET",
        status: String(st), size: (180 + i * 13).toLocaleString("en-US"), tags: tags, url: url,
        line: srv + " access_20261003.log:" + (1200 + i * 7) + "  " + x.ip + ' - - [03/Oct/2026:02:14:11 +0900] "GET ' + url + ' HTTP/1.1" ' + st + " 180",
        kind: "c" + String(st)[0] });
    }
    if (x.ip === "203.0.113.45") out.push({ time: "시간 모름", server: "web01", where: "error_20261003.log:88", method: "-", status: "-", size: "-",
      tags: "", url: "[E] [CLIENT(203.0.113.45)] broken line", line: "web01 error_20261003.log:88  [E] [CLIENT(203.0.113.45)] broken line", kind: "unp" });
    return out;
  }
  function makeResult(names, failedNames) {
    var servers = names.map(function (n) {
      var fail = failedNames.indexOf(n) >= 0;
      return fail ? { name: n, state: "연결 실패", detail: "연결 실패: 시간 초과 (10초)", ok: false, content: "접속 실패: 시간 초과 (10초)" }
        : n === "web01" ? { name: n, state: "부분 분석", detail: "부분 분석 · 파일 3개 · 매칭 13줄 · 해석 실패 3줄", ok: true, content: "파일 3개 · 매칭 13줄 · 해석 실패 3줄" }
          : { name: n, state: "완료", detail: "완료 · 파일 2개 · 매칭 627줄", ok: true, content: "파일 2개 · 매칭 627줄" };
    });
    return { started: "10-22 09:30", servers: servers, ai: {},
      period: "2026-10-16 00:00 ~ 2026-10-22 09:30", failed: failedNames.slice() };
  }
  function rows(server) {
    return IPS.map(function (x) {
      var n = x.n.slice();
      if (server && !(server in x.srv)) n = [0, 0, 0, 0, 0, 0, 0];
      else if (server) { var k = x.srv[server] / x.n[0]; n = n.map(function (v) { return Math.round(v * k); }); }
      return { ip: x.ip, grade: n[0] ? x.grade : "NONE", requests: n[0], c2xx: n[1], c3xx: n[2], c4xx: n[3], c404: n[4], c5xx: n[5], c500: n[6],
        verdict: n[0] ? x.verdict : "조회 범위 내 미발견", accessed: n[0] > 0, ai: !!result.ai[x.ip], matched_ips: [] };
    });
  }

  // ------------------------------------------------------------ 작업 (점검·연결 테스트·AI·메일)
  function newJob(kind, steps) {
    if (job && jobs[job].state === "running") return null;
    var id = "j" + (++seq);
    jobs[id] = { kind: kind, state: "running", started: Date.now(), prompt: null, progress: {}, value: null, error: null, cancel: false };
    job = id;
    steps(jobs[id]);
    return id;
  }
  function finishJob(j, state, value, error) { j.state = state; j.value = value || null; j.error = error || null; j.prompt = null; }

  function runCheck(j, names, retry) {
    var fails = names.filter(function (n) { return n === "M-web01-api"; });
    var prog = {}; names.forEach(function (n) { prog[n] = { pct: 0, text: "대기", state: "wait", matched: 0 }; });
    j.progress = { meta: "IP " + (ioc ? ioc._entries.length : 6) + "개 · 2026-10-16 00:00 ~ 2026-10-22 09:30 · 서버 " + names.length + "대", servers: prog };
    var t = 0;
    var timer = setInterval(function () {
      if (j.cancel) { clearInterval(timer); finishJob(j, "cancelled"); return; }
      if (j.prompt) return;   // 호스트 키 답을 기다림
      t++;
      names.forEach(function (n, i) {
        var p = prog[n];
        if (p.state === "done" || p.state === "fail") return;
        if (n === "web02" && !session.trusted.web02 && t === 2 && !j.asked) {
          j.asked = true;
          j.prompt = { id: "p" + t, server: "web02", host: "10.0.0.12", key_type: "ssh-ed25519", fingerprint: "SHA256:Zm9vYmFyMTIzNDU2Nzg5MGFiY2RlZmdoaWprbG1ub3A" };
          return;
        }
        if (n === "web02" && j.rejected) { p.pct = 100; p.state = "fail"; p.text = "실패: 처음 보는 호스트 키를 신뢰하지 않아 접속하지 않았습니다 (SHA256:Zm9v…)"; return; }
        if (fails.indexOf(n) >= 0 && t >= 3) { p.pct = 100; p.state = "fail"; p.text = "실패: 접속 실패: 시간 초과 (10초)"; return; }
        if (fails.indexOf(n) >= 0) { p.state = "run"; p.text = "접속 중"; return; }
        var step = t - i;
        if (step <= 0) return;
        if (step >= 6) { p.pct = 100; p.state = "done"; p.text = n === "web01" ? "부분 분석 · 파일 3개 · 매칭 13줄 · 해석 실패 3줄" : "완료 · 파일 2개 · 매칭 627줄"; p.matched = n === "web01" ? 13 : 627; return; }
        p.state = "run"; p.pct = Math.min(99, step * 18); p.text = "access_2026100" + step + ".log (" + step + "/5)"; p.matched = step * (n === "web01" ? 2 : 100);
      });
      var all = names.every(function (n) { return prog[n].state === "done" || prog[n].state === "fail"; });
      if (!all) return;
      clearInterval(timer);
      var failedNames = names.filter(function (n) { return prog[n].state === "fail"; });
      if (retry && result) {
        result.servers = result.servers.map(function (s) {
          return names.indexOf(s.name) < 0 ? s : makeResult([s.name], failedNames).servers[0];
        });
        result.failed = result.servers.filter(function (s) { return !s.ok; }).map(function (s) { return s.name; });
      } else {
        result = makeResult(names, failedNames);
      }
      unsaved = true;
      HISTORY.unshift({ id: 20 + seq, started: "2026-10-22 09:30", ip_text: String(ioc ? ioc._entries.length : 6), result_text: "발견 4 · 위험 2" + (failedNames.length ? " · 미확인 " + failedNames.length : ""), review: "검토 전" });
      finishJob(j, "done", { ip_count: 6, duration: "0:00:0" + t, accessed: 4, with_404: 2, with_500: 1, danger: 2,
        failed: result.failed.map(function (n) { return { name: n, reason: "접속 실패: 시간 초과 (10초)" }; }), parse_lines: 3, parse_in_result: 1 });
    }, 500);
  }

  function totals(p) {
    var list = Object.keys(p.servers || {}).map(function (n) { var s = p.servers[n]; return { name: n, pct: s.pct, text: s.text, state: s.state }; });
    var vals = list.map(function (s) { return s.state === "done" || s.state === "fail" ? 100 : s.pct; });
    var total = Math.floor(vals.reduce(function (a, b) { return a + b; }, 0) / Math.max(1, vals.length));
    return { list: list, total: total };
  }

  // ------------------------------------------------------------ 이력
  var HISTORY = EMPTY ? [] : [
    { id: 12, started: "2026-11-25 14:20", ip_text: "3", result_text: "발견 2 · 위험 1", review: "조치 필요" },
    { id: 11, started: "2026-11-24 10:05", ip_text: "12", result_text: "발견 0 · 미확인 1", review: "검토 전" },
    { id: 10, started: "2026-11-20 16:40", ip_text: "5", result_text: "발견 1", review: "검토 전" },
    { id: 9, started: "2026-11-18 09:12", ip_text: "2", result_text: "발견 0", review: "확인 완료" }
  ];
  var MEMOS = { 12: "방화벽 차단 요청함 (11/25)" };

  function historyDetail(id) {
    var r = HISTORY.filter(function (h) { return h.id === +id; })[0];
    if (!r) return null;
    var ips = r.id === 12 ? ["203.0.113.7", "198.51.100.7", "192.0.2.55"] : ["203.0.113.45", "198.51.100.7"];
    return { ok: true, id: r.id, title: "IP " + r.ip_text + "개 점검", review: r.review,
      sub: r.started + ":00 · 실행자 me · 프로그램 v0.1.0",
      rows: [["조사 기간", "2026-11-19 00:00 ~ 2026-11-25 14:20"], ["조회 IP", ips.join(", ")],
        ["결과 요약", "로그 발견 2개 · 조회 범위 내 미발견 1개 · 404 있음 1 · 500 있음 0 · 위험 1"],
        ["분석 범위", "서버 2/3 · 로그 파일 5개(2.1MB) · 서버에서 의심 IP 줄만 걸러 분석 · 해석 실패 0줄 · M-web01-api 미확인"],
        ["분석 버전", "규칙 2026.10.26"]],
      chips: { summary: "", servers: [{ name: "web01", state: "완료" }, { name: "web02", state: "완료" }, { name: "M-web01-api", state: "연결 실패" }] },
      evidence: [
        { grade: "CRITICAL", ip: ips[0], requests: 3, c404_500: "0 / 0", verdict: "웹셸 의심 경로에 200 응답", server: "web01", where: "access_20261125.log:771 외 2",
          line: ips[0] + ": 웹셸 의심 경로에 200 응답  ·  원본 위치: web01 access_20261125.log:771, web01 access_20261125.log:775, web01 access_20261125.log:790" },
        { grade: "MEDIUM", ip: ips[1], requests: 5, c404_500: "3 / 0", verdict: "404 다수(경로 스캔)", server: "web02", where: "access_20261124.log:12 외 4",
          line: ips[1] + ": 404 다수(경로 스캔)  ·  원본 위치: web02 access_20261124.log:12" },
        { grade: "-", ip: ips[2] || "192.0.2.55", requests: 0, c404_500: "0 / 0", verdict: "조회 범위 내 미발견", server: "", where: "", line: (ips[2] || "192.0.2.55") + ": 조회 범위 내 미발견" }],
      reviewed_at: r.review !== "검토 전" ? "마지막 검토 2026-11-25 15:02" : "", memo: MEMOS[r.id] || "", iocs: ips,
      review_states: ["검토 전", "확인 완료", "조치 필요"] };
  }

  // ------------------------------------------------------------ API
  var api = {
    get_state: function () {
      var shown = clone(config);
      shown.ai.key_saved = !!config.ai.key_saved; shown.email.token_saved = !!config.email.token_saved;
      return reply({ ok: true, version: "0.1.0", config: shown,
        servers: config.servers.map(function (s) { return { name: s.name, host: s.host, port: s.port, user: eff(s).user, auth: eff(s).auth }; }),
        has_ai_key: !!(session.aiKey || config.ai.key_saved), has_mail_token: !!(session.mailToken || config.email.token_saved),
        rules: { count: 54, version: "2026.10.26" }, busy: job && jobs[job].state === "running" ? jobs[job].kind : null,
        has_result: !!result, unsaved: unsaved, data_dir: "C:\\Users\\me\\AppData\\Roaming\\security-cats\\cats\\detective" });
    },
    parse_iocs: function (text, inc, selected, local) { ioc = iocView(text, inc, selected, local); return reply(ioc); },
    read_ioc_file: function () { return reply({ ok: true, text: "# 보안팀 전달 (예시)\n203.0.113.45\n198.51.100[.]7\n198.51.100.23\n192.0.2.10\n198.51.100.200\n203.0.113.50\n" }); },
    period: function (kind, a, b, local) {
      try {
        var r = periodRange(kind, a, b, local);
        var label = kind === "today" ? ymd(r[0]) + " 00:00 ~ 지금" : kind === "yesterday" ? ymd(r[0]) + " 00:00 ~ 23:59"
          : kind === "custom" ? ymd(r[0]) + " " + hm(r[0]) + " ~ " + ymd(r[1]) + " " + hm(r[1]) : ymd(r[0]) + " ~ " + ymd(r[1]);
        return reply({ ok: true, label: label, start: ymd(r[0]) + " " + hm(r[0]), end: ymd(r[1]) + " " + hm(r[1]) });
      } catch (e) { return reply({ ok: false, error: e.message }); }
    },
    custom_prefill: function (prev) {
      if (!prev || prev === "custom") return reply({ ok: true, start_text: null, end_text: null });
      var r = periodRange(prev, "", "", false);
      return reply({ ok: true, start_text: ymd(r[0]) + " 00:00", end_text: ymd(r[1]) + " 23:59" });
    },
    tidy_when: function (text, end) { var d = parseWhen(text, end); return reply({ ok: true, text: d ? ymd(d) + " " + hm(d) : text }); },
    local_folder: function () { return reply({ ok: true, path: "D:\\받은로그\\2026-10", sources: ["web-a", "web-b"] }); },
    missing_passwords: function (names, draft) {
      var cfg = draft || config, seen = {}, items = [];
      (names || []).forEach(function (n) {
        var s = (cfg.servers || []).filter(function (x) { return x.name === n; })[0];
        if (!s) return;
        var user = s.user || cfg.ssh.user, k = user + "@" + s.host + ":" + (s.port || 22);
        if ((s.auth || cfg.ssh.auth) === "key" || session.passwords[k] || seen[k]) return;
        seen[k] = 1; items.push({ key: k, label: n + " · 계정 " + (user || "(없음)") });
      });
      return reply({ ok: true, items: items });
    },
    set_passwords: function (values) {
      var keys = Object.keys(values || {});
      if (keys.some(function (k) { return !values[k]; })) return reply({ ok: false, error: "비밀번호를 입력하세요." });
      if (keys.some(function (k) { return /[^\x00-\x7f]/.test(values[k]); })) return reply({ ok: false, error: ASCII });
      var same = keys.filter(function (k) { return session.failed[k] === values[k]; });
      if (same.length) return reply({ ok: false, error: "방금 인증에 실패한 비밀번호와 같습니다.\n여러 번 틀리면 계정이 잠기므로 같은 비밀번호로는 다시 접속하지 않습니다.\n\n" + same.join("\n") });
      keys.forEach(function (k) { session.passwords[k] = values[k]; });
      return reply({ ok: true });
    },
    start_check: function (form) {
      if (job && jobs[job].state === "running") return reply({ ok: false, error: "진행 중인 작업이 끝나면 할 수 있습니다." });
      var names;
      if (form.retry) { names = form.retry; }
      else {
        if (!ioc || !ioc._entries.length) return reply({ ok: false, error: "점검할 IP가 없습니다." });
        try { periodRange(form.period, form.start_text, form.end_text, !!form.local_folder); } catch (e) { return reply({ ok: false, error: e.message }); }
        names = form.local_folder ? ["web-a", "web-b"] : form.servers;
      }
      var id = newJob("check", function (j) { runCheck(j, names, !!form.retry); });
      return reply({ ok: true, job: id });
    },
    get_job: function (id) {
      var j = jobs[id];
      if (!j) return reply({ ok: false, error: "작업을 찾을 수 없습니다." });
      var el = Math.floor((Date.now() - j.started) / 1000), prog = j.progress;
      if (j.kind === "check" && prog.servers) {
        var t = totals(prog);
        prog = { meta: prog.meta, total_pct: t.total, remaining_sec: t.total > 3 && t.total < 100 ? Math.round(el * (100 - t.total) / t.total) : null,
          servers: t.list, matched_lines: t.list.reduce(function (a, s) { return a + (prog.servers[s.name].matched || 0); }, 0) };
      }
      return reply({ ok: true, kind: j.kind, state: j.state, elapsed_sec: el, prompt: j.prompt, progress: prog, value: j.value, error: j.error });
    },
    answer_hostkey: function (id, pid, trust) {
      var j = jobs[id];
      if (!j || !j.prompt) return reply({ ok: false, error: "확인할 호스트 키가 없습니다." });
      if (trust) session.trusted.web02 = true; else j.rejected = true;
      j.prompt = null;
      return reply({ ok: true });
    },
    cancel_job: function (id) { if (jobs[id]) { jobs[id].cancel = true; jobs[id].prompt = null; } return reply({ ok: true }); },

    // 결과·보고서
    get_result: function (server) {
      if (!result) return reply({ ok: false, error: "점검 결과가 없습니다." });
      var rr = rows(server);
      return reply({ ok: true, header: result.started + " 점검 · " + result.period + " · 규칙 2026.10.26",
        cards: { iocs: 6, accessed: 4, with_404: 2, with_500: 1, danger: 2 }, servers: result.servers,
        parse_banner: result.servers.some(function (s) { return s.name === "web01" && s.ok; })
          ? "⚠ 해석 실패 3줄: 로그 형식과 맞지 않는 줄 · 의심 IP가 든 1줄은 결과에 '해석 실패'로 넣었습니다 (원문 확인 필요)" : "",
        coverage: "서버 " + result.servers.filter(function (s) { return s.ok; }).length + "/" + result.servers.length +
          " · 로그 파일 5개(2.1MB) · 서버에서 의심 IP 줄만 걸러 분석 · 해석 실패 3줄" + (result.failed.length ? " · " + result.failed.join(", ") + " 미확인" : ""),
        rows: rr, server_names: result.servers.map(function (s) { return s.name; }), first_ip: "203.0.113.45", unsaved: unsaved,
        ai_enabled: config.ai.enabled, email_enabled: config.email.enabled });
    },
    get_ip: function (ip, server, status) {
      var x = IPS.filter(function (i) { return i.ip === ip; })[0];
      if (!x) return reply({ ok: false, error: "그 IP는 이번 점검에 없습니다." });
      var row = rows(server).filter(function (r) { return r.ip === ip; })[0];
      var head = { ip: ip, grade: row.grade, accessed: row.accessed,
        servers_text: Object.keys(x.srv).map(function (k) { return k + " " + x.srv[k] + "건"; }).slice(0, 2).join(", "),
        seen_text: row.accessed ? "관찰 10-03 02:14:11 ~ 10-07 03:10:11" : "", found_text: "" };
      if (!row.accessed) return reply({ ok: true, head: head, verdict: "확인 근거: " + row.verdict, accessed: false,
        note: "조회 범위 내 미발견. 분석하지 못한 서버·구간은 위 '분석 범위'를 확인하세요.", status_counts: {}, logs: [], more: 0, more_text: "", ai: false });
      var all = logsFor(x).filter(function (l) { return !server || l.server === server; });
      var counts = { all: all.length, "404": 0, "500": 0, atk: 0, unp: 0, "2": 0, "3": 0, "4": 0, "5": 0 };
      all.forEach(function (l) {
        if (l.kind === "unp") counts.unp++; else counts[l.status[0]]++;
        if (l.status === "404") counts["404"]++; if (l.status === "500") counts["500"]++; if (l.tags) counts.atk++;
      });
      var f = all.filter(function (l) {
        return !status || status === "all" || (status === "unp" ? l.kind === "unp" : status === "atk" ? !!l.tags
          : status.length === 3 ? l.status === status : l.kind !== "unp" && l.status[0] === status);
      });
      var more = Math.max(0, f.length - 500);
      return reply({ ok: true, head: head, verdict: "확인 근거: " + row.verdict, accessed: true, note: "", status_counts: counts,
        logs: f.slice(0, 500), more: more, more_text: more ? more + "줄 더 있음 (전체는 보고서)" : "", ai: !!result.ai[ip] });
    },
    parse_errors: function () {
      return reply({ ok: true, title: "읽지 못한 줄", heading: "해석 실패: 로그 형식과 맞지 않는 줄", subtitle: "모두 3줄. 빨간 줄은 의심 IP가 든 줄입니다.",
        note: "로그 형식과 맞지 않아 읽지 못한 줄입니다. 의심 IP가 든 줄이면 결과에서 빠진 기록일 수 있습니다.\n형식을 맞추려면 [원문 복사] 후 [서버 설정] > 그 서버 > [형식 편집]의 샘플 칸에 붙여넣고 [자동 확인]·[시험]을 누르세요. 스택트레이스나 잘린 줄처럼 원래 IP 기록이 아닌 줄이면 무시해도 됩니다.",
        rows: [{ server: "web01", where: "error_20261003.log:88", raw: "[E] [CLIENT(203.0.113.45)] broken line", red: true },
          { server: "web01", where: "error_20261003.log:91", raw: "    at com.foo.Bar.run(Bar.java:42)", red: false },
          { server: "web01", where: "error_20261003.log:92", raw: "    at java.lang.Thread.run(Thread.java:750)", red: false }],
        copy_text: "[E] [CLIENT(203.0.113.45)] broken line\n    at com.foo.Bar.run(Bar.java:42)\n    at java.lang.Thread.run(Thread.java:750)" });
    },
    copy_logs: function (ip, server, status) {
      if (!ip) return reply({ ok: false, error: "먼저 IP를 고르세요." });
      return api.get_ip(ip, server, status).then(function (r) {
        return { ok: true, count: r.logs.length, text: r.logs.map(function (l) { return [ip, "2026-" + l.time, l.server, l.method, l.url, l.status, l.size, l.where].join("\t"); }).join("\n") };
      });
    },
    reply_text: function () { return reply({ ok: true, text: "[점검 결과] 침해의심 IP 6개 중 4개가 서버 로그에서 확인되었습니다.\n- 203.0.113.45 (CRITICAL) ...\n" }); },
    pick_report_path: function () { return reply({ ok: true, path: "C:\\Users\\me\\Documents\\IPtrace_점검결과_20261022_0930.html" }); },
    save_report: function (path) {
      if (job && jobs[job].state === "running") return reply({ ok: false, error: "AI 분석이 끝나면 저장할 수 있습니다." });
      unsaved = false;
      return reply({ ok: true, kind: /xlsx$/.test(path) ? "xlsx" : "html", path: path, shown: path, note: "" });
    },
    open_path: function () { return reply({ ok: true }); },
    start_connection_test: function (names, draft, passwords) {
      if (!names || !names.length) return reply({ ok: false, error: "연결 테스트할 서버를 고르세요 (로컬 폴더 모드에서는 필요 없습니다)." });
      var cfg = draft || config, bad = names.filter(function (n) { var s = (cfg.servers || []).filter(function (x) { return x.name === n; })[0]; return !s || !s.host || !(s.user || cfg.ssh.user); });
      if (bad.length) return reply({ ok: false, error: "SSH 주소와 계정을 먼저 입력하세요." });
      var id = newJob("connection_test", function (j) {
        setTimeout(function () {
          finishJob(j, "done", names.map(function (n) {
            var s = (cfg.servers || []).filter(function (x) { return x.name === n; })[0];
            if (n === "M-web01-api") return { name: n, host: s.host, ok: false, text: "✖ 접속 실패: 시간 초과 (10초)", auth_failed: false, paths: [] };
            return { name: n, host: s.host, ok: true, auth_failed: false,
              text: "✔ 접속   ✔ 로그 폴더   ✔ 파일 4개" + (n === "web02" ? "   ✖ 형식 안 맞는 경로 1개" : ""),
              paths: (s.logs || []).map(function (l) {
                var good = n !== "web02";
                return { path: l.path, short: l.path.length > 42 ? "…" + l.path.slice(-41) : l.path, good: good,
                  line: "파일 4개  " + (good ? "✔ " : "✖ ") + l.format + " " + (good ? "5/5" : "0/5") + "줄 일치",
                  recommend: good ? null : { name: "webtob_combined+xff", pattern: config.log_formats.webtob_combined + ' "%{X-Forwarded-For}i"', matched: 5, total: 5 } };
              }) };
          }));
        }, 900);
      });
      return reply({ ok: true, job: id });
    },

    // AI·메일
    ai_prepare: function (ip, force) {
      if (result.ai[ip] && !force) return api.ai_note(ip).then(function (n) { return { ok: true, note: n, need_key: false, confirm: null }; });
      var host = "ai.foo.bar";
      return reply({ ok: true, note: null, need_key: !session.aiKey && !config.ai.key_saved, key_label: "AI API 키 · https://ai.foo.bar/v1/chat/completions",
        confirm: session.aiHosts[host] ? null : { host: host, lines: 6, groups: 3, masked: true,
          text: ip + "의 로그 6줄(같은 요청은 묶어 3줄)과 규칙 판정을 AI 서버로 보냅니다.\n\n주소: " + host + "\n민감값 가림: 켜짐\n\n보낼까요? (이번 실행 동안 이 주소는 다시 묻지 않습니다)" },
        timeout: config.ai.timeout });
    },
    set_ai_key: function (k) { if (/[^\x00-\x7f]/.test(k)) return reply({ ok: false, error: ASCII }); session.aiKey = k; return reply({ ok: true }); },
    confirm_ai_host: function (h) { session.aiHosts[h] = 1; return reply({ ok: true }); },
    ai_note: function (ip) {
      var n = result.ai[ip];
      if (!n) return reply({ ok: false, error: "AI 분석을 아직 받지 않았습니다." });
      var g = IPS.filter(function (x) { return x.ip === ip; })[0].grade;
      return reply({ ok: true, title: "AI 분석 · " + ip, grade: g, answer: n,
        sub: "참고용 분석입니다. 위험도는 규칙 판정(" + g + ")을 따르세요.  ·  모델 gw-model  ·  6/6줄 보냄  ·  민감값 가림  ·  3초  ·  10-22 09:31",
        prompt: "[시스템] 당신은 기업 보안관제 분석가입니다…\n[사용자] IP " + ip + "\n10-03 02:14:11 POST /upload/fileUpload.do 200\n…" });
    },
    ai_pending: function (mode) {
      var m = mode === "mail" ? { act: "보내기", title: "이메일 보내기", before: "보내기 전에", obj: "첨부 보고서", next: "끝나면 이메일 보내기 창을 엽니다", none: "보내지 않았습니다", sub: "다 받으면 이메일 보내기 창을 엽니다.", go: "이메일 보내기 창을 엽니다" }
        : { act: "저장", title: "보고서 저장", before: "저장하기 전에", obj: "보고서", next: "끝나면 저장합니다", none: "저장하지 않았습니다", sub: "", go: "저장합니다" };
      var todo = config.ai.enabled ? IPS.filter(function (x) { return x.n[0] && !result.ai[x.ip]; }).map(function (x) { return x.ip; }) : [];
      var done = Object.keys(result.ai).length;
      return reply({ ok: true, count: todo.length, preview: todo.slice(0, 5), ips: todo, analyzed: done, host: "ai.foo.bar", max_lines: 60, masked: true, mode: m, timeout: 120,
        message: todo.length ? "AI 분석을 아직 하지 않은 IP가 " + todo.length + "개 있습니다.\n" + todo.join(", ") + "\n\n" + m.before + " AI로 분석해서 " + m.obj + "에 넣을까요?" +
          (done ? " (이미 분석한 " + done + "개는 받은 결과를 그대로 넣습니다)" : "") + "\n\n주소: ai.foo.bar\n보내는 로그: IP마다 최대 60줄 · 민감값 가림 켜짐\n\n[예] 분석한 뒤 " + m.act + "    [아니요] AI 분석 없이 " + m.act + "    [취소] " + m.act + " 안 함" : "" });
    },
    start_ai: function (ips, mode) {
      var m = mode === "mail" ? { act: "보내기", none: "보내지 않았습니다", go: "이메일 보내기 창을 엽니다" } : { act: "저장", none: "저장하지 않았습니다", go: "저장합니다" };
      var id = newJob("ai", function (j) {
        var i = 0, got = [];
        var timer = setInterval(function () {
          if (j.cancel || i >= ips.length) {
            clearInterval(timer);
            var missed = ips.filter(function (x) { return got.indexOf(x) < 0; });
            finishJob(j, "done", { received: got.length, total: ips.length, got: got, missed: missed, failed: [], stopped: j.cancel, timeout_hint: false,
              kind: missed.length && j.cancel ? "stopped" : "", none_text: m.none + ". 받은 AI 분석은 남아 있습니다.",
              message: missed.length && j.cancel ? "AI 분석을 중지했습니다. " + ips.length + "개 중 " + got.length + "개를 받았습니다. 받지 못한 " + missed.length + "개 IP는 AI 내용 없이 " + m.go + "." : "" });
            return;
          }
          var ip = ips[i++];
          j.progress = { index: i, total: ips.length, ip: ip };
          result.ai[ip] = "■ 판단: 공격 성공 가능성이 높습니다.\n■ 근거: 업로드 경로의 .jsp 에 cmd 파라미터로 200 응답.\n■ 권고: 해당 파일 확인·격리, 접근 차단.";
          got.push(ip);
        }, 1200);
      });
      if (!id) return reply({ ok: false, error: "진행 중인 작업이 끝나면 할 수 있습니다." });
      return reply({ ok: true, job: id });
    },
    test_ai: function (draft, key) {
      var id = newJob("ai_test", function (j) { setTimeout(function () { finishJob(j, "done", { ok: true, line: "연결 성공 (0.8초) · 주소 https://ai.foo.bar/v1/chat/completions · 답: OK" }); }, 700); });
      return reply({ ok: true, job: id });
    },
    email_draft: function () {
      var pending = config.ai.enabled ? IPS.filter(function (x) { return x.n[0] && !result.ai[x.ip]; }).length : 0;
      return reply({ ok: true, to: config.email.to, cc: config.email.cc, title: "[IPtrace] 침해의심 IP 점검 결과 [2026-10-22, 점검 6개 · 로그 발견 4개]",
        memo: "정보보안팀에서 전달받은 침해의심 IP의 서버 접속 기록을 확인한 결과를 공유드립니다.",
        attach_name: "[IPtrace]점검결과_20261022_0930.html", attach_size: "148KB", attach_error: "", pending_ai: pending,
        note: pending ? "AI 분석을 받지 않은 IP " + pending + "개는 AI 내용 없이 첨부됩니다." : "" });
    },
    email_preview: function (memo, name, attach) {
      return reply({ ok: true, text: memo + "\n\n■ 점검 요약\n- 점검 IP 6개 · 로그 발견 4개 · 위험 2개\n\n■ 로그가 발견된 IP\n- 203.0.113.45 CRITICAL ...\n" + (attach ? "\n첨부: " + name : "") });
    },
    need_mail_token: function () { return reply({ ok: true, need: !session.mailToken && !config.email.token_saved }); },
    set_mail_token: function (t) { if (/[^\x00-\x7f]/.test(t)) return reply({ ok: false, error: ASCII }); session.mailToken = t; return reply({ ok: true }); },
    send_email: function (form) {
      if (!(form.to || "").trim()) return reply({ ok: false, error: "받는 사람을 넣으세요." });
      if (!(form.title || "").trim()) return reply({ ok: false, error: "제목을 넣으세요." });
      var to = form.to.split(/[,;]/).filter(function (x) { return x.trim(); });
      var id = newJob("mail", function (j) { setTimeout(function () {
        finishJob(j, "done", { n_to: to.length, n_cc: 0, attached: !!form.attach, status: "O", tr_no: "TR20261022093100", ord_no: "IPT20261022093100A1",
          toast: "이메일을 보냈습니다 (받는 사람 " + to.length + "명" + (form.attach ? ", 보고서 첨부" : "") + ").",
          info: "이메일을 보냈습니다.\n\n받는 사람: " + to.join(", ") + "\n첨부: " + (form.attach ? form.attach_name : "없음") + "\n처리 상태: O · 거래번호: TR20261022093100 · 주문번호: IPT20261022093100A1" });
      }, 900); });
      return reply({ ok: true, job: id });
    },
    send_test_mail: function (draft, sender, to, token) {
      var miss = [["발신자", sender], ["받는 사람", to]].filter(function (x) { return !(x[1] || "").trim(); }).map(function (x) { return x[0]; });
      if (miss.length) return reply({ ok: false, error: miss.join(", ") + "을(를) 넣으세요." });
      var id = newJob("mail_test", function (j) { setTimeout(function () { finishJob(j, "done", { ok: true, line: "보냈습니다 (0.6초, 받는 사람 1명) · 처리 상태 O · 거래번호 TR1. 받은편지함을 확인하세요." }); }, 700); });
      return reply({ ok: true, job: id });
    },

    // 이력·가져오기
    list_history: function (qq) {
      qq = (qq || "").trim();
      var list = qq ? HISTORY.filter(function (h) { return h.id === 12 || h.id === 10; }) : HISTORY;
      return reply({ ok: true, rows: list, info: qq ? qq + ": 점검 대상 2회 (최초 2026-11-20) · 로그 발견 1회: 2026-11-25" : "점검 " + list.length + "건 (최근 순)" });
    },
    get_history: function (id) { var d = historyDetail(id); return reply(d || { ok: false, error: "점검 이력을 찾을 수 없습니다." }); },
    save_review: function (id, review, memo) {
      HISTORY.forEach(function (h) { if (h.id === +id) h.review = review; });
      MEMOS[id] = memo;
      return reply({ ok: true, message: "검토 내용을 저장했습니다." });
    },
    delete_history: function (id) { HISTORY = HISTORY.filter(function (h) { return h.id !== +id; }); return reply({ ok: true }); },
    import_iptrace: function () {
      if (config.servers.length || HISTORY.length) return reply({ ok: false, error: "탐정냥에 이미 서버나 점검 이력이 있어서 가져오지 않았어요" });
      config.servers = [server("web01", "10.0.0.11", "me"), server("web02", "10.0.0.12", "")];
      HISTORY = [{ id: 3, started: "2026-10-30 11:00", ip_text: "4", result_text: "발견 1", review: "확인 완료" }];
      return reply({ ok: true, copied: ["config/config.json", "config/known_hosts", "data/history.db"], replaced_rules: false,
        secrets_note: "AI 키·메일 토큰은 이 PC 에서 풀 수 없어요. 설정에서 다시 입력해 주세요." });
    },

    // 설정
    save_config: function (draft, secrets) {
      var errs = [];
      var names = {};
      (draft.servers || []).forEach(function (s, i) {
        var label = s.name || ("서버 " + (i + 1));
        if (!s.name) errs.push(label + ": 이름이 비어 있습니다");
        else if (names[s.name]) errs.push(label + ": 이름이 중복됩니다");
        names[s.name] = 1;
        if (!s.host) errs.push(label + ": SSH 주소가 비어 있습니다");
        if (!/^\d+$/.test(String(s.port)) || +s.port < 1 || +s.port > 65535) errs.push(label + ": 포트는 1~65535 사이 숫자여야 합니다");
        var logs = (s.logs || []).filter(function (l) { return (l.path || "").trim(); });
        if (!logs.length) errs.push(label + ": 로그 경로가 비어 있습니다");
        logs.forEach(function (l) { if (l.path[0] !== "/") errs.push(label + ": 로그 경로 '" + l.path + "'는 /로 시작하는 절대 경로여야 합니다"); });
      });
      if (!/^\d+$/.test(String(draft.ssh.workers)) || +draft.ssh.workers < 1) errs.push("ssh.workers: 동시 점검 서버 수는 1 이상의 숫자여야 합니다");
      if (draft.email.enabled && !(draft.email.to || "").trim()) errs.push("이메일: 기본 받는 사람을 넣으세요 (여러 명은 , 또는 ; 로 구분)");
      if (draft.ai.enabled && draft.ai.api === "anthropic" && !(draft.ai.model || "").trim()) errs.push("AI 분석: Anthropic 방식은 모델 이름이 꼭 있어야 합니다.");
      if (draft.ai.enabled && !/^https?:\/\//.test(draft.ai.url || "")) errs.push("AI 분석: 주소는 http:// 또는 https:// 로 시작해야 합니다");
      if (errs.length) return reply({ ok: false, error: "저장하지 못했습니다.", errors: errs.slice(0, 10) });
      var keep = { ai: config.ai.key_saved, em: config.email.token_saved };
      config = clone(draft);
      (config.servers || []).forEach(function (s) {
        s.port = +s.port;
        s.logs = (s.logs || []).filter(function (l) { return (l.path || "").trim(); });
        s.log_paths = s.logs.map(function (l) { return l.path; }); s.format = s.logs.length ? s.logs[0].format : s.format;
      });
      config.ai.key_saved = secrets && "ai_save" in secrets ? (secrets.ai_save ? (secrets.ai_key || keep.ai || "") && "enc" : "") : (draft.ai.key_saved ? keep.ai : "");
      config.email.token_saved = secrets && "mail_save" in secrets ? (secrets.mail_save ? (secrets.mail_token || keep.em || "") && "enc" : "") : (draft.email.token_saved ? keep.em : "");
      if (secrets && secrets.ai_key) session.aiKey = secrets.ai_key;
      if (secrets && secrets.mail_token) session.mailToken = secrets.mail_token;
      Object.keys((secrets && secrets.passwords) || {}).forEach(function (n) {
        var s = byName(n); if (s && secrets.passwords[n]) session.passwords[pkey(s)] = secrets.passwords[n];
      });
      return reply({ ok: true, message: "저장했습니다. [로그 점검] 탭에서 서버를 고를 수 있습니다." });
    },
    new_server: function (draft, after) {
      var list = draft.servers || [], names = {};
      list.forEach(function (s) { names[s.name] = 1; });
      var idx = -1; list.forEach(function (s, i) { if (s.name === after) idx = i; });
      if (!after || idx < 0) {
        var n = list.length + 1, name;
        for (var i = n; i < n + 100; i++) { name = "web" + pad(i); if (!names[name]) break; }
        return reply({ ok: true, server: server(name, "", ""), index: list.length, message: "" });
      }
      var base = list[idx].name.replace(/-\d+$/, "") || list[idx].name, nm;
      for (var k = 2; k < 1000; k++) { nm = base + "-" + k; if (!names[nm]) break; }
      var s = clone(list[idx]); s.name = nm; s.user = "";
      return reply({ ok: true, server: s, index: idx + 1, message: "'" + nm + "'을 추가했습니다. 필요하면 이름을 바꾸고, 계정·로그 경로를 입력한 뒤 [저장]하세요." });
    },
    signature_info: function (path) {
      if (!/\.json$/.test(path || "")) return reply({ ok: true, error: "시그니처 파일을 읽을 수 없습니다: [Errno 2] No such file or directory: '" + path + "'" });
      return reply({ ok: true, count: 54, version: "2026.10.26", text: "● 규칙 54개 사용 중 · 버전 2026.10.26" });
    },
    format_help: function () {
      return reply({ ok: true, help: [
        { token: "%h  %a", text: "IP (둘 중 하나는 꼭 필요)" }, { token: "%t", text: "[21/Oct/2026:13:00:00 +0900] 모양의 시간" },
        { token: "%{...}t", text: "시간 모양 직접 지정  예) %{%Y-%m-%d %H:%M:%S}t   %{%Y-%m-%d %H:%M:%S,%f}t" },
        { token: "%r", text: '요청 줄  "GET /a.jsp?x=1 HTTP/1.1"' }, { token: "%m %U %q %H", text: "메서드·경로·쿼리·프로토콜 (요청 줄이 나뉘어 있을 때)" },
        { token: "%s  %b", text: "응답 코드·크기" }, { token: "%{이름}i", text: "요청 헤더 값  예) %{User-Agent}i  %{X-Forwarded-For}i" },
        { token: "%*", text: "아무 글자 (메시지처럼 줄마다 다른 부분)" }, { token: "그 밖의 %x", text: "공백 없는 값 하나 (읽고 버림)" }],
        examples: [
          { name: "access_combined", label: "웹·WAS 접근 로그 (WebtoB·Apache·Tomcat·JEUS)", pattern: '%h %l %u %t "%r" %s %b "%{Referer}i" "%{User-Agent}i"' },
          { name: "was_log", label: "WAS 로그: 2026-10-21 13:00:00,123 INFO [..] 1.2.3.4 GET /a.jsp 200", pattern: "%{%Y-%m-%d %H:%M:%S,%f}t %* %h %m %U %s%*" },
          { name: "app_log", label: "업무 로그: [2026-10-21 13:00:00] [INFO] login ok user=kim ip=1.2.3.4", pattern: "[%{%Y-%m-%d %H:%M:%S}t] %* ip=%h%*" },
          { name: "webtob_error", label: "WebtoB 에러 로그: [2026-10-23T02:22:37] [CLIENT(1.2.3.4)] [E] [ERR-00045] ... GET /a HTTP/1.1", pattern: "[%{%Y-%m-%dT%H:%M:%S}t] [CLIENT(%h)] %*" }] });
    },
    try_format: function (pattern, sample) {
      if (!/%[ha]/.test(pattern || "")) return reply({ ok: true, line: "형식 오류: IP 칸(%h 또는 %a)이 없습니다", level: "fail" });
      var lines = (sample || "").split("\n").filter(function (x) { return x.trim(); });
      if (!lines.length) return reply({ ok: true, line: "샘플 줄을 넣으세요.", level: "warn" });
      var ok = lines.filter(function (l) { return /^\d+\.\d+\.\d+\.\d+ /.test(l) || /CLIENT\(/.test(l); });
      if (!ok.length) return reply({ ok: true, line: "✖ 이 형식으로 샘플 줄을 읽지 못했습니다 (0/" + lines.length + "줄).", level: "fail" });
      return reply({ ok: true, line: (ok.length === lines.length ? "✔ " : "△ ") + ok.length + "/" + lines.length + "줄 일치 · 예: IP=" + ok[0].split(" ")[0] + "  시간=2026-10-03 02:14:11  GET /upload/fileUpload.do  응답=200  크기=180",
        level: ok.length === lines.length ? "ok" : "warn" });
    },
    auto_format: function (sample, formats) {
      var lines = (sample || "").split("\n").filter(function (x) { return x.trim(); });
      if (!lines.length) return reply({ ok: false, error: "샘플 줄을 넣으세요." });
      if (!/^\d+\.\d+\.\d+\.\d+ /.test(lines[0])) return reply({ ok: false, error: "✖ 맞는 기본 형식이 없습니다. [예시 넣기]에서 비슷한 형식을 고른 뒤 고쳐 보세요." });
      return api.try_format(config.log_formats.webtob_combined, sample).then(function (t) {
        return { ok: true, name: "webtob_combined", pattern: config.log_formats.webtob_combined, is_new: !(formats || {}).webtob_combined, line: t.line, level: t.level };
      });
    },
    pick_folder: function () { return reply({ ok: true, path: "D:\\out" }); },
    pick_key_file: function () { return reply({ ok: true, path: "C:\\Users\\me\\.ssh\\id_ed25519" }); },
    pick_signature_file: function () { return reply({ ok: true, path: "C:\\rules\\signatures.json" }); }
  };

  // 보안냥이 본체 목 API(js/mock-api.js)가 만든 다리에 탐정냥 API 를 붙인다 (pywebview.api.detective.*).
  root.pywebview = root.pywebview || { api: {} };
  root.pywebview.api.detective = api;
})(window);
