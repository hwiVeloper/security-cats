/* 탐정냥 화면 공용 도구. 전역 DetUI.
 * 대화상자·알림은 탐정냥 컨테이너(div.detective)에 붙인다. 탐정냥 화면이 숨어 있을 때 뜨면
 * SecCats.attention 으로 레일에 표시하고 알린다 (본체 약속).
 * 화면 문자열은 모두 textContent 로 넣는다 (innerHTML 은 SecArt 의 고정 SVG 에만).
 */
(function (root) {
  "use strict";
  var doc = root.document;
  var host = null;      // div.detective
  var api = null;       // pywebview.api.detective
  var ASCII_MSG = "영문·숫자·기호만 입력할 수 있습니다. 한/영 키를 확인하세요.";

  function el(tag, attrs) {
    var n = doc.createElement(tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        var v = attrs[k];
        if (v === null || v === undefined || v === false) return;
        if (k === "class") n.className = v;
        else if (k === "text") n.textContent = v;
        else if (k === "value") n.value = v;
        else if (k.indexOf("on") === 0 && typeof v === "function") n.addEventListener(k.slice(2), v);
        else n.setAttribute(k, v === true ? "" : v);
      });
    }
    for (var i = 2; i < arguments.length; i++) append(n, arguments[i]);
    return n;
  }

  function append(parent, child) {
    if (child === null || child === undefined || child === false) return;
    if (Array.isArray(child)) { child.forEach(function (c) { append(parent, c); }); return; }
    parent.appendChild(typeof child === "string" || typeof child === "number" ? doc.createTextNode(String(child)) : child);
  }

  function clear(n) { while (n && n.firstChild) n.removeChild(n.firstChild); }

  function svg(markup) {  // SecArt 의 고정 SVG 문자열만 받는다
    var t = doc.createElement("template");
    t.innerHTML = markup;
    return t.content.firstChild;
  }

  function hidden() { return !host || !!host.closest("[hidden]"); }

  function attention(text) {
    if (hidden() && root.SecCats && root.SecCats.attention) root.SecCats.attention("detective", text);
  }

  // ------------------------------------------------------------ 알림 (아래 가운데)
  var toastTimer = null;
  function toast(text) {
    var t = host.querySelector(".det-toast");
    if (!t) { t = el("div", { class: "det-toast", role: "status", "aria-live": "polite" }); host.appendChild(t); }
    t.textContent = text;
    t.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { t.classList.remove("show"); }, 3500);
    attention(text);
  }

  // ------------------------------------------------------------ 대화상자
  // 열린 대화상자 쌓임. 키(Enter·Esc)는 맨 위 대화상자만 받는다 (아래 대화상자의 [보내기]가 같이 눌리지 않게).
  var stack = [];
  doc.addEventListener("keydown", function (e) {
    var top = stack[stack.length - 1];
    if (!top || hidden()) return;
    if (e.key === "Escape") { e.preventDefault(); e.stopImmediatePropagation(); top.esc(); }
    else if (e.key === "Enter" && top.primary && e.target.tagName !== "TEXTAREA" && !top.primary.disabled) {
      e.preventDefault(); e.stopImmediatePropagation(); top.primary.click();
    }
  }, true);

  // opts: {title, heading, sub, icon, iconClass, body:[nodes], buttons:[{text, cls, value, onClick}], wide, mid,
  //        escValue, enterValue, attention}
  // 돌려주는 값: {close(value), node, msg(text, cls), done: Promise<value>}
  function modal(opts) {
    var resolve;
    var done = new Promise(function (r) { resolve = r; });
    var back = el("div", { class: "modal-back" });
    var msgEl = el("span", { class: "msg" });
    var box = el("div", { class: "modal" + (opts.wide ? " wide" : opts.mid ? " mid" : ""), role: "dialog",
      "aria-modal": "true", tabindex: "-1", "aria-label": opts.heading || opts.title || "" });
    var entry = {};
    function close(value) {
      if (!back.parentNode) return;
      back.parentNode.removeChild(back);
      var i = stack.indexOf(entry);
      if (i >= 0) stack.splice(i, 1);
      resolve(value);
    }
    var foot = el("div", { class: "modal-foot" }, msgEl);
    var primary = null;
    (opts.buttons || []).forEach(function (b) {
      var btn = el("button", { class: "btn" + (b.cls ? " " + b.cls : ""), type: "button", text: b.text });
      btn.addEventListener("click", function () {
        if (b.onClick) { var r = b.onClick(close, btn); if (r === false) return; if (r && r.then) return; }
        else close(b.value);
      });
      if (b.cls && b.cls.indexOf("pri") >= 0) primary = btn;
      foot.appendChild(btn);
    });
    entry.primary = primary;
    entry.esc = function () { close(opts.escValue); };
    stack.push(entry);
    append(box, [
      el("div", { class: "modal-head" },
        opts.icon ? el("span", { class: "ico" + (opts.iconClass ? " " + opts.iconClass : ""), text: opts.icon }) : null,
        el("div", { class: "tt" }, el("h3", { text: opts.heading || opts.title || "" }),
          opts.sub ? el("div", { class: "sub", text: opts.sub }) : null),
        el("button", { class: "modal-x", type: "button", "aria-label": "닫기", text: "✕",
          onclick: function () { close(opts.escValue); } })),
      el("div", { class: "modal-body" }, opts.body || []),
      foot]);
    back.appendChild(box);
    host.appendChild(back);
    setTimeout(function () {
      var f = box.querySelector("input:not([type=checkbox]):not([type=date]), textarea");
      (f || box).focus();
    }, 0);
    if (opts.attention !== false) attention("확인을 기다려요: " + (opts.title || opts.heading || ""));
    return {
      close: close, node: box, done: done,
      msg: function (text, cls) { msgEl.textContent = text || ""; msgEl.className = "msg" + (cls ? " " + cls : ""); }
    };
  }

  function alert(text, title, kind) {
    return modal({ title: title || "탐정냥", heading: title || "알림", icon: kind === "error" ? "!" : "i",
      iconClass: kind === "error" ? "warn" : "", body: [el("div", { class: "pre", text: text })],
      buttons: [{ text: "확인", cls: "pri", value: true }], escValue: true }).done;
  }

  function confirm(text, opts) {
    opts = opts || {};
    return modal({ title: opts.title || "확인", heading: opts.heading || opts.title || "확인", icon: "?",
      body: [el("div", { class: "pre", text: text })], escValue: false,
      buttons: [{ text: opts.no || "취소", value: false }, { text: opts.yes || "확인", cls: "pri", value: true }]
    }).done;
  }

  // [예] [아니요] [취소] → "yes" | "no" | null
  function ask3(text, opts) {
    opts = opts || {};
    return modal({ title: opts.title || "확인", heading: opts.heading || opts.title || "확인", icon: "?", mid: true,
      body: [el("div", { class: "pre", text: text })], escValue: null,
      buttons: [{ text: "취소", value: null }, { text: opts.no || "아니요", value: "no" },
        { text: opts.yes || "예", cls: "pri", value: "yes" }] }).done;
  }

  function asciiInput(inp, msg) {   // 비밀번호·키·토큰 칸: 한글 등을 막는다
    inp.addEventListener("input", function () {
      var v = inp.value, clean = v.replace(/[^\x00-\x7f]/g, "");
      if (v !== clean) { inp.value = clean; if (msg) msg(ASCII_MSG, "red"); }
    });
    return inp;
  }

  // items: [{key, label}] → Promise<{key: pw} | null>
  function passwordDialog(items, opts) {
    opts = opts || {};
    var inputs = {};
    var grid = el("div", { class: "pw-grid" });
    var m;
    items.forEach(function (it) {
      var inp = el("input", { class: "inp", type: "password", autocomplete: "off", "aria-label": it.label });
      inputs[it.key] = asciiInput(inp, function (t, c) { m.msg(t, c); });
      append(grid, [el("span", { text: it.label }), inp]);
    });
    m = modal({ title: opts.title || "SSH 비밀번호", heading: opts.heading || "서버 접속 비밀번호를 입력하세요",
      sub: items.slice(0, 6).map(function (i) { return i.label; }).join(" · "), icon: "i",
      body: [grid, el("div", { class: "muted small", text: opts.note || "비밀번호는 저장되지 않으며 프로그램을 종료하면 지워집니다." })],
      escValue: null,
      buttons: [{ text: "취소", value: null }, { text: "확인", cls: "pri", onClick: function (close) {
        var out = {};
        Object.keys(inputs).forEach(function (k) { out[k] = inputs[k].value; });
        close(out);
      } }] });
    return m.done;
  }

  // engine 의 처음 보는 호스트 키 질문. [신뢰하고 계속] 만 true. [이 서버 건너뛰기]·[취소]는 그 서버만 실패.
  function hostKeyModal(p) {
    return modal({ title: "호스트 키 확인", heading: "처음 접속하는 서버입니다", sub: p.server + " (" + p.host + ")",
      icon: "!", iconClass: "warn", mid: true, escValue: false,
      body: [el("div", { class: "fp", text: p.key_type + "\n" + p.fingerprint }),
        el("div", { text: "서버 담당자에게 위 지문이 맞는지 확인한 뒤 신뢰하세요." }),
        el("div", { class: "muted small", text: "신뢰하면 config\\known_hosts에 저장되어 다음부터 묻지 않습니다." })],
      buttons: [{ text: "취소", value: false }, { text: "이 서버 건너뛰기", value: false },
        { text: "신뢰하고 계속", cls: "pri", value: true }], attention: true });
  }

  function hostKeyDialog(p) { return hostKeyModal(p).done; }

  // 표 대화상자: columns [{key, label, cls}], rows [{...}], rowClass(row)
  function listDialog(opts) {
    var table = el("table", { class: "tbl" },
      el("thead", null, el("tr", null, opts.columns.map(function (c) { return el("th", { class: c.cls || "", text: c.label }); }))),
      el("tbody", null, opts.rows.length ? opts.rows.map(function (r) {
        return el("tr", { class: opts.rowClass ? opts.rowClass(r) : "" }, opts.columns.map(function (c) {
          return el("td", { class: c.cls || "", text: r[c.key] === undefined ? "" : String(r[c.key]) });
        }));
      }) : el("tr", null, el("td", { class: "empty", colspan: String(opts.columns.length), text: "내용이 없습니다." }))));
    var m;
    var buttons = [];
    if (opts.copyText !== undefined) {
      buttons.push({ text: "원문 복사", onClick: function () { copy(opts.copyText); m.msg("복사했습니다.", "green"); return false; } });
    }
    buttons.push({ text: "닫기", cls: "pri", value: true });
    m = modal({ title: opts.title, heading: opts.heading || opts.title, sub: opts.sub, icon: "i", wide: true,
      body: [el("div", { class: "tbl-wrap", style: "max-height:52vh" }, table),
        opts.note ? el("div", { class: "muted small pre", style: "margin-top:8px", text: opts.note }) : null],
      buttons: buttons, escValue: true, attention: false });
    return m.done;
  }

  function copy(text) {
    if (root.navigator && root.navigator.clipboard && root.navigator.clipboard.writeText) {
      return root.navigator.clipboard.writeText(text).catch(function () { copyFallback(text); });
    }
    copyFallback(text);
    return Promise.resolve();
  }

  function copyFallback(text) {
    var t = el("textarea", { style: "position:fixed;left:-9999px;top:0" });
    t.value = text;
    host.appendChild(t);
    t.select();
    try { doc.execCommand("copy"); } catch (e) { /* 복사 못 함 */ }
    host.removeChild(t);
  }

  // 작업을 끝날 때까지 묻는다. 호스트 키 질문이 오면 대화상자로 묻고 답한다.
  // 답하기 전에 질문이 사라지면(5분 동안 답이 없어 그 서버를 건너뜀, 작업 끝남) 대화상자를 닫고 알린다.
  function poll(job, onProgress) {
    return new Promise(function (resolve) {
      var asking = null;      // {id, server, m} 지금 떠 있는 호스트 키 대화상자
      var answered = {};      // 이미 답한 질문 id (답이 닿기 전에 읽은 상태로 다시 묻지 않게)
      function dropStale() {
        if (!asking) return;
        var a = asking;
        asking = null;
        a.m.close(null);
        toast("응답이 없어 " + a.server + " 서버는 건너뛰었어요.");
      }
      function tick() {
        api.get_job(job).then(function (st) {
          if (!st || !st.ok) { dropStale(); resolve(st || { ok: false, state: "error", error: "작업 상태를 읽지 못했습니다." }); return; }
          if (onProgress) onProgress(st);
          if (asking && (!st.prompt || st.prompt.id !== asking.id)) dropStale();
          if (st.prompt && !asking && !answered[st.prompt.id]) {
            var p = st.prompt, m = hostKeyModal(p);
            asking = { id: p.id, server: p.server, m: m };
            m.done.then(function (trust) {
              if (trust === null || !asking || asking.m !== m) return;   // 오래돼서 닫힌 대화상자
              asking = null;
              answered[p.id] = true;
              return api.answer_hostkey(job, p.id, !!trust);
            });
          }
          if (st.state !== "running") { dropStale(); resolve(st); return; }
          setTimeout(tick, 400);
        }, function () { setTimeout(tick, 1000); });
      }
      tick();
    });
  }

  function mmss(sec) {
    sec = Math.max(0, Math.round(sec));
    var m = Math.floor(sec / 60), s = sec % 60;
    return m + ":" + (s < 10 ? "0" : "") + s;
  }

  root.DetUI = {
    init: function (h, a) { host = h; api = a; },
    host: function () { return host; },
    el: el, append: append, clear: clear, svg: svg, hidden: hidden, attention: attention,
    toast: toast, modal: modal, alert: alert, confirm: confirm, ask3: ask3, asciiInput: asciiInput,
    passwordDialog: passwordDialog, hostKeyDialog: hostKeyDialog, listDialog: listDialog, copy: copy,
    poll: poll, mmss: mmss, ASCII_MSG: ASCII_MSG
  };
})(window);
