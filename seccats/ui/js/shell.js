/* 보안냥이 틀: 고양이 레일, 해시 라우팅, 고양이 등록. 전역 SecCats.
 * 라우팅: #home(기본) · #cat/<id>[/<target>] · #settings/<tab>
 * 화면 문자열은 모두 textContent 로 넣는다 (innerHTML 은 SecArt 의 고정 SVG 에만).
 */
(function (root) {
  "use strict";
  var doc = root.document;
  var api = null;
  var cats = {};       // 등록된 고양이 화면 { id: {id, mount} }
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

  function route() {
    var parts = (root.location.hash || "#home").slice(1).split("/");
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

  function railItem(hash, face, label, on, extra) {
    return el("a", { class: "rail-item" + (on ? " on" : ""), href: hash, "aria-current": on ? "page" : null },
      svg(face), label, extra || null);
  }

  function renderRail() {
    var rail = doc.getElementById("rail");
    var r = route();
    clear(rail);
    append(rail, railItem("#home", root.SecArt.face("boannyang"), "홈", r.name === "home"));
    append(rail, el("div", { class: "rail-sep", role: "separator" }));
    ((home && home.cats) || []).forEach(function (c) {
      append(rail, railItem("#cat/" + c.id, root.SecArt.face(c.id), c.name, r.name === "cat" && r.id === c.id,
        badge(home.badges && home.badges[c.id])));
    });
    append(rail, el("div", { class: "rail-item ghost", "aria-disabled": "true", title: "다음 보안 고양이가 들어올 자리예요" },
      el("div", { class: "plus", "aria-hidden": "true" }, "＋"), "곧 합류"));
    append(rail, el("div", { class: "rail-bottom" },
      el("a", { class: "rail-item" + (r.name === "settings" ? " on" : ""), href: "#settings/servers",
        "aria-current": r.name === "settings" ? "page" : null },
        el("div", { class: "gear", "aria-hidden": "true" }, "⚙"), "설정")));
  }

  // ------------------------------------------------------------ pages

  function placeholder(main, info) {
    clear(main);
    append(main, el("section", { class: "cat-home" },
      svg(root.SecArt.full(info.id)),
      el("h2", { text: info.name + " 자리예요" }),
      el("p", { text: "곧 이사 와요. 지금은 예전 프로그램(" + info.legacy + ")을 써 주세요." })));
  }

  function render() {
    var main = doc.getElementById("main");
    var r = route();
    renderRail();
    if (r.name === "cat") {
      var info = catInfo(r.id), view = cats[r.id];
      if (info && view) { view.mount(main, api, r.rest, info); return; }
      go("#home");
      return;
    }
    if (r.name === "settings" && root.SecSettings) { root.SecSettings.render(main, api, r.id || "servers"); return; }
    if (root.SecHome) root.SecHome.render(main, home);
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
      if (route().name === "home") refresh(); else render();
    });
    refresh().catch(function () { render(); }).then(hideBoot);
  }

  (function () {
    var cat = doc.getElementById("boot-cat");
    if (cat && root.SecArt) cat.appendChild(svg(root.SecArt.face("boannyang")));
  })();

  root.SecCats = {
    registerCat: function (view) { cats[view.id] = view; },
    placeholder: placeholder,
    el: el, svg: svg, clear: clear, go: go, refresh: refresh,
    home: function () { return home; }
  };

  root.addEventListener("pywebviewready", start);
  doc.addEventListener("DOMContentLoaded", start);
})(window);
