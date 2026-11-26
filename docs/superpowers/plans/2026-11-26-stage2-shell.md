# 2단계 "본체 만들기" Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 보안냥이 본체 `seccats` 를 만든다: 창·로딩 화면·시작 기록, 고양이 레일, 홈 브리핑, 공통 설정(서버 목록·일반), 고양이 약속, 목 UI, 빌드. 냅냥·탐정냥은 아직 빈 자리(이사 예정 안내)다.

**Architecture:** napi 의 앱 틀(`napi/__main__.py`, `napi/startlog.py`, pywebview + 바닐라 JS 화면, PyInstaller onefile + 진행률 로딩 화면)을 `seccats/` 로 옮겨 이름을 바꾸고, 그 위에 고양이 약속(`contract.py`: `CatInfo`, `BriefItem`, `collect_briefing`)과 공통 서버 목록(`servers.py`)을 얹는다. 화면은 `seccats/ui/` 한 페이지 앱: 왼쪽 고양이 레일 + 해시 라우팅(`#home`, `#cat/<id>`, `#settings/<tab>`). 고양이별 API 는 다음 단계부터 `Api` 의 하위 객체(`pywebview.api.<id>.*`)로 붙인다.

**Tech Stack:** Python 3.12, pywebview 6.2.1(edgechromium), PyYAML, pytest, PyInstaller(onefile, Splash), Pillow(아이콘·로딩 이미지 생성), 바닐라 JS/CSS(외부 자원 없음).

**Spec:** `docs/superpowers/specs/2026-11-26-security-cats-design.md` (5절 캐릭터·화면, 6절 약속, 7절 공통 부품, 8절 실행 파일·데이터, 9절 2단계)
시안: `docs/superpowers/specs/2026-11-26-security-cats-mockups/cats-v3.html`, `home-v3.html` — 그림(SVG)과 배치는 여기서 그대로 옮긴다.

## Global Constraints

- 저장소 `E:\workspace_claude\security-cats`, 작업 브랜치 `stage2/shell`(`main` 에서). `napi/`, `iptrace/` 는 **건드리지 않는다**(읽어서 옮겨 오기만).
- 이름: 화면 이름 "보안냥이", 패키지 `seccats`, exe `security-cats.exe`, 창 제목 `보안냥이`, 버전 `0.1.0`.
- 데이터 폴더: `%APPDATA%\security-cats\` (환경 변수 `SECCATS_HOME` 이 있으면 그 폴더). 공통 설정 `security-cats.yaml`, 시작 기록 `security-cats.log`(직전 실행 `security-cats.log.1`), 고양이 폴더 `cats\<id>\`.
- 고양이 id: `sleepy`(냅냥, 예전 프로그램 `napi.exe`), `detective`(탐정냥, `iptrace.exe`). 레일 순서도 이 순서. 보안냥이 그림 id 는 `boannyang`.
- 브리핑 단계와 정렬: `action`(조치 필요, 빨강 `#dc2626`) → `warn`(주의, 주황 `#e8590c`) → `review`(확인, 띠 없음). 같은 단계 안에서는 고양이 순서, 그다음 고양이가 준 순서.
- 화면 색·글꼴은 napi `app.css` 토큰(`--bg:#fbf7f2`, `--panel:#fff`, `--ink:#3a2a20`, `--muted:#8a7a6e`, `--line:#efe5da`, `--accent:#f29a3f`, 맑은 고딕)을 그대로 쓴다. 외부 자원(웹폰트·CDN) 금지.
- 로그·설정에서 온 문자열은 `textContent`/`createElement` 로만 넣는다(`innerHTML` 은 고정 SVG 문자열에만).
- 비밀번호는 어디에도 저장하지 않는다(이 단계는 비밀번호를 다루지 않는다).
- 텍스트 파일에 `.txt` 확장자 금지(DRM). 개발 세션에서 exe·Edge·WebView2 를 실행하지 않는다(빌드만, 화면 확인은 목 UI 를 브라우저 창에서).
- 공개 저장소: 커밋 전 `tools/scrub.py --map E:\workspace_claude\security-cats-scrub-map.json --check` 가 `clean`. 사내 정보·실제 서버 값을 예시로 쓰지 않는다(예시 호스트는 `10.0.0.x`, `203.0.113.x`, 이름은 `WAS-01` 같은 일반 값).
- 커밋 메시지 끝 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. push·`main` 병합은 사용자 승인 후.
- 테스트 명령: 저장소 루트에서 `.venv/Scripts/python -m pytest tests -q -p no:cacheprovider` (napi·iptrace 테스트는 각 폴더에서 따로).

