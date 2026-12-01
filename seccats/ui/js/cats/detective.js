/* 탐정냥 화면. 4단계에서 iptrace 화면을 새로 만든다. 그때까지는 안내 화면. */
(function (root) {
  "use strict";
  root.SecCats.registerCat({
    id: "detective",
    mount: function (main, api, target, info) { root.SecCats.placeholder(main, info); }
  });
})(window);
