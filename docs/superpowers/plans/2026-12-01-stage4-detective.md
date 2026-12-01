# 4단계 "탐정냥 이사" Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** iptrace 를 보안냥이 안의 탐정냥 고양이로 옮긴다. 점검 로직과 테스트를 옮기고, tkinter 화면은 napi 스타일 웹 화면으로 새로 만들고, CLI 는 `security-cats-cli.exe` 로 만든다. 홈에 탐정냥 브리핑이 뜨고, 예전 iptrace 데이터를 가져올 수 있다.

**Architecture:** iptrace `core/` 를 `seccats/cats/detective/core/` 로 **복사**해 import 만 바꾼다(`iptrace/` 폴더는 6단계까지 참고용). 데이터 폴더 안의 배치(`config/config.json`, `config/known_hosts`, `data/history.db`, `rules/signatures.json`, `logs/audit.log`)는 iptrace 와 같게 두고 기준 폴더만 `cat_dir("detective")` 로 바꾼다 → 설정의 상대 경로(`config/known_hosts`, `rules/signatures.json`, `out`)가 그대로 맞는다. tkinter 화면이 하던 일은 두 쪽으로 나눈다: **판단·문구 만들기는 Python**(`views.py`·`forms.py`, 테스트로 고정), **그리기는 JS**. 오래 걸리는 일(점검·연결 테스트·AI·메일)은 iptrace 처럼 **한 번에 하나만** 도는 작업 실행기(`jobs.py`)가 맡고, JS 는 냅냥 스캔처럼 `get_job` 으로 진행을 묻는다. 탐정냥 API 는 본체 `Api` 의 하위 객체 `detective` → `pywebview.api.detective.*`. SSH·서버 목록은 아직 iptrace 것을 그대로 쓴다(5단계에서 합침).

**Tech Stack:** Python 3.12, pywebview 6.2.1, paramiko, openpyxl, sqlite3, pytest, 바닐라 JS/CSS.

**Spec:** `docs/superpowers/specs/2026-11-26-security-cats-design.md` (5.3 탐정냥 화면, 6절 브리핑 규칙, 7절 감사 로그, 8절 CLI·데이터·가져오기, 9절 4단계). 기능 기준: iptrace GUI 소스 `iptrace/iptrace/gui/*.py` 와 `iptrace/screens/*.png`. 3단계 결과: `seccats/cats/sleepy/api.py`(작업·호스트 키 질문 패턴), `seccats/ui/js/shell.js`(`registerCat`, `SecCats.attention`).

## Global Constraints