## Review Focus

1. **고양이 하나의 브리핑이 예외를 낼 때**: 홈 전체가 깨지면 안 된다 → 그 고양이 자리에 `review` 항목 "브리핑을 읽지 못했어요" 하나를 넣고 나머지는 정상 표시(Task 3 테스트).
2. **공통 설정 파일이 없거나 깨졌을 때**: 없으면 서버 0대로 시작, YAML 이 깨졌으면 저장을 막고 오류를 보여 주되 앱과 홈은 뜬다(Task 2·5 테스트).
3. **서버 이름 중복**: 대소문자·앞뒤 공백만 다른 이름(`was-01` / ` WAS-01 `)도 같은 서버로 보고 막는다(Task 2 테스트).
4. **호스트 입력 실수**: 공백, `ssh://` 같은 스킴, `user@host` 형태를 막는다(Task 2 테스트).
5. **저장 중 실패**: 쓰는 도중 실패해도 기존 설정 파일이 남아 있어야 한다(임시 파일에 쓰고 바꿔 넣기, Task 2 테스트).

---

### Task 1: 패키지 뼈대와 데이터 폴더

**Files:**
- Create: `pyproject.toml`, `seccats/__init__.py`, `seccats/paths.py`
- Test: `tests/test_paths.py`

**Interfaces:**
- Produces:
  - `seccats.__version__ = "0.1.0"`, `seccats.APP_NAME = "보안냥이"`, `seccats.APP_ID = "security-cats"`
  - `paths.app_dir() -> Path` (만들어서 돌려준다), `paths.config_path() -> Path` (`app_dir()/"security-cats.yaml"`), `paths.log_path() -> Path` (`app_dir()/"security-cats.log"`), `paths.cat_dir(cat_id: str) -> Path` (`app_dir()/"cats"/cat_id`, 만들어서 돌려준다; id 는 `^[a-z][a-z0-9_]*$` 아니면 `ValueError`)

- [ ] **Step 1: 테스트 쓰기** — `tests/test_paths.py`

```python
def test_app_dir_uses_seccats_home(tmp_path, monkeypatch):
    monkeypatch.setenv("SECCATS_HOME", str(tmp_path / "home"))
    assert paths.app_dir() == tmp_path / "home" and (tmp_path / "home").is_dir()
    assert paths.config_path() == tmp_path / "home" / "security-cats.yaml"
    assert paths.log_path() == tmp_path / "home" / "security-cats.log"

def test_app_dir_defaults_to_appdata(tmp_path, monkeypatch):
    monkeypatch.delenv("SECCATS_HOME", raising=False)
    monkeypatch.setenv("APPDATA", str(tmp_path))
    assert paths.app_dir() == tmp_path / "security-cats"

def test_cat_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("SECCATS_HOME", str(tmp_path))
    assert paths.cat_dir("sleepy") == tmp_path / "cats" / "sleepy" and (tmp_path / "cats" / "sleepy").is_dir()
    with pytest.raises(ValueError):
        paths.cat_dir("../x")
```

- [ ] **Step 2: 실패 확인** — `.venv/Scripts/python -m pytest tests/test_paths.py -q -p no:cacheprovider` → import 오류

- [ ] **Step 3: 구현** — `pyproject.toml`: `[project] name="security-cats" version="0.1.0" requires-python=">=3.12"`, `dependencies = ["pywebview>=5", "paramiko>=3.4", "PyYAML>=6", "requests", "openpyxl>=3.1"]`, `[tool.pytest.ini_options] testpaths=["tests"] addopts="-p no:cacheprovider"`. `seccats/__init__.py`, `seccats/paths.py` (napi `napi/paths.py` 와 같은 방식).

- [ ] **Step 4: 통과 확인** — 같은 명령 → `3 passed`

- [ ] **Step 5: Commit** — `feat(seccats): 패키지 뼈대와 데이터 폴더`

---

### Task 2: 공통 서버 목록

**Files:**
- Create: `seccats/servers.py`
- Test: `tests/test_servers.py`

