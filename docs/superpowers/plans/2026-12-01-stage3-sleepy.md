# 3단계 "냅냥 이사" Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** napi 를 보안냥이 안의 냅냥 고양이로 옮긴다. 냅냥 화면이 napi 와 같게 동작하고, 홈에 냅냥 브리핑이 뜨고, 예전 napi 데이터를 가져올 수 있다.

**Architecture:** napi 패키지(`napi/napi/*`)를 `seccats/cats/sleepy/` 로 **복사**해 import 만 바꾼다(`napi/` 폴더는 6단계까지 참고용으로 남긴다). napi 의 `Api` 는 그대로 `SleepyApi` 로 쓰고 본체 `Api` 의 하위 객체 `sleepy` 로 붙인다 → JS 에서 `pywebview.api.sleepy.*`(pywebview 6.2.1 `js/api.js` 가 점 이름을 중첩 객체로 만든다). napi 화면(JS/CSS)은 `seccats/ui/cats/sleepy/` 로 옮겨 **냅냥 영역(`.sleepy` 컨테이너) 안에서만** 돌게 고친다: CSS 선택자에 `.sleepy` 를 앞에 붙이고, 대화상자는 `document.body` 대신 냅냥 컨테이너에 붙인다. 본체 틀은 고양이 화면을 **한 번만 만들고 숨겼다 보였다** 하도록 바꾼다(스캔 도중 홈에 다녀와도 상태 유지). SSH·서버 목록은 아직 napi 것을 그대로 쓴다(5단계에서 합침).

**Tech Stack:** Python 3.12, pywebview 6.2.1, PyYAML, paramiko, pytest, 바닐라 JS/CSS.

**Spec:** `docs/superpowers/specs/2026-11-26-security-cats-design.md` (6절 브리핑 규칙, 8절 가져오기, 9절 3단계). 2단계 결과: `seccats/contract.py`, `seccats/api.py`, `seccats/ui/js/shell.js`.

## Global Constraints

