/* 홈: 보안냥이 요약 말풍선 + "확인할 것" 목록 (시안 home-v3.html). 전역 SecHome. */
(function (root) {
  "use strict";

  function render(main, home) {
    var C = root.SecCats, el = C.el;
    C.clear(main);
    var page = el("div", { class: "page" });
    main.appendChild(page);
    if (!home) {
      page.appendChild(el("div", { class: "banner", role: "alert", text: "⚠ 홈 정보를 불러오지 못했어요" }));
      return;
    }
    if (home.config_error) {
      page.appendChild(el("div", { class: "banner", role: "alert" },
        "⚠ 설정 파일을 읽지 못했어요: " + home.config_error,
        el("a", { href: "#settings/servers", text: "설정 열기" })));
    }
    page.appendChild(el("section", { class: "hero" },
      C.svg(root.SecArt.full("boannyang")),
      el("div", { class: "bubble" }, el("b", { text: "안녕하세요, 보안냥이예요." }), el("br"), home.summary)));

    var items = home.items || [];
    if (!items.length) return;
    var names = {};
    (home.cats || []).forEach(function (c) { names[c.id] = c.name; });
    var reporting = {};
    items.forEach(function (i) { reporting[i.cat] = true; });

    page.appendChild(el("h2", { class: "list-title" }, "확인할 것 " + items.length + "건",
      el("span", { class: "meta", text: home.today + " · 고양이 " + Object.keys(reporting).length + "마리가 보고했어요" })));
    items.forEach(function (i) {
      var hash = "#cat/" + i.cat + (i.target ? "/" + i.target : "");
      page.appendChild(el("div", { class: "todo " + i.level },
        C.svg(root.SecArt.face(i.cat)),
        el("div", null,
          el("b", { text: i.title }), " · " + i.detail,
          el("p", { class: "meta", text: (names[i.cat] || i.cat) + " · " + i.source })),
        el("a", { class: "btn", href: hash, text: "보기" })));
    });
  }

  root.SecHome = { render: render };
})(window);