**Interfaces:**
- Produces:
  - `@dataclass Server: name: str; host: str; user: str; port: int = 22; auth: Literal["password", "key"] = "password"; key_file: str | None = None`
  - `class ServerError(Exception)` — 사용자에게 보여 줄 한국어 메시지
  - `load_servers(path: Path) -> list[Server]` — 파일 없으면 `[]`. YAML 문법 오류·형식 오류면 `ServerError("설정 파일을 읽지 못했어요: <이유>")`
  - `save_servers(path: Path, servers: list[Server]) -> None` — `{"version": 1, "servers": [...]}` 를 `<path>.part` 에 쓴 뒤 `replace`. UTF-8, `allow_unicode=True`, 키 순서 `name, host, port, user, auth, key_file`(key_file 이 None 이면 생략)
  - `validate_server(s: Server, others: list[Server]) -> list[str]` — 메시지 목록(아래 표, 이 문구 그대로)
  - `upsert_server(servers: list[Server], s: Server, original_name: str | None) -> list[Server]` — 이름 앞뒤 공백 정리 → 검증 → 실패면 `ServerError("\n".join(메시지))`. `original_name` 이 있으면 그 자리를 바꾸고(이름 바꾸기 허용), 없으면 끝에 추가. `auth == "password"` 면 `key_file=None` 으로 비운다. 원본 목록은 바꾸지 않고 새 목록을 돌려준다.
  - `remove_server(servers: list[Server], name: str) -> list[Server]` — 없으면 `ServerError("서버를 찾을 수 없어요: <name>")`

  | 조건 | 메시지 |
  |---|---|
  | 이름이 비었음 | `서버 이름을 넣어 주세요.` |
  | 이름 40자 초과 | `서버 이름은 40자까지 쓸 수 있어요.` |
  | 다른 서버와 이름이 같음(대소문자·앞뒤 공백 무시) | `같은 이름의 서버가 이미 있어요: <이름>` |
  | 호스트가 비었음 | `호스트를 넣어 주세요.` |
  | 호스트에 공백, `://`, `@`, `/` 가 있음 | `호스트에는 주소만 넣어 주세요 (예: 10.0.0.1, was01.example). 계정은 계정 칸에 넣어요.` |
  | 포트가 1~65535 정수가 아님 | `포트는 1~65535 사이의 숫자여야 해요.` |
  | 계정이 비었음 | `계정을 넣어 주세요.` |
  | auth 가 password/key 가 아님 | `인증 방식을 알 수 없어요: <값>` |
  | auth 가 key 인데 키 파일이 비었음 | `키 파일을 골라 주세요.` |

- [ ] **Step 1: 테스트 쓰기** — `tests/test_servers.py`, 테스트 이름과 핵심 단언:
  - `test_load_missing_file_is_empty` → `load_servers(tmp/"x.yaml") == []`
  - `test_save_and_load_roundtrip` → 두 서버(하나는 key 인증) 저장 후 불러오면 같음, 파일에 `key_file` 이 password 서버에는 없음, 한글 이름이 그대로 보임(`"웹 서버"` in text)
  - `test_load_broken_yaml_raises` → `"servers: [\n"` 저장 후 `ServerError` 메시지가 `"설정 파일을 읽지 못했어요"` 로 시작
  - `test_validate_messages` → 표의 각 줄마다 한 케이스(파라미터화), 메시지가 표와 정확히 같음
  - `test_duplicate_name_ignores_case_and_spaces` → `others=[Server("WAS-01","10.0.0.1","app")]`, `Server(" was-01 ", ...)` → 중복 메시지
  - `test_upsert_rename_and_clear_key_file` → `original_name="WAS-01"` 로 이름을 `WAS-02` 로 바꾸면 같은 자리, password 로 바꾸면 `key_file is None`; 자기 자신과는 중복이 아님
  - `test_save_failure_keeps_old_file` → 기존 파일 내용 저장 후 `yaml.safe_dump` 를 예외 내게 monkeypatch, `save_servers` 가 예외를 내도 기존 파일 내용 그대로, `.part` 없음
  - `test_remove_unknown_raises`

- [ ] **Step 2: 실패 확인** — `... -m pytest tests/test_servers.py` → import 오류
- [ ] **Step 3: 구현** (Interfaces 그대로)
- [ ] **Step 4: 통과 확인** — 전부 통과
- [ ] **Step 5: Commit** — `feat(seccats): 공통 서버 목록`

---

### Task 3: 고양이 약속과 브리핑 모으기

**Files:**
- Create: `seccats/contract.py`, `seccats/cats/__init__.py`, `seccats/cats/sleepy.py`, `seccats/cats/detective.py`
- Test: `tests/test_contract.py`