- 저장소 `E:\workspace_claude\security-cats`, 작업 브랜치 `stage3/sleepy`(`main` 에서). **`napi/`, `iptrace/` 폴더는 바꾸지 않는다**(복사해 오기만).
- napi 의 동작·문구는 바꾸지 않는다. 바꾸는 것은 import 경로, 데이터 경로, 화면을 냅냥 영역에 가두는 데 필요한 것, 이 계획이 정한 것뿐이다.
- 냅냥 데이터: `paths.cat_dir("sleepy")` = `%APPDATA%\security-cats\cats\sleepy\`. 그 안에 설정 `config.yaml`, 호스트 키 `known_hosts`, 결과 `results\`.
- 예전 napi 데이터: 환경 변수 `NAPI_HOME` 이 있으면 그 폴더, 없으면 `%APPDATA%\napi\`. 그 안의 `napi-config.yaml`, `known_hosts`, `results\*.json` 만 가져온다(`napi.log*` 는 안 가져옴). **복사만 하고 원본은 건드리지 않는다. 냅냥 쪽에 이미 있는 파일은 덮어쓰지 않는다.**
- JS API 이름: `pywebview.api.sleepy.<napi Api 메서드 이름>` + 새 메서드 `legacy_status`, `import_legacy`.
- 테스트: 저장소 루트에서 bash 로 `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/Scripts/python -m pytest tests -q` (napi 테스트 일부는 bash 가 있어야 돈다. PowerShell 에서는 건너뜀이 늘어난다).
- 공개 저장소: 커밋 전 `tools/scrub.py --map E:\workspace_claude\security-cats-scrub-map.json --check` 가 `clean`. 새 예시 데이터에 실제 회사 정보 금지.
- 텍스트 파일 `.txt` 금지(DRM). 개발 세션에서 exe·Edge·WebView2 실행 금지(빌드만, 화면은 목 UI 를 브라우저 창에서).
- 커밋 메시지 끝 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. push·`main` 병합은 사용자 승인 후.

## Review Focus

1. **가져오기가 덮어쓰기**: 냅냥 쪽에 이미 `config.yaml`·결과가 있을 때 예전 데이터를 가져오면 지금 데이터를 덮으면 안 된다 → 있는 파일은 건너뛰고 건너뛴 수를 돌려준다(Task 3 테스트).
2. **예전 결과 파일·깨진 결과 파일**: 필드가 빠진 옛 결과(JSON)나 깨진 JSON 이 있어도 홈 브리핑이 죽지 않는다 → 그 서비스는 건너뛴다(Task 3 테스트).
3. **스캔 중 화면 이동**: 냅냥 스캔 도중 홈·설정에 갔다 오면 진행 상태가 그대로여야 한다 → 고양이 화면을 한 번만 만들고 숨김/보임(Task 4 목 UI 확인).
4. **[보기] 위치에 한글·공백·`/` 가 든 서비스 이름**: `service/주문 API`, `service/a/b` 가 냅냥 화면의 그 서비스로 정확히 간다 → 위치 값을 조각마다 인코딩·디코딩(Task 4, 2단계에서 미룬 항목).
5. **CSS 새어 나감**: 냅냥 CSS 가 레일·홈·설정 모양을 바꾸거나, 본체 CSS 가 냅냥 화면을 바꾸면 안 된다 → 냅냥 CSS 는 전부 `.sleepy` 아래(Task 4 확인: 냅냥 화면을 연 뒤에도 홈 스크린샷이 2단계와 같음).

---

### Task 1: napi 코드·테스트·화면 파일 복사하고 import 바꾸기

**Files:**
- Create: `seccats/cats/sleepy/` (napi `napi/napi/*.py` 와 `napi/napi/remote/` 복사. `__main__.py`, `startlog.py` 는 빼고, `paths.py` 는 새로 씀), `seccats/cats/sleepy/__init__.py`
- Delete: `seccats/cats/sleepy.py` (내용은 `seccats/cats/sleepy/__init__.py` 로)
- Create: `seccats/ui/cats/sleepy/` (napi `napi/napi/ui/` 의 `report.html`, `css/`, `js/` 복사. `index.html` 은 빼고)
- Create: `tests/__init__.py`, `tests/sleepy/` (napi `napi/tests/` 복사. 빼는 것: `test_startlog.py` 전체, `test_api.py` 의 `test_ui_index_path`·WebView2·`FakeWebview`·`FakeSplash`·`main_env`·`test_main_*`·splash 테스트 — 이것들은 2단계에서 `tests/test_main.py`·`tests/test_startlog.py` 로 이미 옮겼다. `test_js_safe_param_names` 를 포함한 나머지는 모두 남긴다), 하위 폴더마다 `__init__.py`(같은 이름의 테스트 파일 `test_api.py` 가 두 곳에 생기므로 패키지로 나눈다)

**Interfaces:**
- Produces:
  - `seccats.cats.sleepy.paths`: `config_path() -> Path` (`cat_dir("sleepy")/"config.yaml"`), `known_hosts_path() -> Path` (`cat_dir("sleepy")/"known_hosts"`), `results_dir() -> Path` (`cat_dir("sleepy")/"results"`, 만들어서). napi `paths.py` 와 같은 함수 이름.
  - `seccats.cats.sleepy.CAT` — 2단계 `CatInfo("sleepy","냅냥","잠든 API 찾기","napi.exe", ...)` 그대로(브리핑은 Task 3 에서 채운다. 이 Task 에서는 `lambda ctx: []`).
  - `seccats.cats.sleepy.api.Api` — napi `Api` 그대로(import 만 바뀜).
  - `seccats.cats.sleepy.report._UI` = `Path(__file__).resolve().parents[2] / "ui" / "cats" / "sleepy"`.
  - import 바꾸기 규칙: `from napi.X import` → `from seccats.cats.sleepy.X import`, `from napi import X` → `from seccats.cats.sleepy import X`, `import napi.X` → `import seccats.cats.sleepy.X`, `importlib.import_module("napi.report")` → `"seccats.cats.sleepy.report"`, `from napi import __version__` → `from seccats import __version__`. 테스트의 `from tests.test_store import` → `from tests.sleepy.test_store import`.

- [ ] **Step 1: 기준 수 재기** — napi 에서 옮기지 않을 테스트를 뺀 수:

Run: `cd napi && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 ../.venv/Scripts/python -m pytest -q --ignore=tests/test_startlog.py -k "not ui_index_path and not webview2 and not test_main_ and not splash" 2>&1 | tail -1`
Expected: 통과·건너뜀 수를 적어 둔다(이후 비교 기준, 대략 `701 passed, 2 skipped` 예상).

- [ ] **Step 2: 복사·바꾸기** — 위 규칙대로 복사하고 import 를 바꾼다(스크립트는 저장소 밖 scratchpad 에). 바꾼 뒤 `git grep -n "napi\." -- seccats tests` 로 남은 `napi.` import 가 없는지 확인(`napi.exe` 같은 문자열·문구는 그대로 둔다).
- [ ] **Step 3: 테스트** — `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/Scripts/python -m pytest tests -q`
Expected: 본체 88 + Step 1 의 수, 실패 0. 수가 다르면 원인을 찾아 ledger 에 적는다.
- [ ] **Step 4: Commit** — `feat(sleepy): napi 코드·테스트·화면 파일을 냅냥으로 옮기기`

---

### Task 2: 본체 Api 에 냅냥 API 붙이기

**Files:**
- Modify: `seccats/api.py`, `tests/test_api.py`

**Interfaces:**
- Consumes: Task 1 `seccats.cats.sleepy.api.Api`
- Produces:
  - `seccats.api.Api.__init__(..., sleepy: object | None = None)` — None 이면 `SleepyApi()`(`from seccats.cats.sleepy.api import Api as SleepyApi`). 공개 속성 `self.sleepy` (pywebview 가 `pywebview.api.sleepy.*` 로 노출).
  - `Api._shutdown()` → `self.sleepy._shutdown()` 호출.
  - 본체 공개 **메서드**는 2단계 여섯 개 그대로, 공개 **속성**은 `sleepy` 하나.

- [ ] **Step 1: 테스트 쓰기** — `tests/test_api.py`:
  - `test_public_methods` 를 "공개 메서드는 여섯 개, 공개 비메서드 속성은 `['sleepy']`" 로 바꾼다(`inspect.ismethod`/`isfunction` 으로 가름, 인스턴스 기준)
  - `test_sleepy_is_exposed_as_object` → `api.sleepy` 는 callable 이 아니고 `__module__` 이 있으며 `get_state` 가 메서드
  - `test_shutdown_calls_sleepy` → 가짜 sleepy 의 `_shutdown` 이 불림
- [ ] **Step 2: 실패 확인** · **Step 3: 구현** · **Step 4: 통과 확인**(tests 전체)
- [ ] **Step 5: Commit** — `feat(seccats): 냅냥 API 를 pywebview.api.sleepy 로 붙이기`

---

### Task 3: 냅냥 브리핑과 예전 napi 데이터 가져오기

**Files:**
- Create: `seccats/cats/sleepy/briefing.py`, `seccats/cats/sleepy/legacy.py`
- Modify: `seccats/cats/sleepy/__init__.py` (CAT 의 briefing), `seccats/cats/sleepy/api.py` (공개 메서드 2개 추가)
- Test: `tests/sleepy/test_briefing.py`, `tests/sleepy/test_legacy.py`, `tests/sleepy/test_api.py` (공개 메서드 수 22 → 24)

**Interfaces:**
- Consumes: napi `config.load_config`, `store.load_result`, `models.ServiceResult`(`counts`, `apis[].status/.note`, `reliability.level/.reasons`, `scanned_at`), 본체 `BriefItem`, `CatContext`
- Produces:
  - `briefing.sleepy_briefing(ctx: CatContext) -> list[BriefItem]` — `ctx.data_dir/"config.yaml"` 의 서비스 순서대로, 각 서비스의 `ctx.data_dir/"results"` 최근 결과로 판단(규칙과 문구 고정):
    - 잠꼬대(`sleeptalk`) 중 메모 없는 API 가 n>0 → `warn`, title `잠꼬대 {n}개`, detail `deprecated 인데 아직 호출되는 API가 있어요`
    - 유령(`ghost`) n>0 → `warn`, title `유령 {n}개`, detail `명세에 없는데 호출되는 API가 있어요`
    - `reliability.level == "low"` → `review`, title `결과를 그대로 믿기 어려워요`, detail = 첫 번째 이유(없으면 `수집이 다 되지 않았어요`)
    - 공통: `source = f"{서비스} · {MM/DD} 스캔"`(scanned_at 기준), `target = f"service/{서비스}"`
    - 설정 파일이 없고 예전 napi 데이터가 있으면(`legacy.legacy_status(...)["available"]`) → `review`, title `예전 napi 설정이 있어요`, detail `냅냥으로 가져올 수 있어요`, source `napi`, target `import`
    - 결과가 없는 서비스는 건너뛴다. 결과 파일 하나를 읽다 실패(깨진 JSON·필드 누락)하면 그 서비스만 건너뛰고 `logging.getLogger("seccats")` 에 경고.
  - `legacy.legacy_dir() -> Path` (`NAPI_HOME` 또는 `%APPDATA%\napi`), `legacy.legacy_status(data_dir: Path, src: Path | None = None) -> {"available": bool, "path": str}` (available = 원본에 `napi-config.yaml` 이 있고 data_dir 에 `config.yaml` 이 없음), `legacy.import_legacy(data_dir: Path, src: Path | None = None) -> {"copied": int, "skipped": int}` — `napi-config.yaml` → `config.yaml`, `known_hosts` → `known_hosts`, `results/*.json` → `results/`. 대상에 같은 이름 파일이 있으면 건너뜀(skipped). 원본이 없으면 `ConfigError("예전 napi 설정을 찾지 못했어요: {경로}")`.
  - `SleepyApi.legacy_status() -> {"ok": True, "available": bool, "path": str}`, `SleepyApi.import_legacy() -> {"ok": True, "copied": n, "skipped": m}` (둘 다 `@_safe`, 대상은 `paths.cat_dir("sleepy")`)

- [ ] **Step 1: 테스트 쓰기**
  - `test_briefing.py`: `make_result`(tests/sleepy/test_store.py) 로 결과를 만들어 저장 →
    - `test_sleeptalk_without_note_is_warn` (메모 있는 잠꼬대는 세지 않음)
    - `test_ghost_is_warn`
    - `test_low_reliability_is_review_with_first_reason`
    - `test_source_and_target` → `"라운드페이 API · 11/19 스캔"`, `"service/라운드페이 API"`
    - `test_service_without_result_is_skipped`
    - `test_broken_result_file_is_skipped` (깨진 JSON → 다른 서비스 항목은 나옴)
    - `test_legacy_offer_when_no_config` (설정 없음 + 원본 있음 → review `예전 napi 설정이 있어요`, target `import`)
    - `test_registered_cat_uses_sleepy_briefing` → `CATS[0].briefing is sleepy_briefing` 또는 같은 결과
  - `test_legacy.py`: `test_status_available_only_without_target_config`, `test_import_copies_and_keeps_source`(원본 파일 바이트 그대로), `test_import_never_overwrites`(대상에 config.yaml 이 있으면 skipped 1, 내용 그대로), `test_import_ignores_logs`(`napi.log` 안 가져옴), `test_import_without_source_raises`, `test_legacy_dir_uses_napi_home`
  - `tests/sleepy/test_api.py`: 공개 메서드 수 24, `legacy_status`/`import_legacy` 가 `_safe` 오류 형식을 따름
- [ ] **Step 2: 실패 확인** · **Step 3: 구현** · **Step 4: 통과 확인**(tests 전체)
- [ ] **Step 5: Commit** — `feat(sleepy): 냅냥 브리핑과 예전 napi 데이터 가져오기`

---

### Task 4: 냅냥 화면을 본체 안으로

**Files:**
- Modify: `seccats/ui/js/shell.js` (고양이 화면 한 번만 만들기, 위치 인코딩), `seccats/ui/js/home.js` (링크 인코딩), `seccats/ui/css/app.css` (화면 영역), `seccats/ui/index.html`, `seccats/ui/js/mock-api.js`(홈 예시는 그대로, 냅냥 목 API 연결)
- Modify: `seccats/ui/cats/sleepy/js/app.js`, `scan.js`, `settings.js`, `mock-api.js`; Create: `seccats/ui/cats/sleepy/sleepy.css` (napi `app.css` 를 `.sleepy` 아래로 가둔 것), `seccats/ui/cats/sleepy/js/mount.js`; Delete: `seccats/ui/cats/sleepy/css/app.css`
- Modify: `seccats/ui/cats/sleepy/report.html`, `seccats/cats/sleepy/report.py` (리포트가 `sleepy.css` 를 넣고 `<body class="sleepy">`)
- Delete: `seccats/ui/js/cats/sleepy.js` (안내 화면)

**Interfaces:**
- Consumes: Task 2 `pywebview.api.sleepy`, Task 3 `legacy_status`/`import_legacy`, 2단계 `SecCats`
- Produces:
  - 고양이 등록 약속(바뀜): `SecCats.registerCat({id, mount(el, api, info), show(target)})` — `mount` 는 그 고양이 화면을 처음 열 때 **한 번만**, `show(target)` 은 열 때마다. `el` 은 `#main` 안의 `div.cat-view[data-cat=<id>]`(다른 화면으로 가면 `hidden`). 홈·설정은 `#main` 안의 `div.view-home`, `div.view-settings` 에 그린다(2단계와 같은 내용). 탐정냥 안내 화면도 이 약속으로 옮긴다(`mount` 에서 안내 그림, `show` 는 아무것도 안 함).
  - 위치 인코딩: 링크는 조각마다 `encodeURIComponent`(`#cat/sleepy/service/%EC%A3%BC%EB%AC%B8%20API`), `route()` 는 조각마다 `decodeURIComponent` 해서 `rest` 를 `"service/주문 API"` 로 준다. 서비스 이름 안의 `/` 는 `%2F` 로 인코딩되어 한 조각으로 남는다.
  - 냅냥 화면(`mount.js`): `el` 에 `div.sleepy` 를 만들고 napi `index.html` 의 `#app`(사이드바·스캔 패널·`#content`)·`#backdrop`·`#detail`·`#toast` 구조를 그대로 넣은 뒤 `NapiApp.start(api.sleepy, rootEl)` 를 부른다. 사이드바 로고 문구 `냅냥`, 설정 버튼 문구 `⚙ 냅냥 설정`. napi 로딩 표시(`#boot`)는 넣지 않는다(본체 것을 씀).
  - napi JS 고칠 곳: `root.pywebview.api` → 넘겨받은 `api.sleepy`(app.js·scan.js·settings.js 세 곳), `pywebviewready` 로 시작하던 부분 → `NapiApp.start(api, rootEl)`, `doc.body.appendChild(back)`(대화상자) → `rootEl.appendChild(back)`, `hideBoot` 제거. 그 밖의 동작은 그대로.
  - `show(target)`: `service/<이름>` 이면 그 서비스를 고른다(`NapiApp.selectService(name)` — app.js 의 서비스 고르기와 같은 동작), `import` 이면 가져오기 카드로 스크롤.
  - 가져오기 카드: 서비스가 하나도 없고 `legacy_status().available` 이면 빈 화면(`아직 등록된 서비스가 없어요`) 위에 카드 — 제목 `예전 napi 설정이 있어요`, 본문 `{path} 에서 서비스·결과·메모를 가져와요. 원본은 그대로 둬요.`, 버튼 `[가져오기]`(누르면 `import_legacy` → 성공 토스트 `가져왔어요: {copied}개 (이미 있어서 건너뜀 {skipped}개)` → 다시 그림) · `[새로 시작]`(카드만 닫음).
  - CSS 가두기 규칙(`sleepy.css` 만드는 스크립트 규칙): `:root{…}`·`html`·`body` 선택자 → `.sleepy`, `*` → `.sleepy *`, 그 밖의 선택자 앞에 `.sleepy `, `@media` 안도 같은 규칙, `@keyframes`·`@page` 는 그대로. `.sleepy` 는 `height:100%` 로 냅냥 화면을 꽉 채운다.
  - 목 UI: `?mock=1` 이면 napi 목 API 를 `pywebview.api.sleepy` 에 붙인다(`root.pywebview = …` 로 덮지 않는다). `legacy_status` 는 `?mock=1&legacy=1` 일 때만 available.

- [ ] **Step 1: 목 UI 띄우기** — 브라우저 창 `seccats-ui-mock` → `http://localhost:8770/?mock=1`
- [ ] **Step 2: 화면 만들기** (위 Interfaces 그대로)
- [ ] **Step 3: napi 와 나란히 비교** — napi 목(`napi-ui-mock`, `http://localhost:8765/?mock=1`)과 냅냥 화면을 같은 크기로 스크린샷: 서비스 목록·요약·탭·표·상세 패널·설정 대화상자·스캔 진행이 같은 모양·같은 문구. 콘솔 오류 0 개.
- [ ] **Step 4: 동작 확인**
  - 홈 [보기] 의 `#cat/sleepy/service/…` → 그 서비스가 골라짐(한글·공백 이름)
  - 냅냥에서 스캔 시작 → 홈 → 냅냥으로 돌아와도 진행 패널이 그대로 이어짐
  - 냅냥 화면을 연 뒤 홈·설정 스크린샷이 2단계와 같음(CSS 새어 나감 없음)
  - `?mock=1&legacy=1` + 서비스 0개(목에서 서비스를 다 지운 상태) → 가져오기 카드, [가져오기] 후 토스트
- [ ] **Step 5: 테스트** — tests 전체(리포트 테스트가 `sleepy.css`·`report.html` 바뀐 뒤에도 통과)
- [ ] **Step 6: Commit** — `feat(sleepy): 냅냥 화면을 본체 안으로 (영역 가두기, 화면 유지, 가져오기 카드)`

---

### Task 5: 빌드와 마무리

**Files:** Modify: `security-cats.spec`, `README.md`

- [ ] **Step 1: spec** — `hiddenimports` 에 `"seccats.cats.sleepy.report"`(napi 처럼 importlib 로 불러서 정적 분석에 안 잡힘). `datas` 는 `seccats/ui` 하나로 냅냥 화면까지 들어간다.
- [ ] **Step 2: 빌드** — `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/build.ps1` → `dist\security-cats.exe: …MB` (실행하지 않는다)
- [ ] **Step 3: README** — 지금 상태 "3단계(냅냥 이사)까지", 냅냥은 보안냥이 안에서 쓰고 예전 napi 데이터는 냅냥 화면에서 가져온다는 안내, 테스트 명령(bash 권장).
- [ ] **Step 4: 전체 검사**

Run:
```bash
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/Scripts/python -m pytest tests -q 2>&1 | tail -1
(cd napi && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 ../.venv/Scripts/python -m pytest -q 2>&1 | tail -1)
(cd iptrace && ../.venv/Scripts/python -m pytest -q 2>&1 | tail -1)
.venv/Scripts/python -m pytest tools -q -p no:cacheprovider 2>&1 | tail -1
.venv/Scripts/python tools/scrub.py --map /e/workspace_claude/security-cats-scrub-map.json --check
```
Expected: 본체+냅냥 전부 통과, napi `737 passed, 2 skipped`(원본 그대로), iptrace `129 passed`, tools `6 passed`, `clean`

- [ ] **Step 5: Commit** — `build: 냅냥 포함 빌드, README 3단계`
- [ ] **Step 6: 사용자에게 보고** — 실제 PC 에서 `dist\security-cats.exe` 로 (1) 냅냥에서 예전 napi 데이터 가져오기, (2) 서비스 스캔 한 번, (3) 홈 브리핑, (4) HTML/엑셀/PDF 내보내기를 확인해 달라고 요청하고 `main` 병합·push 여부를 묻는다.
