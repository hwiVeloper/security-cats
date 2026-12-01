/* 설정: 서버 목록(#settings/servers)과 일반(#settings/general). 전역 SecSettings.
 * 서버 검증은 seccats/servers.py 가 하고, 화면은 돌려받은 오류 문구를 줄마다 보여 준다.
 */
(function (root) {
  "use strict";
  var selected = null;   // 고른 서버 이름 (null = 새 서버)
  var draft = null;      // 폼 값

  function blank() { return { name: "", host: "", port: 22, user: "", auth: "password", key_file: "" }; }

  function render(main, api, tab) {
    var C = root.SecCats, el = C.el;
    C.clear(main);
    var body = el("div");
    main.appendChild(el("div", { class: "page settings" },
      el("h1", { text: "설정" }),
      el("nav", { class: "tabs", "aria-label": "설정 탭" },
        el("a", { class: "tab" + (tab === "servers" ? " on" : ""), href: "#settings/servers", text: "서버" }),
        el("a", { class: "tab" + (tab === "general" ? " on" : ""), href: "#settings/general", text: "일반" })),
      body));
    if (tab === "general") renderGeneral(body, api);
    else renderServers(body, api);
  }

  // ------------------------------------------------------------ general

  function infoRow(label, value, action) {
    var el = root.SecCats.el;
    return el("div", { class: "info-row" }, el("span", { class: "muted", text: label }),
      el("code", { text: value }), action || el("span"));
  }

  function renderGeneral(body, api) {
    var el = root.SecCats.el;
    api.app_info().then(function (info) {
      if (!info || !info.ok) { body.appendChild(el("div", { class: "banner", text: (info && info.error) || "정보를 불러오지 못했어요" })); return; }
      body.appendChild(infoRow("버전", info.version));
      body.appendChild(infoRow("데이터 폴더", info.data_dir,
        el("button", { class: "btn", type: "button", text: "폴더 열기", onclick: function () { api.open_data_folder(); } })));
      body.appendChild(infoRow("시작 기록", info.log_file));
    });
  }

  // ------------------------------------------------------------ servers

  function renderServers(body, api) {
    api.list_servers().then(function (res) {
      if (!res || !res.ok) {
        body.appendChild(root.SecCats.el("div", { class: "banner", role: "alert", text: "⚠ " + ((res && res.error) || "서버 목록을 불러오지 못했어요") }));
        return;
      }
      var list = res.servers || [];
      if (selected !== null && !list.some(function (s) { return s.name === selected; })) selected = null;
      if (!draft) draft = selected !== null ? copyOf(find(list, selected)) : blank();
      draw(body, api, list, null);
    });
  }

  function find(list, name) {
    for (var i = 0; i < list.length; i++) if (list[i].name === name) return list[i];
    return null;
  }

  function copyOf(s) {
    return { name: s.name, host: s.host, port: s.port, user: s.user, auth: s.auth, key_file: s.key_file || "" };
  }

  function draw(body, api, list, errors) {
    var C = root.SecCats, el = C.el;
    C.clear(body);
    var listBox = el("div", { class: "srv-list", role: "list" });
    if (!list.length) listBox.appendChild(el("div", { class: "srv-empty", text: "아직 등록한 서버가 없어요" }));
    list.forEach(function (s) {
      listBox.appendChild(el("button", {
        class: "srv-item" + (s.name === selected ? " on" : ""), type: "button", role: "listitem",
        onclick: function () { selected = s.name; draft = copyOf(s); draw(body, api, list, null); }
      }, el("b", { text: s.name }), el("span", { text: s.user + " · " + s.host + (s.port !== 22 ? ":" + s.port : "") })));
    });
    listBox.appendChild(el("button", { class: "btn srv-add", type: "button", text: "+ 서버 추가",
      onclick: function () { selected = null; draft = blank(); draw(body, api, list, null); } }));

    var form = el("form", { class: "srv-form", novalidate: true });
    if (errors) form.appendChild(el("div", { class: "form-errors", role: "alert", text: errors }));
    function field(label, key, type) {
      var input = el("input", { id: "srv-" + key, type: type || "text", value: draft[key] === null ? "" : String(draft[key]),
        oninput: function () { draft[key] = input.value; } });
      return el("div", { class: "field" }, el("label", { for: "srv-" + key, text: label }), input);
    }
    form.appendChild(field("이름", "name"));
    form.appendChild(field("호스트", "host"));
    form.appendChild(field("포트", "port", "number"));
    form.appendChild(field("계정", "user"));
    var keyRow = field("키 파일", "key_file");
    function seg(value, label) {
      return el("button", { type: "button", class: draft.auth === value ? "on" : "", "aria-pressed": String(draft.auth === value),
        onclick: function () { draft.auth = value; draw(body, api, list, errors); } }, label);
    }
    form.appendChild(el("div", { class: "field" }, el("label", { text: "인증 방식" }),
      el("div", { class: "seg", role: "group", "aria-label": "인증 방식" }, seg("password", "비밀번호"), seg("key", "키 파일"))));
    if (draft.auth === "key") form.appendChild(keyRow);
    form.appendChild(el("p", { class: "form-note", text: "비밀번호는 저장하지 않아요. 접속할 때 한 번 물어봐요." }));
    var btns = el("div", { class: "form-btns" },
      el("button", { class: "btn pri", type: "submit", text: "저장" }));
    if (selected !== null) {
      btns.appendChild(el("button", { class: "btn danger", type: "button", text: "삭제", onclick: function () {
        if (!root.confirm(selected + " 서버를 지울까요?")) return;
        api.delete_server(selected).then(function (res) {
          if (res && res.ok) { selected = null; draft = blank(); draw(body, api, res.servers, null); }
          else draw(body, api, list, (res && res.error) || "지우지 못했어요");
        });
      } }));
    }
    form.appendChild(btns);
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var payload = { name: draft.name, host: draft.host, port: draft.port, user: draft.user, auth: draft.auth,
        key_file: draft.auth === "key" ? draft.key_file : "" };
      api.save_server(payload, selected).then(function (res) {
        if (res && res.ok) {
          selected = String(draft.name).trim();
          var saved = find(res.servers, selected);
          draft = saved ? copyOf(saved) : blank();
          draw(body, api, res.servers, null);
        } else {
          draw(body, api, list, (res && res.error) || "저장하지 못했어요");
        }
      });
    });
    body.appendChild(el("div", { class: "srv" }, listBox, form));
  }

  root.SecSettings = { render: render };
})(window);
