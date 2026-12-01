/* 탐정냥 [점검 이력] 탭. 전역 DetHistory.
 * 문구는 iptrace history_page.py 원본 그대로. 목록·상세 문구는 Python(list_history·get_history)이 만든다.
 * 점검 이력에는 요약만 저장되므로 지난 결과 화면을 다시 열 수는 없다 (iptrace 와 같음).
 */
(function (root) {
  "use strict";
  var U = root.DetUI, el = U.el;
  var REVIEW_CLS = { "검토 전": "muted", "확인 완료": "green", "조치 필요": "red" };
  var H = { q: "", selected: null, rows: [] };
  var E = {};

  function api() { return root.DetApp.api(); }

  function reload() {
    return api().list_history(H.q).then(function (r) {
      if (!r.ok) { E.info.textContent = r.error; return; }
      H.rows = r.rows;
      E.info.textContent = r.info;
      U.clear(E.tbody);
      r.rows.forEach(function (x) {
        var tr = el("tr", { class: "row" + (String(x.id) === String(H.selected) ? " sel" : ""), tabindex: "0", "data-id": String(x.id) },
          el("td", { class: "nowrap mono", text: x.started }), el("td", { class: "num", text: x.ip_text }),
          el("td", { text: x.result_text }), el("td", { class: "nowrap " + (REVIEW_CLS[x.review] || ""), text: x.review }));
        tr.addEventListener("click", function () { select(x.id); });
        tr.addEventListener("keydown", function (e) { if (e.key === "Enter") select(x.id); });
        E.tbody.appendChild(tr);
      });
      if (!r.rows.length) E.tbody.appendChild(el("tr", null, el("td", { class: "empty", colspan: "4", text: "점검 이력이 없습니다." })));
      var ids = r.rows.map(function (x) { return String(x.id); });
      if (H.selected === null || ids.indexOf(String(H.selected)) < 0) H.selected = ids.length ? ids[0] : null;
      mark();
      return detail();
    });
  }

  function mark() {
    Array.prototype.forEach.call(E.tbody.querySelectorAll("tr.row"), function (tr) {
      tr.classList.toggle("sel", tr.getAttribute("data-id") === String(H.selected));
    });
  }

  function select(id) {
    H.selected = String(id);
    mark();
    return detail();
  }

  function detail() {
    var d = E.detail;
    if (H.selected === null) {
      U.clear(d);
      d.appendChild(el("div", { class: "muted", style: "padding:30px 20px", text: "점검을 하면 요약이 여기에 쌓입니다." }));
      return Promise.resolve();
    }
    var id = H.selected;
    return api().get_history(id).then(function (r) {
      if (id !== H.selected) return;
      U.clear(d);
      if (!r.ok) { d.appendChild(el("div", { class: "red", text: r.error })); return; }
      var line = el("div", { class: "muted small", style: "margin-top:4px", text: "줄을 고르면 판정과 원본 위치 전체가 여기에 나옵니다." });
      var tbody = el("tbody");
      r.evidence.forEach(function (x) {
        var tr = el("tr", { class: "row g-" + (x.grade === "-" ? "NONE" : x.grade) },
          el("td", null, x.grade === "-" ? "-" : el("span", { class: "grade " + x.grade, text: x.grade })),
          el("td", { class: "mono nowrap", text: x.ip }), el("td", { class: "num", text: String(x.requests) }),
          el("td", { class: "nowrap", text: x.c404_500 }), el("td", { class: "long", text: x.verdict }),
          el("td", { class: "nowrap", text: x.server }), el("td", { class: "nowrap mono", text: x.where }));
        tr.addEventListener("click", function () {
          Array.prototype.forEach.call(tbody.children, function (t) { t.classList.toggle("sel", t === tr); });
          line.textContent = x.line;
          line.className = "small";
        });
        tbody.appendChild(tr);
      });
      var review = el("select", { class: "sel" }, r.review_states.map(function (s) { return el("option", { value: s, text: s }); }));
      review.value = r.review;
      var memo = el("textarea", { rows: "3", "aria-label": "확인 메모" });
      memo.value = r.memo;
      var msg = el("span", { class: "small green" });
      var chips = el("div", { class: "chips wrap" },
        r.chips.summary ? el("span", { class: "chip" }, el("b", { text: r.chips.summary })) : null,
        r.chips.servers.map(function (s) {
          return el("span", { class: "chip" }, el("i", { class: s.state === "완료" ? "green" : s.state === "부분 분석" ? "amber" : "red", text: "●" }),
            el("b", { text: s.name }), el("span", { class: "muted", text: s.state }));
        }));
      U.append(d, [
        el("div", { class: "hist-title" }, el("h2", { text: r.title }),
          el("span", { class: "badge-review " + (REVIEW_CLS[r.review] || ""), text: r.review })),
        el("div", { class: "muted small", text: r.sub }),
        el("dl", { class: "kv" }, r.rows.map(function (kv) { return [el("dt", { text: kv[0] }), el("dd", { text: kv[1] })]; })),
        chips,
        el("div", { class: "card-title", style: "margin-top:10px", text: "점검 당시 확인 근거" }),
        el("div", { class: "tbl-wrap", style: "max-height:220px" }, el("table", { class: "tbl" },
          el("thead", null, el("tr", null, ["위험도", "의심 IP", "요청", "404 / 500", "판정", "서버", "원본 위치 (파일:줄)"].map(function (t) {
            return el("th", { text: t }); }))), tbody)),
        line,
        el("div", { class: "review-row" }, el("b", { text: "검토 상태" }), review,
          r.reviewed_at ? el("span", { class: "muted small", text: r.reviewed_at }) : null),
        el("b", { style: "display:block;margin:8px 0 2px", text: "확인 메모" }), memo,
        el("div", { class: "hist-foot" }, msg, el("span", { class: "grow" }),
          el("button", { class: "btn danger", type: "button", text: "삭제", onclick: function () {
            U.confirm(r.sub.slice(0, 16) + " 점검 이력을 삭제할까요?", { title: "점검 이력", yes: "삭제" }).then(function (yes) {
              if (!yes) return;
              api().delete_history(id).then(function () { H.selected = null; reload(); });
            });
          } }),
          el("button", { class: "btn", type: "button", text: "이 IP로 다시 점검", onclick: function () {
            root.DetCheck.setIocs(r.iocs.join("\n"));
          } }),
          el("button", { class: "btn pri", type: "button", text: "검토 내용 저장", onclick: function () {
            api().save_review(id, review.value, memo.value).then(function (s) {
              if (!s.ok) { U.alert(s.error, "점검 이력", "error"); return; }
              reload().then(function () { var m = E.detail.querySelector(".hist-foot .green"); if (m) m.textContent = s.message; });
            });
          } }))]);
    });
  }

  function mount(view) {
    var search = el("input", { class: "inp", style: "flex:1", placeholder: "IP", "aria-label": "IP 검색" });
    function find() { H.q = search.value.trim(); H.selected = null; reload(); }
    search.addEventListener("keydown", function (e) { if (e.key === "Enter") find(); });
    E.info = el("div", { class: "muted small", style: "margin:6px 0" });
    E.tbody = el("tbody");
    E.detail = el("div", { class: "card hist-detail" });
    U.append(view, el("div", { class: "hist" },
      el("div", { class: "hist-head" }, el("h2", { text: "점검 이력" }),
        el("span", { class: "muted small", text: "어떤 조건으로 확인했고, 어디까지 검토했는지 남깁니다. 로그 원문은 저장하지 않습니다." })),
      el("div", { class: "hist-body" },
        el("div", { class: "hist-list" },
          el("div", { class: "row-tools" }, search,
            el("button", { class: "btn", type: "button", text: "IP로 찾기", onclick: find }),
            el("button", { class: "btn", type: "button", text: "전체", onclick: function () { search.value = ""; find(); } })),
          E.info,
          el("div", { class: "tbl-wrap", style: "flex:1" }, el("table", { class: "tbl" },
            el("thead", null, el("tr", null, el("th", { text: "점검 일시" }), el("th", { class: "num", text: "IP" }),
              el("th", { text: "결과" }), el("th", { text: "검토" }))), E.tbody))),
        E.detail)));
  }

  root.DetHistory = { mount: mount, show: reload, select: function (id) { H.selected = String(id); return reload(); } };
})(window);