**Interfaces:**
- Consumes: Task 1 `paths.cat_dir`, Task 2 `Server`
- Produces:
  - `LEVELS = ("action", "warn", "review")`
  - `@dataclass(frozen=True) BriefItem: cat: str; level: str; title: str; detail: str; source: str; target: str = ""` — `source` 는 "라운드페이 API · 11/24 스캔" 같은 출처 한 줄, `target` 은 고양이 화면 안 위치(고양이가 정하는 문자열, [보기] 가 `#cat/<cat>/<target>` 로 이동)
  - `@dataclass(frozen=True) CatContext: data_dir: Path; servers: list[Server]`
  - `@dataclass(frozen=True) CatInfo: id: str; name: str; role: str; legacy: str; briefing: Callable[[CatContext], list[BriefItem]]`
  - `@dataclass HomeData: items: list[BriefItem]; badges: dict[str, dict[str, int]]` — badges 는 고양이마다 `{"action": n, "warn": n, "review": n}` (항목이 없는 고양이도 0 으로 들어 있음)
  - `collect_briefing(cats: list[CatInfo], ctx_for: Callable[[CatInfo], CatContext]) -> HomeData` — 정렬 규칙은 Global Constraints. 고양이의 `briefing` 이 예외를 내면 그 고양이 몫으로 `BriefItem(cat=id, level="review", title="브리핑을 읽지 못했어요", detail=f"{type(e).__name__}", source=name)` 하나를 넣고 `logging.getLogger("seccats").exception(...)` 으로 기록한 뒤 계속. 단계가 `LEVELS` 밖이면 `review` 로 바꾼다.
  - `home_summary(items: list[BriefItem], cats: list[CatInfo]) -> str` — 문구 고정:
    - 항목 0 개: `지금은 확인할 게 없어요. 고양이들이 조용히 지키고 있어요.`
    - 1 개 이상: `확인할 게 {n}건 있어요. 가장 급한 것부터 볼게요: {첫 항목 고양이 이름} · {첫 항목 title}`
  - `seccats.cats.CATS: list[CatInfo]` — `[sleepy.CAT, detective.CAT]`
    - `sleepy.CAT = CatInfo("sleepy", "냅냥", "잠든 API 찾기", "napi.exe", briefing=lambda ctx: [])`
    - `detective.CAT = CatInfo("detective", "탐정냥", "침해의심 IP 점검", "iptrace.exe", briefing=lambda ctx: [])`
    - (이 단계에서 진짜 고양이 브리핑은 빈 목록. 홈의 예시 항목은 목 API 에만 있다 — 실제 exe 에 가짜 항목이 보이면 안 되므로)

- [ ] **Step 1: 테스트 쓰기** — `tests/test_contract.py`:
  - `test_sorts_by_level_then_cat_order` → 고양이 A(순서 0)가 `review`·`warn`, 고양이 B 가 `action`·`warn` 을 주면 결과 순서 `B.action, A.warn, B.warn, A.review`
  - `test_badges_count_per_level_and_include_quiet_cats`
  - `test_failing_cat_becomes_review_item` → 한 고양이 briefing 이 `RuntimeError` 를 내면 그 자리에 title `"브리핑을 읽지 못했어요"`, 다른 고양이 항목은 그대로
  - `test_unknown_level_becomes_review`
  - `test_home_summary_texts` → 0개·2개 문구가 위와 정확히 같음
  - `test_registered_cats` → `[c.id for c in CATS] == ["sleepy", "detective"]`, 이름 `["냅냥", "탐정냥"]`, 브리핑 `[]`
- [ ] **Step 2: 실패 확인**
- [ ] **Step 3: 구현**
- [ ] **Step 4: 통과 확인**
- [ ] **Step 5: Commit** — `feat(seccats): 고양이 약속과 브리핑 모으기`

---

### Task 4: 앱 틀 — 시작 기록, WebView2 확인, 로딩 화면, 창

**Files:**
- Create: `seccats/startlog.py` (napi `napi/napi/startlog.py` 를 옮기고 이름만 바꿈), `seccats/__main__.py` (napi `napi/napi/__main__.py` 를 옮기고 이름만 바꿈), `scripts/seccats_launcher.py`
- Test: `tests/test_startlog.py` (napi `napi/tests/test_startlog.py` 를 옮김), `tests/test_main.py` (napi `napi/tests/test_api.py` 의 `__main__`·splash 부분: `FakeWebview`, `FakeSplash`, `main_env`, `test_main_*`, `test_splash_*`, `test_close_splash_later_*`, `test_webview2_available*` 를 옮김)

