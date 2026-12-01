/* 탐정냥 AI 분석 (결과 화면의 [AI 분석], 보고서 저장·메일 전 일괄 분석). 전역 DetAI.
 * 문구는 iptrace main_window.py (run_ai·_ai_ready·_ai_before·_ai_then)·dialogs.py (AiDialog·ProgressDialog) 원본 그대로.
 * 질문·결과 문구 중 길게 조합하는 것은 Python(ai_prepare·ai_pending·start_ai)이 만들어 준다.
 */
(function (root) {
  "use strict";
  var U = root.DetUI, el = U.el;

  function api() { return root.DetApp.api(); }
  function aiCfg() { var st = root.DetApp.st(); return (st && st.config.ai) || {}; }
  function note(t, c) { if (root.DetResult) root.DetResult.note(t, c); }
  function running(on, text) { if (root.DetResult) root.DetResult.setAiRunning(on, text); }

  function askKey(label) {
    return U.passwordDialog([{ key: "ai", label: label || "AI API 키" }], { title: "AI API 키", heading: "AI API 키를 입력하세요",
      note: "키는 프로그램을 끄면 지워집니다. 계속 쓰려면 [서버 설정] > AI 분석에서 [키 저장]을 켜세요." })
      .then(function (got) {
        if (!got) return false;
        return api().set_ai_key((got.ai || "").trim()).then(function (r) {
          if (!r.ok) { U.alert(r.error, "AI API 키", "error"); return false; }
          return true;
        });
      });
  }

  // 고른 IP 하나: 받은 분석이 있으면 보여 주고, 없으면 키·보내기 확인을 거쳐 보낸다 (원본 run_ai)
  function run(ip, force) {
    return api().ai_prepare(ip, !!force).then(function (p) {
      if (!p.ok) { U.alert(p.error, "AI 분석", "error"); return; }
      if (p.note) { showNote(ip); return; }
      var ready = p.need_key ? askKey(p.key_label) : Promise.resolve(true);
      return ready.then(function (ok) {
        if (!ok) return;
        var conf = p.need_key ? api().ai_prepare(ip, true) : Promise.resolve(p);
        return conf.then(function (p2) {
          if (!p2.ok) { U.alert(p2.error, "AI 분석", "error"); return; }
          var asked = p2.confirm ? U.confirm(p2.confirm.text, { title: "AI 분석", yes: "보내기" }).then(function (yes) {
            if (yes) api().confirm_ai_host(p2.confirm.host);
            return yes;
          }) : Promise.resolve(true);
          return asked.then(function (yes) {
            if (!yes) return;
            return api().start_ai([ip], "").then(function (r) {
              if (!r.ok) { U.alert(r.error, "AI 분석", "error"); return; }
              running(true, ip + " AI 분석 중… (최대 " + (p2.timeout || aiCfg().timeout) + "초)");
              return U.poll(r.job).then(function (stj) {
                running(false);
                var v = stj.value || {};
                if (stj.state === "done" && v.got && v.got.indexOf(ip) >= 0) {
                  note(ip + " AI 분석을 받았습니다. [보고서 저장]하면 보고서에도 들어갑니다.", "green");
                  return root.DetResult.reload().then(function () { showNote(ip); });
                }
                note("AI 분석 실패", "red");
                var err = stj.error || (v.failed && v.failed[0] && v.failed[0].error) || "";
                U.alert("AI 분석에 실패했습니다.\n\n" + err, "AI 분석", "error");
              });
            });
          });
        });
      });
    });
  }

  // AI 결과 보기 (원본 AiDialog): [보낸 내용 보기]↔[분석 결과 보기], [복사], [다시 분석], [닫기]
  function showNote(ip) {
    return api().ai_note(ip).then(function (n) {
      if (!n.ok) { U.alert(n.error, "AI 분석", "error"); return; }
      var showing = "answer";
      var box = el("div", { class: "ai-text", text: n.answer });
      var m;
      m = U.modal({ title: "AI 분석", heading: n.title, sub: n.sub, icon: "AI", wide: true, body: [box], escValue: null,
        buttons: [
          { text: "보낸 내용 보기", onClick: function (close, btn) {
            showing = showing === "answer" ? "prompt" : "answer";
            box.textContent = showing === "answer" ? n.answer : n.prompt;
            box.classList.toggle("mono", showing === "prompt");
            btn.textContent = showing === "prompt" ? "분석 결과 보기" : "보낸 내용 보기";
            return false;
          } },
          { text: "복사", onClick: function () { U.copy(box.textContent); m.msg("복사했습니다.", "green"); return false; } },
          { text: "다시 분석", onClick: function (close) { close(null); run(ip, true); } },
          { text: "닫기", cls: "pri", value: null }] });
    });
  }

  // 보고서 저장·이메일 전에: 아직 분석하지 않은 IP가 있으면 먼저 분석할지 묻는다 (원본 _ai_before)
  function before(mode, after, path) {
    return api().ai_pending(mode).then(function (p) {
      if (!p.ok) { U.alert(p.error, "AI 분석", "error"); return; }
      if (!p.count) return after();
      return U.ask3(p.message, { title: p.mode.title, yes: "예", no: "아니요" }).then(function (ans) {
        if (ans === null) return;
        if (ans === "no") return after();
        return api().ai_prepare(p.ips[0], true).then(function (pp) {
          if (!pp.ok) { U.alert(pp.error, "AI 분석", "error"); return; }
          return (pp.need_key ? askKey(pp.key_label) : Promise.resolve(true)).then(function (ok) {
            if (ok) return batch(p.ips, mode, p.mode, after, path, p.timeout);
          });
        });
      });
    });
  }

  // IP 들을 차례로 보내고, 받은 만큼 넣은 뒤 after() (원본 _ai_then). 진행 창: [중지]하면 받은 것까지 넣고 계속
  function batch(ips, mode, m, after, path, timeout) {
    return api().start_ai(ips, mode).then(function (r) {
      if (!r.ok) { U.alert(r.error, "AI 분석", "error"); return; }
      var act = m.act;
      var sub = (mode === "save" && path ? "다 받으면 " + path.split(/[\\/]/).pop() + " 파일로 저장합니다." : m.sub) +
        " IP 하나에 최대 " + (timeout || aiCfg().timeout) + "초 걸릴 수 있습니다.";
      var msg = el("span", { text: "준비 중…" });
      var clock = el("span", { class: "muted small" });
      var hint = el("div", { class: "muted small" });
      var dlg = U.modal({ title: m.title, heading: "AI 분석 후 " + act + " · IP " + ips.length + "개", sub: sub, icon: "AI",
        mid: true, body: [el("div", { class: "prog-line" }, msg, clock), hint], escValue: "stop",
        buttons: [{ text: "중지 (받은 것까지 넣고 " + act + ")", onClick: function (close, btn) {
          api().cancel_job(r.job);
          btn.textContent = "중지하는 중…";
          btn.disabled = true;
          hint.textContent = "지금 보낸 IP의 답을 받으면 멈춥니다.";
          hint.className = "amber small";
          return false;
        } }] });
      dlg.done.then(function (v) { if (v === "stop") api().cancel_job(r.job); });
      running(true, m.obj + "에 넣을 AI 분석 중… 0/" + ips.length + " (" + m.next + ")");
      return U.poll(r.job, function (stj) {
        clock.textContent = "경과 " + U.mmss(stj.elapsed_sec);
        var p = stj.progress || {};
        if (p.ip) {
          msg.textContent = p.index + "/" + p.total + " · " + p.ip + " 분석 중…";
          note(m.obj + "에 넣을 AI 분석 중… " + p.index + "/" + p.total + " · " + p.ip + " (" + m.next + ")", "muted");
        }
      }).then(function (stj) {
        dlg.close(null);
        running(false);
        return root.DetResult.reload().then(function () {
          if (stj.state !== "done") {
            return U.alert("AI 분석 중 오류: " + (stj.error || "") + "\n\nAI 내용 없이 " + m.go + ".", m.title, "error").then(after);
          }
          var v = stj.value;
          if (v.kind === "stopped") return U.alert(v.message, m.title).then(after);
          if (v.kind === "retry") {
            return U.ask3(v.message, { title: m.title, yes: "다시 시도", no: "AI 내용 없이 " + act }).then(function (ans) {
              if (ans === null) { note(v.none_text, "amber"); return; }
              if (ans === "yes") return batch(v.missed, mode, m, after, path, timeout);
              return after();
            });
          }
          return after();
        });
      });
    });
  }

  root.DetAI = { run: run, showNote: showNote, before: before };
})(window);
