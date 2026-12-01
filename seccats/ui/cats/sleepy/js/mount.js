/* 냅냥 화면을 보안냥이 안에 붙인다. napi index.html 의 구조를 냅냥 영역(.sleepy) 안에 만들고 NapiApp 을 시작한다.
 * 화면은 처음 열 때 한 번만 만들고, 다른 화면에 갔다 와도 그대로 둔다 (스캔 진행 상태 유지).
 */
(function (root) {
  "use strict";

  function skeleton(el) {
    var wrap = el("div", { class: "sleepy" },
      el("div", { class: "app", id: "app" },
        el("aside", { class: "side", id: "side", "aria-label": "서비스 목록" },
          el("div", { class: "logo", id: "logo" }, "냅냥"),
          el("nav", { class: "svc-list", id: "svc-list" }),
          el("button", { type: "button", class: "add", id: "add-service" }, "＋ 서비스 추가"),
          el("div", { class: "side-foot" },
            "숫자 = 잠든 API(잠듦+영면) 개수", el("br"),
            "설정: ", el("span", { class: "cfg-path", id: "cfg-path" }, "—"), el("br"),
            el("button", { type: "button", class: "link", id: "open-settings" }, "⚙ 냅냥 설정"))),
        el("div", { class: "col" },
          el("section", { class: "scan-panel", id: "scan-panel", "aria-label": "스캔 진행", hidden: true }),
          el("div", { class: "content", id: "content", role: "region", "aria-label": "냅냥 결과", "aria-live": "polite" }))),
      el("div", { class: "backdrop", id: "backdrop" }),
      el("aside", { class: "detail", id: "detail", "aria-label": "API 상세", "aria-hidden": "true" }),
      el("div", { class: "toast", id: "toast", role: "status" }));
    return wrap;
  }

  root.SecCats.registerCat({
    id: "sleepy",
    mount: function (host, api) {
      var wrap = skeleton(root.SecCats.el);
      host.appendChild(wrap);
      root.NapiApp.start(api.sleepy, wrap);
    },
    show: function (target) { return root.NapiApp.show(target); }
  });
})(window);