**Interfaces:**
- Consumes: Task 1 `paths.log_path`, Task 5 `Api` (main 이 `Api()` 를 만들고 창이 닫히면 `api._shutdown()` 을 부른다 — Task 5 전까지는 `seccats.api` 에 인자 없는 `class Api` 와 아무것도 안 하는 `_shutdown(self) -> None` 만 두고 Task 5 에서 채운다)
- Produces:
  - `startlog` 는 napi 와 같은 함수(`setup`, `environment`, `LoadWatch`, `not_loaded_message`, `first_error`, `_detach`), 로거 이름 `("seccats", "pywebview")`, `LOG_NAME = "security-cats.log"`, `environment()` 첫 조각 `f"security-cats {__version__}"`, 안내 문구의 "napi 화면" → "보안냥이 화면".
  - `__main__`: `TITLE = "보안냥이"`, `BACKGROUND = "#FBF7F2"`, `SPLASH_TIMEOUT = 15.0`, `webview2_version`, `webview2_available`, `splash`, `_close_splash`, `_close_splash_later`, `_start_log`, `main` — napi 와 같은 동작. 창 크기 `1280×820`, 최소 `(1000, 640)`, `ui_index_path()` 는 `seccats/ui/index.html`(PyInstaller 번들에서는 `_MEIPASS/seccats/ui/index.html`). 로딩 단계 문구는 napi 와 같음(`설정을 불러오는 중…` 78, `화면을 준비하는 중…` 85).
  - `scripts/seccats_launcher.py`: `from seccats.__main__ import main` 후 `main()`.

- [ ] **Step 1: 테스트 옮기기** — 옮긴 테스트에서 `napi` → `seccats`, `NAPI_HOME` → `SECCATS_HOME`, 로그 파일 이름·창 제목·문구를 위 값으로. 옮긴 뒤 단언 값이 이 Interfaces 와 맞는지 하나씩 확인한다.
- [ ] **Step 2: 실패 확인** — `... -m pytest tests/test_startlog.py tests/test_main.py` → import 오류
- [ ] **Step 3: 구현** — 두 파일을 옮기고 이름만 바꾼다. 동작은 바꾸지 않는다.
- [ ] **Step 4: 통과 확인** — 옮긴 테스트 전부 통과(napi 에서 통과하던 수와 같은지 적어 둔다)
- [ ] **Step 5: Commit** — `feat(seccats): 앱 틀(시작 기록, WebView2 확인, 로딩 화면)`

---

### Task 5: 화면용 API

**Files:**
- Create/Modify: `seccats/api.py`
- Test: `tests/test_api.py`

**Interfaces:**
- Consumes: Task 1~3
- Produces: `class Api` — 생성자 `Api(config_path: Path | None = None, cats: list[CatInfo] | None = None, today: Callable[[], date] = date.today, open_folder: Callable[[Path], None] = os.startfile)`(None 이면 `paths.config_path()`, `CATS`). 공개 메서드는 아래 여섯 개뿐이며 모두 `@_safe`(napi 와 같은 방식: `ServerError`·`_UserError` 는 `{"ok": False, "error": 메시지}`, 그 밖의 예외는 `{"ok": False, "error": "처리 중 오류가 발생했어요 (<예외 이름>)"}`):
  - `app_info() -> {"ok": True, "name": "보안냥이", "version": "0.1.0", "data_dir": str, "log_file": str}`
  - `get_home() -> {"ok": True, "today": "11월 26일 목요일", "summary": str, "items": [BriefItem 을 dict 로], "badges": {...}, "cats": [{"id","name","role","legacy"}]}` — 설정 파일이 깨졌으면 서버 목록 없이(`servers=[]`) 브리핑을 모으고 `"config_error": 메시지` 를 함께 준다
  - `list_servers() -> {"ok": True, "servers": [dict]}`
  - `save_server(server: dict, original_name: str | None = None) -> {"ok": True, "servers": [...]}` — 포트는 숫자 문자열도 받는다(정수 변환 실패는 포트 메시지)
  - `delete_server(name: str) -> {"ok": True, "servers": [...]}`
  - `open_data_folder() -> {"ok": True}`
  - `_shutdown(self) -> None` — 창이 닫힐 때 `__main__` 이 부른다. 이 단계에서는 할 일이 없다(고양이가 이사 오면 진행 중인 작업 취소를 여기에 붙인다).
  - 이 밖의 속성은 `_` 로 시작한다(pywebview 가 공개 속성을 JS 로 노출하므로).
