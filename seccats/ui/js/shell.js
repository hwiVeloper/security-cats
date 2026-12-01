/* 보안냥이 틀: 고양이 레일, 해시 라우팅, 고양이 등록. 전역 SecCats.
 * 라우팅: #home(기본) · #cat/<id>[/<target>] · #settings/<tab>   (조각마다 URI 인코딩)
 * 고양이 화면은 처음 열 때 한 번만 만들고(mount), 다른 화면에 가면 숨긴다(스캔 등 진행 상태 유지).
 * 고양이 등록 약속: SecCats.registerCat({id, mount(el, api, info), show(target)})
 * 화면 문자열은 모두 textContent 로 넣는다 (innerHTML 은 SecArt 의 고정 SVG 에만).
 */
(function (root) {
  "use strict";
  var doc = root.document;
  var api = null;
  var cats = {};       // 등록된 고양이 화면 { id: {id, mount, show} }
  var mounted = {};    // 이미 만든 고양이 화면 { id: div.cat-view }
  var home = null;     // 마지막 get_home 결과
  var started = false;

  function el(tag, attrs) {
    var n = doc.createElement(tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        var v = attrs[k];
        if (v === null || v === undefined || v === false) return;
        if (k === "class") n.className = v;
        else if (k === "text") n.textContent = v;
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
    parent.appendChild(typeof child === "string" ? doc.createTextNode(child) : child);
  }

  function svg(markup) {  // SecArt 의 고정 SVG 문자열만 받는다
    var t = doc.createElement("template");
    t.innerHTML = markup;
    return t.content.firstChild;
  }

  function clear(n) { while (n.firstChild) n.removeChild(n.firstChild); }

  function catInfo(id) {
    var list = (home && home.cats) || [];
    for (var i = 0; i < list.length; i++) if (list[i].id === id) return list[i];
    return null;
  }

  // 위치 조각마다 인코딩(한글·공백). target 을 "/" 로 나눠 조각마다 인코딩하고, route() 는 고양이 id 뒤를
  // 다시 "/" 로 이어 준다. 그래서 이름 안의 "/" 도 살아 있지만, 이름은 target 의 마지막 조각이어야 한다.
  function catHash(id, target) {
    var h = "#cat/" + encodeURIComponent(id);
    if (target) h += "/" + String(target).split("/").map(encodeURIComponent).join("/");
    return h;
  }

  function route() {
    var parts = (root.location.hash || "#home").slice(1).split("/").map(function (p) {
      try { return decodeURIComponent(p); } catch (e) { return p; }
    });
    return { name: parts[0] || "home", id: parts[1] || "", rest: parts.slice(2).join("/") };
  }

  function go(hash) {
    if (root.location.hash === hash) render(); else root.location.hash = hash;
  }

  // ------------------------------------------------------------ rail

  function badge(counts) {
    counts = counts || {};
    var a = counts.action || 0, w = counts.warn || 0, r = counts.review || 0, n = a + w + r;
    if (!n) return null;
    var kind = a ? "action" : (w ? "warn" : "review");
    return el("em", { class: "badge " + kind, "aria-label": "확인할 것 " + n + "건" }, String(n));
  }

  function railItem(hash, face, label, on, extra, attn) {
    return el("a", { class: "rail-item" + (on ? " on" : "") + (attn ? " attn" : ""), href: hash,
      "aria-current": on ? "page" : null, title: attn || null },
      svg(face), label, extra || null);
  }

  // ------------------------------------------------------------ attention
  // 숨어 있는 고양이 화면에서 대화상자(호스트 키 확인 등)나 알림이 뜨면, 레일에 표시하고 아래에 알림을 띄운다.
  var attention = {};  // { catId: 마지막 알림 문구 }
  var noticeTimer = null;

  function notice(catId, text) {
    var box = doc.getElementById("shell-notice");
    if (!box) return;
    clear(box);
    var info = catInfo(catId);
    append(box, [el("span", { text: (info ? info.name + " · " : "") + text }),
      el("a", { class: "shell-notice-go", href: catHash(catId), text: "보기" })]);
    box.classList.add("show");
    clearTimeout(noticeTimer);
    noticeTimer = setTimeout(function () { box.classList.remove("show"); }, 8000);
  }

  function attend(catId, text) {
    var r = route();
    if (r.name === "cat" && r.id === catId) return;  // 이미 보고 있다
    attention[catId] = text;
    renderRail();
    notice(catId, text);
  }

  function renderRail() {
    var rail = doc.getElementById("rail");
    var r = route();
    clear(rail);
    append(rail, railItem("#home", root.SecArt.face("boannyang"), "홈", r.name === "home"));
    append(rail, el("div", { class: "rail-sep", role: "separator" }));
    ((home && home.cats) || []).forEach(function (c) {
      append(rail, railItem(catHash(c.id), root.SecArt.face(c.id), c.name, r.name === "cat" && r.id === c.id,
        badge(home.badges && home.badges[c.id]), attention[c.id]));
    });
    append(rail, el("div", { class: "rail-item ghost", "aria-disabled": "true", title: "다음 보안 고양이가 들어올 자리예요" },
      el("div", { class: "plus", "aria-hidden": "true" }, "＋"), "곧 합류"));
    append(rail, el("div", { class: "rail-bottom" },
      el("a", { class: "rail-item" + (r.name === "settings" ? " on" : ""), href: "#settings/servers",
        "aria-current": r.name === "settings" ? "page" : null },
        el("div", { class: "gear", "aria-hidden": "true" }, "⚙"), "설정")));
  }

  // ------------------------------------------------------------ views

  // #main 안의 화면: div.view-home.sc, div.view-settings.sc, div.cat-view[data-cat] (하나만 보인다)
  function view(key, cls) {
    var main = doc.getElementById("main");
    var v = main.querySelector('[data-view="' + key + '"]');
    if (!v) {
      v = el("div", { class: cls, "data-view": key });
      main.appendChild(v);
    }
    Array.prototype.forEach.call(main.children, function (c) { c.hidden = c !== v; });
    return v;
  }

  function placeholder(main, info) {  // 아직 이사 오지 않은 고양이 자리
    clear(main);
    append(main, el("section", { class: "cat-home" },
      svg(root.SecArt.full(info.id)),
      el("h2", { text: info.name + " 자리예요" }),
      el("p", { text: "곧 이사 와요. 지금은 예전 프로그램(" + info.legacy + ")을 써 주세요." })));
  }

  function render() {
    var r = route();
    if (r.name === "cat" && attention[r.id]) {  // 그 고양이 화면을 열면 표시를 지운다
      delete attention[r.id];
      var box = doc.getElementById("shell-notice");
      if (box) box.classList.remove("show");
    }
    renderRail();
    if (r.name === "cat") {
      var info = catInfo(r.id), cv = cats[r.id];
      if (!info || !cv) { go("#home"); return; }
      var host = view("cat:" + r.id, "cat-view");
      host.setAttribute("data-cat", r.id);
      if (!mounted[r.id]) { mounted[r.id] = host; cv.mount(host, api, info); }
      if (cv.show) cv.show(r.rest);
      return;
    }
    if (r.name === "settings" && root.SecSettings) {
      root.SecSettings.render(view("settings", "view-settings sc"), api, r.id || "servers");
      return;
    }
    if (root.SecHome) root.SecHome.render(view("home", "view-home sc"), home);
  }

  function refresh() {
    return api.get_home().then(function (res) {
      if (res && res.ok) home = res;
      render();
    });
  }

  // ------------------------------------------------------------ start

  function hideBoot() {
    var boot = doc.getElementById("boot");
    if (!boot || boot.classList.contains("done")) return;
    boot.classList.add("done");
    setTimeout(function () { if (boot.parentNode) boot.parentNode.removeChild(boot); }, 250);
  }

  function start() {
    if (started || !(root.pywebview && root.pywebview.api && root.pywebview.api.get_home)) return;
    if (doc.readyState === "loading") return;  // DOMContentLoaded 에서 다시 부른다
    started = true;
    api = root.pywebview.api;
    root.addEventListener("hashchange", function () {
      if (route().name === "home") refresh().catch(function () { render(); }); else render();
    });
    refresh().catch(function () { render(); }).then(hideBoot);
  }

  (function () {
    var cat = doc.getElementById("boot-cat");
    if (cat && root.SecArt) cat.appendChild(svg(root.SecArt.face("boannyang")));
  })();

  root.SecCats = {
    registerCat: function (v) { cats[v.id] = v; },
    attention: attend,   // 고양이 화면이 숨어 있을 때 사용자를 불러야 하면 부른다: attention(catId, 문구)
    placeholder: placeholder,
    catHash: catHash,
    el: el, svg: svg, clear: clear, go: go, refresh: refresh,
    home: function () { return home; }
  };

  root.addEventListener("pywebviewready", start);
  doc.addEventListener("DOMContentLoaded", start);
})(window);