- 저장소 `E:\workspace_claude\security-cats`, 작업 브랜치 `stage4/detective`. **`napi/`, `iptrace/` 폴더는 바꾸지 않는다**(복사해 오기만).
- iptrace 코어의 동작·문구는 바꾸지 않는다. 바꾸는 것은 import 경로, 데이터 기준 폴더, 이 계획이 정한 것뿐이다.
- **화면 문구는 iptrace GUI 원본 문구를 그대로 쓴다**(습니다체 포함). 각 Task 의 "원본" 줄이 가리키는 함수의 문자열을 옮긴다. iptrace 에 없던 새 문구(브리핑, 가져오기, 레일 알림)만 본체처럼 해요체.
- 탐정냥 데이터: `paths.BASE` = `seccats.paths.app_home() / "cats" / "detective"` (`%APPDATA%\security-cats\cats\detective\`). 그 안의 배치는 iptrace 와 같다.
- 예전 iptrace 데이터: 사용자가 고른 iptrace 폴더의 `config/config.json`, `config/known_hosts`, `data/history.db`, `rules/signatures.json` 만. **복사만 하고 원본은 건드리지 않는다.**
- JS API 이름: `pywebview.api.detective.<아래 "API 약속"의 이름>`. 모든 메서드는 `{"ok": true, ...}` 또는 `{"ok": false, "error": 문구}`(냅냥 `_safe` 와 같은 방식).
- 탐정냥 CSS 는 전부 `.detective` 아래(3단계 `.sleepy` 와 같은 가두기 규칙). 대화상자는 탐정냥 컨테이너에 붙인다. 탐정냥 화면이 숨어 있을 때 대화상자·알림이 뜨면 `SecCats.attention("detective", 문구)`.
- 테스트: 저장소 루트에서 bash 로 `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/Scripts/python -m pytest tests -q`.
- 공개 저장소: 커밋 전 `tools/scrub.py --map E:\workspace_claude\security-cats-scrub-map.json --check` 가 `clean`. 목 데이터·테스트에 실제 회사 정보 금지(주소는 `foo.bar`, 예시 IP 는 문서용 대역 `192.0.2.0/24`·`198.51.100.0/24`·`203.0.113.0/24`).
- 텍스트 파일 `.txt` 금지(DRM). 개발 세션에서 exe·Edge·WebView2 실행 금지(빌드만, 화면은 목 UI 를 브라우저 창에서).
- 커밋 메시지 끝 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. push·`main` 병합은 사용자 승인 후.

## 이 계획이 정한 것 (사용자 확인용)

1. **화면 테마 전환은 옮기지 않는다.** 본체에 어두운 화면이 아직 없어서, 탐정냥만 어두워지면 어색하다. 설정 파일의 `general.theme` 값은 그대로 둔다(검증도 그대로).
2. **창을 닫을 때 묻지 않는다.** 본체에는 닫기 확인이 없다. 닫으면 진행 중인 작업을 멈춘다(`_shutdown`). "저장하지 않은 결과" 확인은 새 점검을 시작할 때만 한다(iptrace 와 같음).
3. **달력은 브라우저 기본 날짜 고르기**(`<input type=date>` + `showPicker()`)를 쓴다. 고른 날짜에 지금 적힌 시각을 유지하는 규칙은 iptrace 와 같다.
4. **보고서·메일의 "IPtrace" 이름은 그대로**(파일 이름 `IPtrace_점검결과_…`, 메일 제목 앞말 기본값 `[IPtrace]`). 받는 쪽이 알아보는 이름이라 바꾸지 않는다. 설정에서 제목 앞말은 바꿀 수 있다.
5. **CLI 의 `doctor`** 는 "화면(tkinter)" 대신 "화면(WebView2)" 을 확인한다. "소스 파일 버전" 확인은 탐정냥 패키지 파일(`seccats/cats/detective/**/*.py`)을 대상으로 그대로 둔다.
6. **가져오기는 탐정냥이 비어 있을 때만**(서버 0대, 점검 이력 0건). 탐정냥은 처음 열 때 기본 설정 파일을 만들기 때문에 "있는 파일은 건너뜀"(냅냥 방식)으로는 설정을 가져올 수 없다. 비어 있으면 설정·호스트 키·이력을 바꿔 넣고, 규칙 파일은 가져온 쪽이 더 새 버전일 때만 바꾼다.
7. **AI 키·메일 토큰 저장값**(Windows 계정 암호화)은 그대로 복사하고, 이 PC 에서 풀리지 않으면 "다시 입력해 주세요" 안내를 띄운다.

## Review Focus

1. **숨은 탐정냥의 호스트 키 질문**: 홈을 보는 동안 점검 중 처음 보는 서버가 나오면 레일 표시 + 알림이 떠야 하고, 5분 동안 답이 없으면 그 서버만 실패(`HostKeyRejected` 문구)하고 나머지는 계속된다 → Task 4 `test_prompt_times_out_as_rejected`, Task 8 목 UI 확인.
2. **같은 비밀번호로 다시 접속(계정 잠김)**: 인증에 실패한 비밀번호를 다시 넣으면 막고, 연결 테스트·점검·다시 점검 모두 같은 기억을 쓴다 → Task 4·5 테스트.
3. **큰 결과**: 의심 IP 줄이 수만 줄이어도 화면 응답이 작아야 한다 → `get_ip` 는 최대 500줄 + `more`, `get_result` 는 IP 요약만(Task 6 `test_ip_logs_capped_at_500`).
4. **작업 겹치기**: 점검 중에 AI·메일·연결 테스트·두 번째 점검을 누르면 거절된다(iptrace 의 `busy`) → Task 4 `test_second_job_is_refused`.
5. **이미 쓰던 탐정냥에 가져오기**: 서버나 이력이 있으면 아무것도 덮어쓰지 않는다 → Task 3 `test_import_refuses_when_not_empty`.

---

## API 약속 (`pywebview.api.detective`)

Python(`seccats/cats/detective/api.py`)과 JS·목 API(`seccats/ui/cats/detective/js/mock-api.js`)가 같이 따르는 이름과 모양. 아래에 없는 키를 JS 가 기대하면 안 된다. "원본"은 같은 일을 하던 iptrace GUI 함수.

**상태·설정** (Task 5·6)
- `get_state()` → `{version, config, servers:[{name,host,port,user,auth}], has_ai_key, has_mail_token, rules:{count,version}|{error}, busy:종류|null, has_result, unsaved, data_dir}`. `config` 의 `ai.key_saved`·`email.token_saved` 는 값 대신 `true/false`.
- `save_config(draft, secrets)` — `secrets = {passwords:{password_key: pw}, ai_key, ai_save, mail_token, mail_save}`. 숫자 칸은 문자열로 와도 `forms.coerce_numbers` 가 바꾼다(숫자가 아니면 문자열 그대로 두어 검증이 잡게). 오류면 `{ok:false, error:"저장하지 못했습니다.", errors:[최대 10개]}`. 원본 `settings_page.save`(L211)·`collect`(L119).
- `new_server(draft, after)` → `{server, index, message}`. `after` 가 없으면 `webNN`, 있으면 "같은 서버에 계정 추가" 규칙. 원본 `add_server`·`add_account`(L461·L471).
- `signature_info(path)`, `format_help()` → `{help, examples}`, `try_format(pattern, sample)` → `{line, level:"ok"|"warn"|"fail"}`, `auto_format(sample, formats)` → `{name, pattern}`. 원본 `FormatDialog`(L830). (Task 6)
- `pick_folder(title)`, `pick_key_file()`, `pick_signature_file()` → `{path}`(취소면 `{ok:false, path:null}`).

**점검** (Task 5)
- `parse_iocs(text, include_private, selected, local)` → `{count, dup, excluded, errors, error_lines:[줄번호], message, message_level:"error"|"warn"|"", issues:[{line,value,reason,kind}], hint}`. `hint` 가 `""` 이면 [점검 시작] 가능. 원본 `validate`(L353)·`refresh_start_state`(L380)·`show_ioc_issues`(L525).
- `read_ioc_file()` → `{text}`. 원본 `load_ioc_file`(L501).
- `period(kind, start_text, end_text, local)` → `{label, start, end}` 또는 `{ok:false, error}`. `custom_prefill(prev_kind)` → `{start_text, end_text}`, `tidy_when(text, end)` → `{text}`. 원본 `update_period`(L448)·`_on_period_pick`(L437)·`_tidy_when`(L414).
- `local_folder()` → `{path, sources:[이름]}`. 원본 `local_sources`(L482).
- `missing_passwords(names, draft=None)` → `{items:[{key,label}]}`, `set_passwords(values)`. 원본 `ask_passwords`(L610).
- `start_check(form)` — `form = {iocs_text, include_private, period, start_text, end_text, servers:[이름], local_folder, retry:[이름]|null}` → `{job}`. 원본 `start_check`(L553).
- `get_job(job)` → `{kind, state:"running"|"done"|"error"|"cancelled", elapsed_sec, prompt:{id,server,host,key_type,fingerprint}|null, progress, value, error}`.
  - 점검 `progress = {meta, total_pct, remaining_sec|null, servers:[{name,pct,text,state:"wait"|"run"|"done"|"fail"}], matched_lines}` (원본 `on_event` L646, `_update_running` L733).
  - 점검 `value = {ip_count, duration, accessed, with_404, with_500, danger, failed:[{name,reason}], parse_lines, parse_in_result}` (원본 `DoneDialog`).
- `answer_hostkey(job, prompt_id, trust)`, `cancel_job(job)`.

**결과·보고서** (Task 6)
- `get_result(server)` → `{header, cards:{iocs,accessed,with_404,with_500,danger}, servers:[{name,state,detail,ok}], parse_banner, coverage, rows:[{ip,grade,requests,c2xx,c3xx,c4xx,c404,c5xx,c500,verdict,accessed,ai,matched_ips}], server_names, unsaved, ai_enabled, email_enabled, first_ip}`. `server` 가 서버 이름이면 그 서버 기록만 다시 요약. 원본 `build_result`(L766)·`current_summaries`(L758).
- `get_ip(ip, server, status)` → `{head:{ip,grade,servers_text,seen_text,found_text}, verdict, accessed, status_counts, logs:[{time,server,where,method,status,size,tags,url,raw,kind}], more}`. 최대 500줄. 원본 `fill_detail`(L966).
- `parse_errors()` → `{title, subtitle, rows:[{server,where,raw,red}], copy_text}`. 원본 `show_parse_errors`(L1099).
- `copy_logs(ip, server, status)` → `{text, count}`, `reply_text()` → `{text}`. 원본 `copy_logs`(L1318)·`copy_reply`(L1314).
- `save_report()` → 저장 창(HTML/Excel) → `{path, kind, note}`. 원본 `save_report`(L1332)·`_write_report`(L1455). `open_path(path, folder)`.
- `start_connection_test(names, draft_server=None, draft=None)` → `{job}`, `value = [{name, host, ok, text, paths:[{path, files, fmt, matched, total, recommend:{name,matched,total}|null}]}]`. 원본 `run_connection_test`(settings_page L21)·`render_test`(L349).

**AI·메일** (Task 7)
- `ai_prepare(ip, force)` → `{note|null, need_key, confirm:{host,lines,groups,masked}|null}`, `set_ai_key(key)`, `confirm_ai_host(host)`, `ai_note(ip)` → `{answer, prompt, sub}`. 원본 `run_ai`(L1187)·`AiDialog`.
- `ai_pending(mode)` → `{count, preview, analyzed, host, max_lines, masked}`, `start_ai(ips)` → `{job}`, 진행 `{index,total,ip}`, `value = {received, failed:[{ip,error}], timeout_hint}`. 원본 `_ai_before`(L1350)·`_ai_then`(L1381).
- `test_ai(ai_draft, key)` → `{job}`, `value = {line, ok}`.
- `email_draft()` → `{to, cc, title, memo, attach_name, attach_size, attach_error, pending_ai}`, `email_preview(memo, attach_name, attach)` → `{text}`, `need_mail_token()` → `{need}`, `set_mail_token(token)`, `send_email(form)` → `{job}`, `value = {n_to, n_cc, attached, status, tr_no, ord_no}`. 원본 `email_report`(L1246)·`_email_compose`(L1256)·`EmailDialog`.
- `send_test_mail(email_draft, sender, to, token)` → `{job}`. 원본 `test_mail`(L735).

**이력·가져오기** (Task 3·6)
- `list_history(q)` → `{info, rows:[{id, started, ip_text, result_text, review}]}`, `get_history(id)` → 상세(원본 `history_page.show_detail` L102 의 모든 줄), `save_review(id, review, memo)`, `delete_history(id)`.
- `import_iptrace()` → 폴더 고르기 → `{copied, replaced_rules, secrets_note}`.

---

### Task 1: iptrace 코어·테스트·규칙 옮기기

**Files:**
- Create: `seccats/cats/detective/__init__.py`, `paths.py`, `core/` (iptrace `iptrace/iptrace/core/*.py` 전부 복사), `rules/signatures.json`, `manifest.py`
- Delete: `seccats/cats/detective.py` (내용은 `__init__.py` 로)
- Modify: `seccats/paths.py` (`app_home()` 추가)
- Create: `tools/make_detective_manifest.py` (iptrace `tools/make_manifest.py` 를 고침)
- Create: `tests/detective/__init__.py`, `tests/detective/conftest.py`, `tests/detective/fixtures/` 와 iptrace 테스트 복사. 빼는 것: `test_gui_settings.py` 전체(Task 5·6 에서 바꿔 씀), `test_collector_cli_config.py::test_startup_error_is_logged_and_shown`(iptrace `main.py` 시작 오류 창 — 본체 `startlog` 가 대신함), `test_integrity.py::test_doctor_finds_half_copied_file` 와 `test_collector_cli_config.py::test_doctor_runs_without_config`(Task 2 로)

**Interfaces:**
- Produces:
  - `seccats.paths.app_home() -> Path` — `app_dir()` 와 같은 위치를 **만들지 않고** 돌려준다. `app_dir()` 는 `app_home()` 을 써서 만든다.
  - `seccats.cats.detective`: `__version__`(= `seccats.__version__`), `APP_NAME = "보안냥이"`, `CAT = CatInfo("detective", "탐정냥", "침해의심 IP 점검", "iptrace.exe", briefing=lambda ctx: [])`. `__version__`·`APP_NAME` 은 다른 import 보다 먼저 정의(코어의 `from .. import __version__` 순환 방지).
  - `seccats.cats.detective.paths`: iptrace 와 같은 이름 — `BASE`, `CONFIG_DIR`, `CONFIG_FILE`, `KNOWN_HOSTS`, `RULES_DIR`, `LOGS_DIR`, `OUT_DIR`, `resolve(p)`, `bundled_dir()`, `ensure_runtime_files()`. `BASE = app_home()/"cats"/"detective"`(import 때 폴더를 만들지 않음), `bundled_dir()` = 이 패키지 폴더(`rules/signatures.json` 이 그 아래).
  - `core/integrity.py`: `ROOT` = 저장소 루트(`Path(__file__).resolve().parents[4]`), `MANIFEST_FILE = "seccats/cats/detective/manifest.py"`, `EXTRA_FILES = ()`, `source_files()` 는 `seccats/cats/detective/**/*.py`(manifest 제외), `module_name("seccats/cats/detective/core/report.py") == "seccats.cats.detective.core.report"`. `build_manifest` 의 이름 확인 대상도 `seccats/cats/detective/` 아래.
  - import 바꾸기 규칙: `iptrace.core` → `seccats.cats.detective.core`, `from iptrace import X` → `from seccats.cats.detective import X`, 테스트의 `from conftest import` → `from tests.detective.conftest import`, conftest 의 `sys.path.insert` 삭제. 테스트 단언 속 모듈 이름 문자열도 같은 규칙(`"iptrace.core.report"` → `"seccats.cats.detective.core.report"`).

- [ ] **Step 1: 기준 수** — `cd iptrace && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 ../.venv/Scripts/python -m pytest -q --ignore=tests/test_gui_settings.py --deselect tests/test_collector_cli_config.py::test_startup_error_is_logged_and_shown --deselect tests/test_integrity.py::test_doctor_finds_half_copied_file --deselect tests/test_collector_cli_config.py::test_doctor_runs_without_config 2>&1 | tail -1` → `107 passed` 예상. 적어 둔다.
- [ ] **Step 2: 복사·바꾸기** (스크립트는 scratchpad 에). `git grep -n "from iptrace\|import iptrace" -- seccats tests` 가 비어야 한다.
- [ ] **Step 3: manifest** — `.venv/Scripts/python tools/make_detective_manifest.py` → `seccats/cats/detective/manifest.py`.
- [ ] **Step 4: 테스트** — tests 전체. Expected: 3단계 810 + Step 1 의 수, 실패 0. `tests/test_contract.py` 의 등록 고양이 테스트가 그대로 통과(탐정냥 브리핑은 아직 빈 목록).
- [ ] **Step 5: Commit** — `feat(detective): iptrace 코어·테스트·규칙을 탐정냥으로 옮기기`

---

### Task 2: CLI 를 `security-cats-cli` 로

**Files:**
- Create: `seccats/cats/detective/cli.py` (iptrace `cli.py`), `seccats/cli.py`, `scripts/seccats_cli_launcher.py`, `security-cats-cli.spec`
- Modify: `scripts/build.ps1` (두 spec 을 차례로 빌드하고 두 exe 크기 출력)
- Test: `tests/detective/test_cli_doctor.py` (Task 1 에서 뺀 두 테스트를 바꿔 넣음)

**Interfaces:**
- Produces:
  - `seccats.cli.main(argv=None) -> int` = `seccats.cats.detective.cli.main`. `python -m seccats.cli` 로 실행(`if __name__ == "__main__": sys.exit(main())`). 명령·옵션·종료 코드(0/1/2/3)는 iptrace 와 같다. `argparse` 의 `prog="security-cats-cli"`.
  - `doctor` 바꾼 점 두 가지: "화면(tkinter)" → `check("화면(WebView2)", …)` — `seccats.__main__.webview2_version()` 이 `None` 이면 `RuntimeError("WebView2 런타임이 없습니다")`, 있으면 `"WebView2 {버전}"`. DRM 검사의 exe 기준 폴더는 `sys._MEIPASS`. "소스 파일 버전"의 안내 문구 속 `python -m iptrace doctor` → `python -m seccats.cli doctor`.
  - `security-cats-cli.spec`: onefile, `console=True`, 진입 `scripts/seccats_cli_launcher.py`, datas `seccats/cats/detective/rules`, excludes `webview`, `tkinter`, `pytest`, `setuptools`(DRM `.txt` 때문에 `.dist-info/*.txt` 는 빼기 — iptrace spec 의 `a.datas` 거르기와 같게), hookspath 는 `security-cats.spec` 과 같은 방식.
- 테스트 바꾸기:
  - `test_doctor_runs_without_config` → `"[정상] 화면(tkinter)"` 단언을 `"화면(WebView2)" in out` 로(정상/문제는 PC 따라 다름).
  - `test_doctor_finds_half_copied_file` → `seccats` 폴더 전체를 tmp 로 복사하고 `python -m seccats.cli -c c.json doctor` 를 그 폴더에서 실행. 경로 단언은 `seccats/cats/detective/core/report.py`, `seccats.cats.detective.core.report`, `배포본 목록(seccats/cats/detective/manifest.py)이 없어`.

- [ ] **Step 1: 테스트 쓰기** (위 두 개 + `test_cli_prog_name` → `--help` 출력에 `security-cats-cli`)
- [ ] **Step 2: 실패 확인** · **Step 3: 구현** · **Step 4: 통과 확인**(tests 전체, manifest 다시 만들기 포함)
- [ ] **Step 5: Commit** — `feat(detective): CLI 를 security-cats-cli 로 (doctor 는 WebView2 확인)`

---

### Task 3: 탐정냥 브리핑과 예전 iptrace 데이터 가져오기

**Files:**
- Create: `seccats/cats/detective/briefing.py`, `seccats/cats/detective/legacy.py`
- Modify: `seccats/cats/detective/__init__.py` (CAT 의 briefing)
- Test: `tests/detective/test_briefing.py`, `tests/detective/test_legacy.py`

**Interfaces:**
- Consumes: `core.history` 의 `SCHEMA`·`_decode`·`REVIEW_STATES`, 본체 `BriefItem`·`CatContext`
- Produces:
  - `briefing.detective_briefing(ctx: CatContext) -> list[BriefItem]` — `ctx.data_dir/"data"/"history.db"` 를 **읽기 전용**(`sqlite3.connect("file:…?mode=ro", uri=True)`)으로 연다. 파일이 없으면 `[]`(만들지 않는다). 점검 이력 전체(기간 제한 없음)를 최근 순으로:
    - 검토 `조치 필요` → `action`, title `조치가 필요한 점검이에요`, detail = 메모 첫 줄(없으면 `IP {n}개 점검`)
    - 검토 `검토 전` + `counts["danger"] > 0` → `action`, title `위험 IP {danger}개가 나왔어요`, detail `검토 전 · IP {n}개 점검`
    - 위 둘: source `{MM/DD HH:MM} 점검`(started 기준), target `history/{id}`
    - 그 밖의 `검토 전` 이 k>0 건 → `review` 한 줄, title `검토 전 점검 {k}건`, detail `점검 이력에서 확인 완료로 바꿔 주세요`, source `점검 이력`, target `history`
    - DB 를 읽다 실패하면 `logging.getLogger("seccats")` 경고 후 `[]`.
  - `legacy.import_iptrace(src: Path, base: Path) -> dict` → `{"copied": [이름], "replaced_rules": bool, "secrets_note": str}`
    - `src/"config"/"config.json"` 이 없으면 `ConfigError("iptrace 폴더가 아니에요: {src} (config\\config.json 이 없어요)")`
    - `base` 에 서버가 1대 이상이거나 이력이 1건 이상이면 `ConfigError("탐정냥에 이미 서버나 점검 이력이 있어서 가져오지 않았어요")` — 아무것도 쓰지 않는다
    - `config/config.json`, `config/known_hosts`, `data/history.db` 를 바꿔 넣는다(파일마다 `.part` 에 다 쓴 뒤 `os.replace`, 원본 없는 파일은 건너뜀)
    - `rules/signatures.json` 은 가져온 쪽 `version` 이 더 클 때만 바꾸고, 지금 파일은 `signatures.json.bak-{예전 버전}` 으로 남김(`paths.ensure_runtime_files` 와 같은 비교)
    - 가져온 설정의 `ai.key_saved`·`email.token_saved` 가 있는데 `core.ai.unprotect` 가 실패하면 `secrets_note = "AI 키·메일 토큰은 이 PC 에서 풀 수 없어요. 설정에서 다시 입력해 주세요."`, 아니면 `""`
  - `DetectiveApi.import_iptrace()`(Task 5 의 API 에 붙인다): `pick_folder("iptrace 폴더 선택 (iptrace.exe 가 있던 폴더)")` → `import_iptrace(path, paths.BASE)`.

- [ ] **Step 1: 테스트 쓰기**
  - `test_briefing.py`: `history.save_result` 로 이력을 만든 뒤(conftest 의 `_db_path` 바꾸기 사용) →
    - `test_no_db_means_no_items_and_no_file`
    - `test_action_needed_review_is_action_with_memo`
    - `test_unreviewed_danger_is_action`
    - `test_other_unreviewed_grouped_as_one_review` (`검토 전 점검 2건`)
    - `test_confirmed_checks_disappear`
    - `test_source_and_target` (`11/19 14:05 점검`, `history/3`)
    - `test_registered_cat_uses_detective_briefing`
  - `test_legacy.py`:
    - `test_import_copies_and_keeps_source` (원본 바이트 그대로)
    - `test_import_refuses_when_not_empty` (서버 있음 / 이력 있음 각각, 대상 파일 그대로)
    - `test_newer_rules_replace_with_backup`, `test_older_rules_kept`
    - `test_not_an_iptrace_folder`
    - `test_unreadable_secrets_note` (`ai.unprotect` 를 실패하게 바꿔서)
- [ ] **Step 2: 실패 확인** · **Step 3: 구현** · **Step 4: 통과 확인**
- [ ] **Step 5: Commit** — `feat(detective): 탐정냥 브리핑과 iptrace 데이터 가져오기`

---

### Task 4: 작업 실행기와 메모리 비밀

**Files:**
- Create: `seccats/cats/detective/jobs.py`, `seccats/cats/detective/session.py`
- Test: `tests/detective/test_jobs.py`, `tests/detective/test_session.py`

**Interfaces:**
- Produces:
  - `jobs.Busy(Exception)` — 문구 `진행 중인 작업이 끝나면 할 수 있습니다.`
  - `jobs.JobRunner(hostkey_timeout: float = 300.0)`:
    - `start(kind: str, fn: Callable[[Job], Any]) -> str` — 하나가 돌고 있으면 `Busy`. `fn` 은 데몬 스레드에서 돈다.
    - `Job`: `id`, `kind`, `cancel: threading.Event`(매번 새로), `progress: dict`(fn 이 고침, 잠금 아래), `ask_host(server, host, key_type, fingerprint) -> bool` (질문을 걸어 두고 답을 기다림; 시간이 지나면 `False`).
    - `status(job_id) -> dict` — API 약속의 `get_job` 모양(`value`·`error` 포함). fn 이 `engine.Cancelled` 를 던지면 `state="cancelled"`, 그 밖의 예외는 `state="error"`, `error=str(e)`.
    - `answer(job_id, prompt_id, trust)`, `cancel(job_id)`, `busy() -> str | None`, `shutdown()`(취소 + 걸린 질문 모두 거절).
  - `session.Session`:
    - `passwords: dict[key, pw]`, `failed: set[sha256]`, `ai_key: str`, `mail_token: str`, `ai_hosts: set[str]`
    - `password_for(key) -> str` — 실패했던 비밀번호면 `""`
    - `mark_failed(key, pw)` — 해시 기억 + 지움
    - `set_passwords(values: dict) -> None` — 순서대로 검사, 첫 오류에서 `ValueError`(문구는 iptrace `ask_passwords` 그대로): 빈 값 `비밀번호를 입력하세요.`, 실패했던 값 `방금 인증에 실패한 비밀번호와 같습니다.\n여러 번 틀리면 계정이 잠기므로 같은 비밀번호로는 다시 접속하지 않습니다.\n\n{키들}`, 한글 등 ASCII 아님 `영문·숫자·기호만 입력할 수 있습니다. 한/영 키를 확인하세요.`
    - `check_ascii(value: str) -> None` — 비ASCII 면 같은 `ValueError`(AI 키·메일 토큰에도 씀)

- [ ] **Step 1: 테스트 쓰기**
  - `test_jobs.py`:
    - `test_job_runs_and_returns_value`
    - `test_second_job_is_refused`
    - `test_cancel_marks_cancelled` (fn 이 `cancel` 을 보고 `Cancelled` 를 던짐)
    - `test_error_is_reported`
    - `test_prompt_round_trip` (스레드에서 `ask_host` → `status().prompt` → `answer(trust=True)` → `True`)
    - `test_prompt_times_out_as_rejected` (`hostkey_timeout=0.05`)
    - `test_shutdown_rejects_prompt_and_cancels`
  - `test_session.py` (원본 `test_failed_password_is_not_reused`·`test_password_fields_take_ascii_only` 의 규칙):
    - `test_failed_password_is_not_reused`
    - `test_empty_password_rejected`
    - `test_new_password_accepted_after_failure`
    - `test_non_ascii_rejected`
    - `test_password_key_changes_with_user` (`config.password_key` 를 씀)
- [ ] **Step 2: 실패 확인** · **Step 3: 구현** · **Step 4: 통과 확인**
- [ ] **Step 5: Commit** — `feat(detective): 한 번에 하나 도는 작업 실행기와 메모리 비밀`

---

### Task 5: 탐정냥 API — 설정과 점검 흐름

**Files:**
- Create: `seccats/cats/detective/api.py`, `seccats/cats/detective/forms.py`, `seccats/cats/detective/views.py`
- Modify: `seccats/api.py` (`self.detective`), `tests/test_api.py`
- Test: `tests/detective/test_forms.py`, `tests/detective/test_views_check.py`, `tests/detective/test_api_check.py`

**Interfaces:**
- Consumes: Task 4 `JobRunner`·`Session`, 코어 `config`·`ioc`·`engine`·`history`·`audit`
- Produces:
  - `DetectiveApi(config_path=None, runner=None, session=None, dialogs=None, now=None)` — `dialogs` 는 `{open_file, save_file, pick_folder}` 바꿔 끼우기(냅냥 `Api` 의 `open_file`/`save_file` 와 같은 목적), `now` 는 기간 계산용. 생성 때 `paths.ensure_runtime_files()`. 공개 메서드는 API 약속의 "상태·설정"·"점검" 묶음 + `import_iptrace`. 내부 상태(`_result`, `_unsaved`, `_ioc_res`, `_run_passwords`)는 `_` 로 시작. `_shutdown()` → `runner.shutdown()`.
  - 본체: `seccats.api.Api(..., detective=None)` → 공개 속성 `['detective', 'sleepy']`, `_shutdown` 이 둘 다 부름.
  - `forms.coerce_numbers(draft) -> dict` — 원본이 숫자로 저장하던 칸(`detect.scan_404_threshold`, `ssh.connect_timeout/command_timeout/server_timeout/max_lines_per_file/workers`, `ai.max_lines/timeout`, `email.timeout`, 서버 `port`)만 바꾼다.
  - `forms.new_server(draft, after: str | None) -> tuple[dict, int, str]` — 원본 `add_server`/`add_account` 와 같은 이름 규칙·위치·메시지.
  - `forms.apply_secrets(cfg, secrets, session) -> None` — 원본 `collect` 의 키·토큰 규칙(입력하면 메모리에, 저장 체크면 `ai.protect`, 체크 해제면 저장값 비움), 서버 비밀번호는 `session.passwords[password_key]` 로만.
  - `views.ioc_view(res, include_private, selected, total_servers, local) -> dict` — `parse_iocs` 의 값. `hint` 우선순위는 원본 `refresh_start_state`.
  - `views.period_view(kind, start, end, now) -> dict`, `views.progress(event, state) -> None`(점검 진행 dict 고치기; `server_done` 문구에서 서버 이름 앞부분 빼기), `views.done_view(result) -> dict`.
  - `start_check` 의 일(원본 `start_check`·`on_done`): 요청 만들기 → `runner.start("check", fn)`; fn 안에서 `engine.run_check(req, cfg, on_event, cancel, on_unknown_host=job.ask_host)`; `server_failed` 에 "인증 실패" 가 있으면 `session.mark_failed`; 끝나면 다시 점검이면 `engine.merge_retry`(같은 `history_id`), `history.save_result(result, audit._user())`, `_unsaved = True`. 이력 저장 실패는 `value.history_error = "점검 이력을 저장하지 못했습니다: {e}"`.

- [ ] **Step 1: 테스트 쓰기** (원본 `test_gui_settings.py` 규칙을 옮긴 것은 이름 끝에 원본 이름을 주석으로)
  - `test_forms.py`:
    - `test_coerce_numbers_keeps_bad_strings` (`general_page_saves_load_limits`)
    - `test_new_server_name_webNN`, `test_add_account_keeps_full_name` (M-web01-api → -2 → -3, 주소 복사, 계정 비움)
    - `test_apply_secrets_protects_ai_key_and_mail_token` (평문이 설정에 없음, `unprotect` 로 되돌아옴; `ai_settings_tab_saves_and_encrypts_key`·`email_tab_and_send_report` 의 저장 부분)
    - `test_server_password_only_in_memory`
  - `test_views_check.py`:
    - `test_hint_order` (빈 입력 `침해의심 IP를 입력하세요.`, 사설 2개 `IP 2개가 모두 사설·자사 대역이라 제외됨…`, include_private 면 `""`, 선택 0대 `대상 서버를 하나 이상 선택하세요.`, 서버 0대 `[서버 설정] 탭에서…`; `start_button_explains_why_disabled`)
    - `test_error_and_warning_message`
    - `test_period_labels_and_errors` (today/yesterday/7/custom, 7일 넘음 `최대`, 로컬은 제한 없음)
    - `test_custom_prefill_and_tidy` (`custom_period_prefill_tidy_and_calendar`: 7일 범위에서 채우고 끝 23:59, `어제` → 어제 00:00, 못 읽는 글은 그대로)
    - `test_progress_text_does_not_repeat_server_name`
    - `test_done_view_counts_failed_and_parse_lines`
  - `test_api_check.py` (가짜 엔진: `monkeypatch` 로 `engine.run_check` 바꿈 + 로컬 폴더 점검은 진짜 엔진·`fixtures/access_sample.log`):
    - `test_get_state_hides_saved_secrets`
    - `test_save_config_validation_errors` (빈 받는 사람, Anthropic 모델 없음 `모델 이름`, 잘못된 주소 `http://`)
    - `test_save_config_round_trip_servers_and_logs` (`add_servers_and_save`·`log_paths_with_their_own_formats`: 빈 줄은 빠짐, `logs`·`log_paths` 저장)
    - `test_local_folder_check_end_to_end` (로컬 폴더 → 작업 끝 → `value`·이력 1건·`unsaved`)
    - `test_retry_merges_into_same_history_row`
    - `test_auth_failure_forgets_password`
    - `test_check_while_busy_is_refused`
    - `test_check_methods_exist` (API 약속 "점검" 묶음 이름 + `get_state`·`save_config`·`new_server`·`pick_folder`·`pick_key_file`·`pick_signature_file`·`import_iptrace` 가 모두 있음. 정확한 전체 비교는 Task 7)
  - `tests/test_api.py`: 공개 속성 `['detective', 'sleepy']`, `_shutdown` 이 detective 도 부름
- [ ] **Step 2: 실패 확인** · **Step 3: 구현** · **Step 4: 통과 확인**(tests 전체)
- [ ] **Step 5: Commit** — `feat(detective): 탐정냥 API — 설정과 점검 흐름`

---

### Task 6: 탐정냥 API — 결과·보고서·이력·형식·연결 테스트

**Files:**
- Modify: `seccats/cats/detective/api.py`, `views.py`, `forms.py`
- Test: `tests/detective/test_views_result.py`, `tests/detective/test_api_result.py`

**Interfaces:**
- Produces: API 약속의 "결과·보고서" 묶음, "이력" 의 네 메서드, `signature_info`·`format_help`·`try_format`·`auto_format`.
  - `views.result_view(result, server, cfg) -> dict`, `views.ip_view(result, ip, server, status, cfg) -> dict`(로그 최대 500, 상태 필터 이름은 원본 `STATUS_FILTERS`), `views.parse_errors_view(result) -> dict`, `views.history_rows(checks, q, ip_history) -> dict`, `views.history_detail(check) -> dict`.
  - `forms.try_format(pattern, sample) -> dict`, `forms.auto_format(sample, cfg) -> dict` — 원본 `FormatDialog.test`/`auto` 의 문구. (이름에 `test_` 를 쓰지 않는다: 테스트 파일에서 import 하면 pytest 가 테스트로 모은다.)
  - `save_report`: 저장 폴더 `paths.resolve(general.save_dir or "out")`(만들어서), 기본 이름 `report.default_filename`, `report.save(result, path, mask=cfg["report"]["mask_query"], ioc_result=_ioc_res)`, `audit.log_save`, `_unsaved = False`. `PermissionError` 문구는 원본 그대로. openpyxl 이 없어 CSV 로 저장되면 `note` 에 원본 안내.
  - `start_connection_test`: 원본 `run_connection_test` 를 작업 실행기에서. 인증 실패면 `session.mark_failed` 하고 줄 끝에 ` · 새 비밀번호를 입력할 때까지 이 계정으로 다시 접속하지 않습니다`.

- [ ] **Step 1: 테스트 쓰기**
  - `test_views_result.py` (Task 5 의 로컬 폴더 점검 결과를 고정 데이터로):
    - `test_cards_and_rows`
    - `test_server_filter_resummarizes`
    - `test_parse_banner_and_rows_mark_suspect_lines_red` (`parse_failure_warning_and_long_names`)
    - `test_ip_logs_capped_at_500`
    - `test_status_filter_counts_and_unparsed_kind`
    - `test_history_info_line_with_ip_search`
    - `test_history_detail_lines`
  - `test_api_result.py`:
    - `test_save_report_html_and_xlsx_logs_audit` (가짜 저장 창)
    - `test_save_report_permission_error_message`
    - `test_copy_logs_tsv_and_reply_text`
    - `test_review_save_and_delete`
    - `test_try_format_one_line_matches` (`format_dialog_adds_new_format`: 예시 + 샘플 → `1/1줄 일치`, `IP=`)
    - `test_auto_format_no_match_message`
    - `test_connection_test_auth_failure_marks_password` (가짜 `SshSource`)
    - `test_ssh_check_end_to_end_through_api` (`tests/detective/test_ssh_mock.py` 의 가짜 SSH 서버로: `start_check` → 호스트 키 질문 → `answer_hostkey(trust)` → 진행 → 결과 → `save_report` → 이력 1건. 스펙 9절 4단계 완료 기준)
- [ ] **Step 2: 실패 확인** · **Step 3: 구현** · **Step 4: 통과 확인**
- [ ] **Step 5: Commit** — `feat(detective): 탐정냥 API — 결과·보고서·이력·형식·연결 테스트`

---

### Task 7: 탐정냥 API — AI 분석과 메일

**Files:**
- Modify: `seccats/cats/detective/api.py`
- Test: `tests/detective/test_api_ai_mail.py`

**Interfaces:**
- Produces: API 약속의 "AI·메일" 묶음. 규칙은 원본 그대로:
  - 키: 메모리 키 → 없으면 `ai.unprotect(key_saved)`(실패 문구 원본) → 그래도 없고 `key_header` 가 있으면 `need_key`.
  - 보내기 확인은 실행 동안 주소(host)마다 한 번(`session.ai_hosts`).
  - `start_ai(ips)`: IP 를 차례로 `ai.analyze`, 처음 두 개가 연달아 실패하면 멈춤, 취소하면 받은 것까지. IP 마다 `audit.log_ai`. 결과는 `result.ai_notes`.
  - 메일: 첨부는 `report_html.build_html(result, mask=email.mask_report, ioc_result)`(10MB 넘으면 원본 문구로 `attach_error`), `mailer.build_request(..., content_type="text/html")`, `mailer.send`, `audit.log_email`.

- [ ] **Step 1: 테스트 쓰기** (`ai.call`·`mailer.send` 를 가짜로; 원본 `ai_button_sends_ip_logs_and_saves_opinion`·`email_tab_and_send_report` 의 규칙)
  - `test_ai_needs_key_then_confirms_host_once`
  - `test_ai_note_stored_and_not_resent`
  - `test_ai_pending_only_unanalyzed_ips`
  - `test_ai_stop_keeps_received`
  - `test_ai_failure_reports_timeout_hint`
  - `test_ai_audit_has_no_content`
  - `test_xlsx_has_ai_sheet_after_analysis`
  - `test_email_draft_title_and_attach_prefix`
  - `test_email_preview_has_attach_name`
  - `test_send_email_headers_html_and_masking` (authorization·appserviceseq·apiversion 1.0, `<table>`, 전화번호 가림, base64 첨부)
  - `test_send_email_audit_has_no_addresses`
  - `test_test_mail_uses_given_sender_and_to`
  - `test_test_ai_connection_line`
  - `test_public_methods_match_contract` (공개 메서드 이름이 API 약속 전체와 정확히 같음)
- [ ] **Step 2: 실패 확인** · **Step 3: 구현** · **Step 4: 통과 확인**
- [ ] **Step 5: Commit** — `feat(detective): 탐정냥 API — AI 분석과 메일`

---

### Task 8: 탐정냥 화면 — 틀과 로그 점검(입력·진행)

**Files:**
- Create: `seccats/ui/cats/detective/detective.css`, `js/ui.js`, `js/mount.js`, `js/check.js`, `js/mock-api.js`
- Modify: `seccats/ui/index.html`(스크립트·CSS), `seccats/ui/js/mock-api.js`(홈 목 항목에 탐정냥 브리핑 예시: `history/12`)
- Delete: `seccats/ui/js/cats/detective.js`

**Interfaces:**
- Consumes: API 약속 "상태·설정"·"점검", 본체 `SecCats.registerCat`·`attention`·`catHash`
- Produces:
  - `mount.js`: `registerCat({id:"detective", mount, show})`. `mount` 는 `div.detective` 안에 머리줄(이름 `탐정냥`, 회색 안내 `서버 원본 로그는 PC로 내려받지 않습니다 (서버에서 걸러 분석)`), 탭 `로그 점검`/`점검 이력`/`⚙ 탐정냥 설정`, 오른쪽 `● 서버 N대 등록`(0대면 주황). 서버가 0대면 설정 탭으로 연다. 점검 중에는 다른 탭을 잠근다. `show(target)`: `history` → 이력 탭, `history/<id>` → 이력 탭 + 그 줄.
  - `ui.js` (전역 `DetUI`): `el`, `modal(opts)`(탐정냥 컨테이너에 붙음, Esc 닫기, Enter 확인), `toast(text)`, `listDialog(title, heading, columns, rows)`, `passwordDialog(items)`, `hostKeyDialog(prompt)`(버튼 `신뢰하고 접속`·`이 서버 건너뛰기`), `copy(text)`(`navigator.clipboard.writeText`, 안 되면 textarea), `poll(job, onProgress)`(500ms 마다 `get_job`; `prompt` 가 오면 호스트 키 대화상자 → `answer_hostkey`), `attention(text)` = 화면이 숨어 있으면 `SecCats.attention("detective", text)`.
  - `check.js`: 원본 `build_left`(L212)·`build_empty`(L533)·`build_running`(L696) 의 모든 칸·문구. 왼쪽 칸 폭 370px 고정·넘치면 스크롤·아래 버튼 고정. IP 입력은 500ms(붙여넣기 50ms) 뒤 `parse_iocs`, 오류 줄은 칸 옆 줄 번호 표시로 빨갛게(textarea 는 글자색을 줄마다 못 바꾼다). 기간은 `period`·`custom_prefill`·`tidy_when`, 달력은 `<input type=date>`.`showPicker()`. 진행 화면은 `poll` 로 갱신, 1초마다 경과 시간. [점검 중지] → `cancel_job`, 문구 `중지하는 중...`. 끝나면 결과 화면(Task 9) + 점검 완료 대화상자, 취소면 말없이 이전 화면.
  - `mock-api.js`: `?mock=1` 이면 `pywebview.api.detective` 에 목을 붙인다. 서버 3대(`web01`, `web02`, `M-web01-api`), 점검을 2~3초 진행시키고 `web02` 에서 호스트 키를 한 번 묻고, 결과는 IP 6개(CRITICAL 1, HIGH 1, MEDIUM 1, LOW 1, 미발견 2)·해석 실패 3줄·`M-web01-api` 연결 실패. `&empty=1` 이면 서버 0대·이력 0건. 모든 반환 모양은 API 약속과 같다.

- [ ] **Step 1: 목 UI 띄우기** — `seccats-ui-mock` → `http://localhost:8770/?mock=1#cat/detective`
- [ ] **Step 2: 화면 만들기** (위 그대로)
- [ ] **Step 3: 확인** (스크린샷을 iptrace `screens/01*`·`02*` 와 나란히)
  - 빈 화면 3단계 안내, IP 붙여넣기 → 개수·중복·제외·오류 줄, [제외·오류 목록]
  - 버튼 아래 안내 문구 5가지가 상황마다 바뀜
  - 기간 4가지 + 직접 입력 정리 + 달력
  - 전체 선택/해제, 긴 서버 이름은 한 줄씩·잘리지 않음, 서버 12대 + 직접 기간이면 왼쪽 칸이 스크롤되고 아래 버튼은 보임
  - 로그 점검 탭의 [연결 테스트] → 비밀번호 → 결과 목록 대화상자
  - 대화상자는 탐정냥 화면 가운데
  - 점검 → 진행률·서버별 막대·남은 시간 → 호스트 키 질문 → 완료 대화상자
  - **점검 중 홈으로 가면** 호스트 키 질문 때 레일 표시 + `[보기]` 알림, 돌아오면 질문이 떠 있음
  - 점검 중지 → 이전 화면, 점검 중 다른 탭 잠김
  - 홈·냅냥 화면 모양이 3단계와 같음(CSS 새어 나감 없음), 콘솔 오류 0개
- [ ] **Step 4: 테스트** — tests 전체
- [ ] **Step 5: Commit** — `feat(detective): 탐정냥 화면 틀과 로그 점검`

---

### Task 9: 탐정냥 화면 — 결과

**Files:**
- Create: `seccats/ui/cats/detective/js/result.js`
- Modify: `detective.css`, `js/mock-api.js`

**Interfaces:**
- Consumes: API 약속 "결과·보고서", Task 8 `DetUI`
- Produces: 원본 `build_result`(L766)~`_write_report`(L1455) 의 화면 — 카드 5개(누르면 거르기, 다시 누르면 해제), 서버 상태(3대 이하이고 한 줄에 들어가면 칩, 아니면 요약 칩 + `서버별 보기`), 다시 점검 버튼, 해석 실패 띠 + `읽지 못한 줄 보기`, IP 표(머리 누르면 정렬, 위험도 순서 CRITICAL→NONE, 숫자는 큰 것부터), 서버 고르기·IP 검색·`미발견 숨기기`, 분석 범위, 상세(상태 거르기 버튼, 로그 표, 줄을 고르면 원문), 아래 줄(알림 글, `선택 로그 복사`, `회신 요약 복사`(메일 켜짐이면 `이메일 보내기`), `보고서 저장...`), 저장 완료 대화상자(`폴더 열기`·`파일 열기` → `open_path`). 새 점검 시작 때 `unsaved` 면 원본 확인 문구. 정렬·거르기·검색은 JS 에서 `rows` 로.

- [ ] **Step 1: 화면 만들기**
- [ ] **Step 2: 확인** (iptrace `screens/03*`·`04*` 와 나란히)
  - 카드 거르기, 서버 칩/요약 칩 전환(서버 3대 → 요약, 목에서 2대로 바꾸면 칩)
  - 정렬 두 번 누르면 반대, 서버 고르기 후 숫자가 그 서버 것으로 바뀜
  - 상세 상태 거르기·`해석 실패` 버튼은 있을 때만, 500줄 넘으면 `n줄 더 있음`
  - 읽지 못한 줄 대화상자(빨간 줄, 원문 복사), 서버별 보기, 실패 서버 다시 점검 → 같은 결과에 합쳐짐
  - 저장 → 저장 완료 대화상자, 복사 두 가지 알림 글
  - 어두운 줄무늬 없이 위험도 색이 원본과 같은 뜻(CRITICAL 빨강 … LOW 회색)
- [ ] **Step 3: 테스트** — tests 전체
- [ ] **Step 4: Commit** — `feat(detective): 탐정냥 결과 화면`

---

### Task 10: 탐정냥 화면 — AI 분석과 메일

**Files:**
- Create: `seccats/ui/cats/detective/js/ai.js`, `js/mail.js`
- Modify: `js/result.js`, `detective.css`, `js/mock-api.js`

**Interfaces:**
- Consumes: API 약속 "AI·메일"
- Produces:
  - `ai.js`: `AI 분석`/`AI 결과 보기`/`AI 분석 중…` 버튼 상태(원본 `_update_ai_button` L954), 키 대화상자(`AI API 키`), 보내기 확인(원본 문구), AI 결과 대화상자(원본 `AiDialog`: `보낸 내용 보기`↔`분석 결과 보기`, `복사`, `다시 분석`, `닫기`), 저장·메일 전 AI 질문(예/아니요/취소 세 버튼, 원본 `SAVE_MODE`·`MAIL_MODE` 문구) → 진행 대화상자(`중지 (받은 것까지 넣고 {act})`) → 실패 시 다시 받기 질문(시간 초과 안내 포함).
  - `mail.js`: 원본 `EmailDialog` 의 모든 칸(받는 사람·참조·제목·전할 말·미리보기·첨부 체크·파일 이름·크기·안내·`본문 복사`·`취소`·`보내기`), 토큰 대화상자(`이메일 인증 토큰`), 보낸 뒤 알림 글과 결과 대화상자.

- [ ] **Step 1: 화면 만들기**
- [ ] **Step 2: 확인** (목: AI 켜짐·메일 켜짐 상태)
  - 키 입력 → 확인은 한 번만 → 결과 대화상자 → 버튼이 `AI 결과 보기`
  - 보고서 저장 → AI 질문 3갈래(취소는 저장 안 함) → 진행 → 중지하면 받은 것까지 저장
  - 메일: 받는 사람 비우면 `받는 사람을 넣으세요.`, 미리보기에 첨부 이름, 보내기 → 결과
  - AI 분석 중 다른 탭에 갔다 와도 `AI 분석 중…` 유지
- [ ] **Step 3: 테스트** — tests 전체
- [ ] **Step 4: Commit** — `feat(detective): 탐정냥 AI 분석과 메일 화면`

---

### Task 11: 탐정냥 화면 — 점검 이력과 설정

**Files:**
- Create: `seccats/ui/cats/detective/js/history.js`, `js/settings.js`
- Modify: `detective.css`, `js/mock-api.js`

**Interfaces:**
- Consumes: API 약속 "상태·설정"·"이력·가져오기", `start_connection_test`, `test_ai`, `send_test_mail`
- Produces:
  - `history.js`: 원본 `history_page.py` 전부 — 검색·`IP로 찾기`·`전체`, 안내 줄, 표(검토 글자색), 상세 줄·서버 칩·근거 표(줄 고르면 위치 전부), 검토 상태·메모·`검토 내용 저장`·`삭제`(확인)·`이 IP로 다시 점검`(로그 점검 탭 IP 칸 채우고 이동).
  - `settings.js`: 원본 `settings_page.py` 의 하위 탭 `서버`/`판정 기준`/`일반`/`AI 분석`/`이메일`(일반의 `화면 테마` 는 빼고, "이 계획이 정한 것" 1). 초안은 탭을 오가도 유지되고 `저장`·`되돌리기` 로만 반영. 서버 탭: 목록·`+ 서버 추가`·`+ 같은 서버에 계정 추가`(`new_server`)·`삭제`, 서비스 계정 경고, 접속 정보, 로그 위치 표(새 줄은 위 줄 형식, `×`, `+ 경로 추가`, `형식 편집`, `+ 새 형식`), 연결 테스트 결과(추천 형식 `이 형식 적용`). 형식 편집 대화상자(이름, `예시 넣기 ▾`, 형식, 도움말 표, 샘플, `자동 확인`, `시험`, `닫기`, `저장`). AI·이메일 탭의 `연결 테스트`·`시험 메일 보내기`. 비밀번호·키·토큰 칸은 한글을 막고 원본 문구.
  - 가져오기 카드(설정 탭 맨 위, 서버 0대·이력 0건일 때만): 제목 `예전 iptrace 데이터가 있나요?`, 본문 `iptrace.exe 가 있던 폴더를 고르면 서버 설정·점검 이력·규칙을 가져와요. 원본은 그대로 둬요.`, 버튼 `[iptrace 폴더에서 가져오기]` → `import_iptrace` → 알림 글 `가져왔어요: {이름들}` (+ `secrets_note`) → 다시 그림. 일반 탭 맨 아래에도 같은 버튼(비어 있지 않으면 누를 때 오류 문구).

- [ ] **Step 1: 화면 만들기**
- [ ] **Step 2: 확인** (iptrace `screens/05*`~`10*` 와 나란히)
  - 이력 검색 안내 줄, 검토 저장·삭제·이 IP로 다시 점검, 홈 [보기] `history/12` → 그 줄이 골라짐 (검토하면 브리핑에서 사라지는 것은 Task 3 테스트가 확인)
  - 서버 추가·계정 추가 이름, 로그 줄 추가·삭제, 형식 편집 → 시험 `1/1줄 일치` → 저장하면 그 줄에 골라짐
  - 저장 오류 목록, 되돌리기, 탭 오가도 초안 유지
  - 비밀번호 칸에 한글 → 원본 문구
  - `&empty=1` → 가져오기 카드 → 가져오기 후 서버 목록
- [ ] **Step 3: 테스트** — tests 전체
- [ ] **Step 4: Commit** — `feat(detective): 탐정냥 점검 이력과 설정 화면`

---

### Task 12: 빌드·기능 체크리스트·마무리

**Files:** Modify: `security-cats.spec`, `README.md`, `ROADMAP.md`(4단계 완료 표시만)

- [ ] **Step 1: spec** — `datas` 에 `("seccats/cats/detective/rules", "seccats/cats/detective/rules")`. CLI 는 Task 2 의 `security-cats-cli.spec`.
- [ ] **Step 2: 빌드** — `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/build.ps1` → `dist\security-cats.exe`, `dist\security-cats-cli.exe` 크기 출력(실행하지 않는다).
- [ ] **Step 3: 기능 체크리스트** — 아래를 목 UI 와 테스트로 하나씩 확인하고 ledger 에 표로 남긴다. 빠진 것이 있으면 해당 Task 로 돌아간다.

| 화면 | 항목 |
|---|---|
| 로그 점검 | IP 붙여넣기·파일 불러오기(DRM 오류 문구)·지우기·제외·오류 목록·사설 대역 포함 / 기간 4가지·직접·달력·7일 제한(로컬은 없음) / 서버 선택·전체 선택·로컬 폴더 / 연결 테스트 / 시작 안내 문구 / 비밀번호 대화상자 / 진행·남은 시간·중지 / 호스트 키 질문 / 완료 대화상자 |
| 결과 | 카드 거르기 / 서버 칩·요약·서버별 보기·다시 점검 / 해석 실패 띠·읽지 못한 줄 / IP 표 정렬·서버 고르기·검색·미발견 숨기기 / 상세·상태 거르기·원문 / 선택 로그 복사·회신 요약 복사 / 보고서 저장(HTML·엑셀·CSV 대체)·저장 완료·폴더·파일 열기 |
| AI | 단일 IP 분석·키·확인·결과 대화상자·다시 분석 / 저장·메일 전 일괄 분석·중지·다시 받기 |
| 메일 | 이메일 보내기 대화상자·토큰·미리보기·첨부·결과 |
| 점검 이력 | IP 검색·안내 줄·상세·근거·검토 상태·메모·삭제·이 IP로 다시 점검 |
| 설정 | 서버(추가·계정 추가·삭제·로그 위치·형식 편집·새 형식·연결 테스트·추천 형식) / 판정 기준 / 일반 / AI 분석(키 저장·연결 테스트) / 이메일(토큰 저장·시험 메일) / 저장·되돌리기 |
| CLI | `check`·`ioc normalize`·`doctor`·`servers test --trust`, 종료 코드 0/1/2/3 |
| 본체 | 홈 브리핑 3규칙 / 레일 배지 / 숨은 화면 알림 / iptrace 가져오기 |

- [ ] **Step 4: README** — 지금 상태 "4단계(탐정냥 이사)까지", 탐정냥 사용 안내 한 단락, iptrace 데이터 가져오기 방법, CLI(`security-cats-cli.exe check …`) 예시 두 줄.
- [ ] **Step 5: 전체 검사**

Run:
```bash
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/Scripts/python -m pytest tests -q 2>&1 | tail -1
(cd napi && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 ../.venv/Scripts/python -m pytest -q 2>&1 | tail -1)
(cd iptrace && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 ../.venv/Scripts/python -m pytest -q 2>&1 | tail -1)
.venv/Scripts/python -m pytest tools -q -p no:cacheprovider 2>&1 | tail -1
.venv/Scripts/python tools/scrub.py --map /e/workspace_claude/security-cats-scrub-map.json --check
```
Expected: 본체+냅냥+탐정냥 전부 통과, napi `737 passed, 2 skipped`·iptrace `129 passed`(원본 그대로), tools `6 passed`, `clean`

- [ ] **Step 6: Commit** — `build: 탐정냥·CLI 포함 빌드, README 4단계`
- [ ] **Step 7: 사용자에게 보고** — 실제 PC 에서 (1) 탐정냥 설정에서 iptrace 폴더 가져오기, (2) 서버 하나로 점검 한 번(호스트 키·비밀번호·진행·결과), (3) 보고서 저장·회신 요약, (4) 점검 이력 검토 → 홈 브리핑 변화, (5) `security-cats-cli.exe doctor` 를 확인해 달라고 요청하고 `main` 병합·push 여부를 묻는다.