- 요일 이름: `월 화 수 목 금 토 일` + `요일`.

- [ ] **Step 1: 테스트 쓰기** — `tests/test_api.py`:
  - `test_public_methods` → `sorted(n for n in dir(Api) if not n.startswith("_")) == ["app_info","delete_server","get_home","list_servers","open_data_folder","save_server"]`
  - `test_get_home_with_fake_cats` → 가짜 고양이 둘(하나는 action 항목), `today=lambda: date(2026,11,26)` → `today == "11월 26일 목요일"`, `items[0]["level"] == "action"`, `summary` 가 `home_summary` 와 같음
  - `test_get_home_survives_broken_config` → 깨진 YAML 이어도 `ok` True, `config_error` 있음
  - `test_save_list_delete_server` → 저장·이름 바꾸기·삭제가 파일에 반영
  - `test_save_server_reports_validation` → 빈 호스트면 `{"ok": False, "error": "호스트를 넣어 주세요."}`
  - `test_unexpected_error_is_generic` → `list_servers` 안에서 `RuntimeError("secret")` → 오류 문구에 `secret` 없음
  - `test_open_data_folder_calls_opener`
- [ ] **Step 2: 실패 확인**
- [ ] **Step 3: 구현**
- [ ] **Step 4: 통과 확인** — `tests` 전체 실행해서 Task 1~5 모두 통과
- [ ] **Step 5: Commit** — `feat(seccats): 화면용 API`

---

### Task 6: 화면 — 레일, 홈, 고양이 자리, 목 API

**Files:**
- Create: `seccats/ui/index.html`, `seccats/ui/css/app.css`, `seccats/ui/js/art.js`, `seccats/ui/js/shell.js`, `seccats/ui/js/home.js`, `seccats/ui/js/mock-api.js`, `seccats/ui/js/cats/sleepy.js`, `seccats/ui/js/cats/detective.js`
- Create (커밋 안 함): `.claude/launch.json` 에 `seccats-ui-mock` (`.venv/Scripts/python -m http.server 8770 --bind 127.0.0.1 --directory seccats/ui`)

**Interfaces:**
- Consumes: Task 5 `Api` 메서드 이름·반환 형태
- Produces (JS 전역):
  - `SecArt.full(id)`, `SecArt.face(id)` → SVG 문자열(고정 그림). `id ∈ {"boannyang","sleepy","detective"}`. 그림은 `cats-v3.html` 의 `defs`(`headCalico`, `headTabby`, `headTux`, `eyesSleep`, `eyesOpen`, `eyesCool`, `mouthW`, `headset`, `hat`, `pawPrint`, `napFull`, `detFull`, `secFull`)를 그대로 옮기고 `SecArt.ensureDefs(document)` 로 한 번 넣는다. 얼굴: boannyang = `headTux+eyesCool+mouthW`(헤드셋 없이, 레일용), sleepy = `headCalico+eyesSleep`, detective = `headTabby+eyesOpen`.
  - `SecCats.registerCat({id, mount(el, api, target)})` — 고양이 화면 등록. 이 단계의 sleepy·detective 는 같은 안내 화면을 그린다: 전신 그림 + 제목 `{이름} 자리예요` + 본문 `곧 이사 와요. 지금은 예전 프로그램({legacy})을 써 주세요.`
  - 라우팅: `#home`(기본), `#cat/<id>[/<target>]`, `#settings/servers`, `#settings/general`.
- 화면 구성(시안 `home-v3.html` 그대로, 문구 고정):
  - 레일(폭 74px): 보안냥이 얼굴 `홈` → 구분선 → 고양이마다 얼굴+이름(+배지: 항목 수, 빨강 = action 있음, 주황 = warn 만, 회색 = review 만, 0 이면 없음) → 점선 ＋ `곧 합류`(누르면 아무 일 없음, `aria-disabled`) → 맨 아래 ⚙ `설정`. 현재 위치는 `.on`.
  - 홈 위쪽: 보안냥이 전신(`secFull`) + 말풍선 `안녕하세요, 보안냥이예요.`(굵게) 줄바꿈 + `summary`.
  - 목록 제목: `확인할 것 {n}건` + 회색 `{today} · 고양이 {m}마리가 보고했어요`(m = 항목이 있는 고양이 수). 항목 0개면 제목과 목록을 그리지 않는다.
  - 항목 줄: 고양이 얼굴, `<b>{title}</b> · {detail}`, 아래 회색 `{고양이 이름} · {source}`, 오른쪽 `[보기]` → `#cat/{cat}/{target}`. 왼쪽 띠: action 빨강, warn 주황.
  - `config_error` 가 있으면 홈 맨 위에 `⚠ 설정 파일을 읽지 못했어요: {메시지}` 배너(설정 화면 링크 `설정 열기`).
