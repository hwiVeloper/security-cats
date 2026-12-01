/* 탐정냥 [이메일 보내기] (설정에서 이메일을 켜면 결과 화면의 [회신 요약 복사] 자리에 나온다). 전역 DetMail.
 * 문구는 iptrace main_window.py (email_report·_email_compose)·dialogs.py (EmailDialog) 원본 그대로.
 */
(function (root) {
  "use strict";
  var U = root.DetUI, el = U.el;

  function api() { return root.DetApp.api(); }
  function note(t, c) { if (root.DetResult) root.DetResult.note(t, c); }
  function emCfg() { var st = root.DetApp.st(); return (st && st.config.email) || {}; }

  function askToken() {
    return U.passwordDialog([{ key: "mail", label: "메일 발송 토큰 · " + (emCfg().url || "") }], { title: "이메일 인증 토큰",
      heading: "메일 발송 API 인증 토큰을 입력하세요",
      note: "토큰은 프로그램을 끄면 지워집니다. 계속 쓰려면 [서버 설정] > 이메일에서 [토큰 저장]을 켜세요." })
      .then(function (got) {
        if (!got) return false;
        return api().set_mail_token((got.mail || "").trim()).then(function (r) {
          if (!r.ok) { U.alert(r.error, "이메일 인증 토큰", "error"); return false; }
          return true;
        });
      });
  }

  function compose() {
    return api().email_draft().then(function (d) {
      if (!d.ok) { U.alert(d.error, "이메일 보내기", "error"); return; }
      function field(v) { return el("input", { class: "inp", value: v }); }
      var to = field(d.to), cc = field(d.cc), title = field(d.title);
      var memo = el("textarea", { rows: "3" });
      memo.value = d.memo;
      var preview = el("div", { class: "mail-preview" });
      var attach = el("input", { type: "checkbox", disabled: !!d.attach_error });
      attach.checked = !d.attach_error;
      var name = el("input", { class: "inp", style: "width:320px", value: d.attach_name });
      var timer = null;
      function refresh() {
        clearTimeout(timer);
        timer = setTimeout(function () {
          api().email_preview(memo.value, name.value, attach.checked).then(function (r) { if (r.ok) preview.textContent = r.text; });
        }, 200);
      }
      [memo, name].forEach(function (i) { i.addEventListener("input", refresh); });
      attach.addEventListener("change", refresh);
      refresh();
      var m;
      function send(close) {
        if (!to.value.trim()) { m.msg("받는 사람을 넣으세요.", "red"); return false; }
        if (!title.value.trim()) { m.msg("제목을 넣으세요.", "red"); return false; }
        api().need_mail_token().then(function (t) {
          if (!t.ok) { m.msg(t.error, "red"); return; }
          return (t.need ? askToken() : Promise.resolve(true)).then(function (ok) {
            if (!ok) return;
            var form = { to: to.value, cc: cc.value, title: title.value, memo: memo.value, attach: attach.checked,
              attach_name: name.value };
            return api().send_email(form).then(function (r) {
              if (!r.ok) { m.msg(r.error, "red"); return; }
              close(true);
              var n = form.to.split(/[,;]/).filter(function (x) { return x.trim(); }).length;
              note("이메일 보내는 중… (받는 사람 " + n + "명, 최대 " + (emCfg().timeout || 30) + "초)", "muted");
              return U.poll(r.job).then(function (stj) {
                if (stj.state === "done") {
                  note(stj.value.toast, "green");
                  U.alert(stj.value.info, "이메일 보내기");
                } else {
                  note("이메일을 보내지 못했습니다.", "red");
                  U.alert(stj.error || "이메일을 보내지 못했습니다.", "이메일 보내기", "error");
                }
              });
            });
          });
        });
        return false;
      }
      m = U.modal({ title: "이메일 보내기", heading: "점검 결과를 이메일로 보냅니다", icon: "@", wide: true, escValue: null,
        body: [
          el("div", { class: "mail-grid" },
            el("b", { text: "받는 사람" }), to, el("span", { class: "muted small", text: "여러 명은 , 또는 ; 로 구분" }),
            el("b", { text: "참조" }), cc, el("span"),
            el("b", { text: "제목" }), title, el("span"),
            el("b", { text: "전할 말" }), memo, el("span")),
          el("div", { class: "muted small", style: "margin-top:8px", text: "보낼 본문 미리보기 (요약·IP 표는 점검 결과에서 만들어 표로 보냅니다)" }),
          preview,
          el("div", { class: "mail-attach" },
            el("label", { class: "check" }, attach, el("span", { text: "HTML 보고서 첨부" })),
            el("span", { class: "small", text: "파일 이름" }), name, el("span", { class: "muted small", text: "(" + d.attach_size + ")" })),
          d.attach_error ? el("div", { class: "red small", text: d.attach_error }) : null,
          d.note ? el("div", { class: "amber small", text: d.note }) : null,
          el("div", { class: "muted small", text: "제목·본문의 개인정보(토큰·주민번호·전화번호·카드번호·이메일 등)는 가리고 보냅니다." })],
        buttons: [
          { text: "본문 복사", onClick: function () { U.copy(preview.textContent); m.msg("본문을 복사했습니다.", "green"); return false; } },
          { text: "취소", value: null },
          { text: "보내기", cls: "pri", onClick: send }] });
    });
  }

  function open() {
    if (root.DetAI) return root.DetAI.before("mail", compose);
    return compose();
  }

  root.DetMail = { open: open };
})(window);
