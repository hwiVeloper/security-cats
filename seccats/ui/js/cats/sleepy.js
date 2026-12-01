/* 냅냥 화면. 3단계에서 napi 화면이 이사 온다. 그때까지는 안내 화면. */
(function (root) {
  "use strict";
  root.SecCats.registerCat({
    id: "sleepy",
    mount: function (main, api, target, info) { root.SecCats.placeholder(main, info); }
  });
})(window);