- 목 API(`?mock=1` 일 때만, napi 방식): Task 5 의 여섯 메서드. 홈 예시는 시안과 같은 세 항목(탐정냥 action `조치 필요`/`203.0.113.7 이 웹쉘 경로에 200 응답을 받았어요`/`11/25 14:20 점검 · WAS-03`, 냅냥 warn `잠꼬대 2개`/`deprecated 인데 아직 호출되는 API가 있어요`/`주문 API · 11/24 스캔`, 탐정냥 review `검토 전 2건`/`확인 완료 표시를 안 한 점검이 있어요`/`점검 이력`), 서버 예시 두 대(`WAS-01 10.0.0.11 app`, `WEB-01 10.0.0.21 web key`). `?mock=1&empty=1` 이면 항목 0개.

- [ ] **Step 1: 목 UI 띄우기** — 브라우저 창에서 `seccats-ui-mock` 을 열고 `http://localhost:8770/?mock=1`
- [ ] **Step 2: 화면 만들기** (파일 목록 그대로)
- [ ] **Step 3: 시안과 비교** — `?mock=1` 화면을 `home-v3.html` 과 나란히 스크린샷으로 비교: 레일·배지 색·말풍선·항목 순서·띠 색이 같음. 콘솔 오류 0 개.
- [ ] **Step 4: 동작 확인** — `[보기]` 누르면 `#cat/detective/...` 로 가서 탐정냥 안내 화면, 레일 `냅냥` → 냅냥 안내 화면(문구가 위와 정확히 같음), `?mock=1&empty=1` → 말풍선 `지금은 확인할 게 없어요. …` 이고 목록 없음. 창 폭 1000px 에서 가로 스크롤 없음.
- [ ] **Step 5: Commit** — `feat(seccats): 화면 — 고양이 레일, 홈 브리핑, 고양이 자리`

---

### Task 7: 화면 — 설정(서버 목록·일반)

**Files:**
- Create: `seccats/ui/js/settings.js`; Modify: `seccats/ui/index.html`, `seccats/ui/css/app.css`, `seccats/ui/js/mock-api.js`

**Interfaces:**
- Consumes: Task 5 `list_servers`, `save_server`, `delete_server`, `app_info`, `open_data_folder`; Task 6 라우팅
- Produces:
  - `#settings/servers`: 왼쪽 서버 목록(이름·계정·호스트), `+ 서버 추가`. 오른쪽 폼: `이름`, `호스트`, `포트`(기본 22), `계정`, `인증 방식`(`비밀번호` / `키 파일` 두 버튼), `키 파일`(키 파일일 때만 보임), 안내 `비밀번호는 저장하지 않아요. 접속할 때 한 번 물어봐요.`, 버튼 `저장`·`삭제`. 저장 실패면 API 오류 메시지를 폼 위에 줄마다 보여 준다. 삭제는 `confirm("{이름} 서버를 지울까요?")` 후.
  - `#settings/general`: `버전 {version}`, `데이터 폴더 {data_dir}` + `[폴더 열기]`, `시작 기록 {log_file}`.
  - 탭 제목: `서버`, `일반`. 화면 제목 `설정`.
  - 목 API 의 `save_server` 는 Task 2 의 검증 메시지 중 `서버 이름을 넣어 주세요.`, `호스트를 넣어 주세요.`, `같은 이름의 서버가 이미 있어요: <이름>` 세 가지를 흉내 낸다.

- [ ] **Step 1: 화면 만들기**
- [ ] **Step 2: 동작 확인(목 UI)** — 서버 추가(`WAS-02`, `10.0.0.12`, `app`) → 목록에 나타남; 이름 비우고 저장 → `서버 이름을 넣어 주세요.`; `WAS-01` 로 추가 → 중복 메시지; 인증 방식 `키 파일` 을 누르면 키 파일 칸이 보이고 `비밀번호` 로 돌아가면 숨음; 삭제 확인 후 사라짐; 일반 탭 값 표시. 콘솔 오류 0 개.
- [ ] **Step 3: Commit** — `feat(seccats): 설정 화면 — 서버 목록, 일반`

---

### Task 8: 아이콘·로딩 이미지·빌드

