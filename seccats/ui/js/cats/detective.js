/* 탐정냥 화면. 4단계에서 iptrace 화면을 새로 만든다. 그때까지는 안내 화면. */
(function (root) {
  "use strict";
  root.SecCats.registerCat({
    id: "detective",
    mount: function (host, api, info) {
      host.classList.add("sc");  // 본체 스타일(.sc)로 그리는 안내 화면
      root.SecCats.placeholder(host, info);
    },
    show: function () {}
  });
})(window);