**Files:**
- Create: `scripts/make_icon.py`, `scripts/make_splash.py`, `assets/security-cats.ico`, `assets/splash.png`, `security-cats.spec`, `scripts/build.ps1`, `scripts/pyi_shim/sitecustomize.py`(napi 것 복사)

**Interfaces:**
- Consumes: Task 4 `scripts/seccats_launcher.py`, `seccats/ui/**`
- Produces:
  - `make_icon.py`: napi `scripts/make_icon.py` 의 그리기 도구(`_cubic`, `_quad`, `_head_points`, 슈퍼샘플링 캔버스)를 옮겨 **보안냥이 얼굴**(턱시도: 검은 귀·머리 `#363b47`, 흰 이마줄과 입가 `#fffaf3`, 둥근 파란 눈 `#6fb6e8` + 동공 `#1f2a38` + 반짝이, 수평 눈꺼풀 선 `#d8dde5`, 분홍 코, `ω` 입; 좌표는 `cats-v3.html` 의 `headTux`·`eyesCool` 과 같음)을 256px 로 그려 `assets/security-cats.ico`(16·24·32·48·64·128·256) 저장. `draw() -> Image.Image` 를 내보낸다.
  - `make_splash.py`: napi 것과 같은 크기(560×300)·좌표, 그림은 `make_icon.draw()`, 제목 `보안냥이`, 부제 `보안 고양이들이 출근하는 중…`.
  - `security-cats.spec`: napi `napi.spec` 을 옮겨 이름만 바꿈 — 진입 `scripts/seccats_launcher.py`, datas `seccats/ui` → `seccats/ui`, 아이콘 `assets/security-cats.ico`, 로딩 이미지 `assets/splash.png`, exe 이름 `security-cats`, `SECCATS_ONEDIR` 환경 변수로 폴더형. 진행률 Tcl(`SPLASH_PROGRESS_TCL`)·비 ASCII 이스케이프·`.dist-info/*.txt` 제외는 그대로.
  - `scripts/build.ps1`: napi 것과 같은 방식, 결과 `dist\security-cats.exe: N MB` 출력.

- [ ] **Step 1: 그림 만들기** — `.venv/Scripts/python scripts/make_icon.py && .venv/Scripts/python scripts/make_splash.py`, 만든 `assets/splash.png` 와 아이콘 256px 를 열어 보안냥이 얼굴(파란 눈, 수평 눈꺼풀, 턱시도 무늬)인지 눈으로 확인
- [ ] **Step 2: 빌드** — `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/build.ps1` → `dist\security-cats.exe: ...MB` (실행하지 않는다). `git status` 에 `dist/`·`build/` 가 안 보이게 루트 `.gitignore` 에 `/dist/`, `/build/` 추가.
- [ ] **Step 3: Commit** — `build(seccats): 아이콘, 로딩 화면, exe 빌드`

---

### Task 9: README 와 마무리

**Files:** Modify: `README.md`

- [ ] **Step 1: README 고치기** — 지금 상태를 "2단계(본체)까지"로, 구조에 `seccats/`(본체), `tests/`, `assets/`, `scripts/` 추가. 본체 테스트·목 UI(`?mock=1`)·빌드(`scripts\build.ps1` → `dist\security-cats.exe`) 명령. "냅냥·탐정냥은 아직 이사 전이라 예전 프로그램을 써요."
- [ ] **Step 2: 전체 검사**

Run:
```bash
.venv/Scripts/python -m pytest tests -q -p no:cacheprovider 2>&1 | tail -1
(cd napi && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 ../.venv/Scripts/python -m pytest -q 2>&1 | tail -1)
(cd iptrace && ../.venv/Scripts/python -m pytest -q 2>&1 | tail -1)
.venv/Scripts/python -m pytest tools -q -p no:cacheprovider 2>&1 | tail -1
.venv/Scripts/python tools/scrub.py --map /e/workspace_claude/security-cats-scrub-map.json --check
```
Expected: 본체 전부 통과, napi `737 passed, 2 skipped`, iptrace `129 passed`, tools `6 passed`, `clean`

- [ ] **Step 3: Commit** — `docs: README 2단계(본체)`
- [ ] **Step 4: 사용자에게 보고** — `dist\security-cats.exe` 를 실제 PC 에서 띄워 홈(빈 목록 문구)·레일·설정(서버 추가·저장)·로딩 화면을 확인해 달라고 요청하고, `main` 병합·push 여부를 묻는다.
