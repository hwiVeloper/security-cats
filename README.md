# 보안냥이 (security-cats)

보안 대응 기능을 고양이로 하나씩 붙여 가는 데스크톱 프로그램이에요. 보안 전문가 고양이 **보안냥이**가 본체이고, 기능마다 고양이가 한 마리씩 있어요.

| 고양이 | 하는 일 | 이관 전 프로그램 |
|---|---|---|
| 냅냥 | 안 쓰는(잠든) API 찾기 | `napi/` |
| 탐정냥 | 침해의심 IP 점검 | `iptrace/` |

## 지금 상태

**4단계(탐정냥 이사)까지 끝났어요.** 보안냥이 본체(홈·고양이 레일·설정)에 냅냥과 탐정냥이 들어왔어요.

- **냅냥**은 napi 와 같은 화면·기능이고, 홈에 냅냥 브리핑(메모 없는 잠꼬대, 유령, 결과 신뢰도 낮음)이 떠요.
  예전 napi 데이터(`%APPDATA%\napi`)는 냅냥 화면의 **예전 napi 설정이 있어요 → 가져오기**로 옮겨요(복사만, 원본 유지, 이미 있는 파일은 덮어쓰지 않음).
- **탐정냥**은 iptrace 와 같은 기능을 웹 화면으로 새로 만든 것이에요: 로그 점검(IP 입력·기간·서버, 진행, 결과·근거·원본 줄,
  보고서 HTML/엑셀, 회신 요약, AI 분석, 이메일), 점검 이력(검토 상태·메모), 서버 설정. 문구도 iptrace 그대로예요.
  홈에는 탐정냥 브리핑(조치 필요 점검, 검토 전 위험 IP, 그 밖의 검토 전 점검)이 떠요. 점검 이력에서 "확인 완료"로 바꾸면 사라져요.
- **예전 iptrace 데이터**는 탐정냥 [서버 설정] 탭의 **iptrace 폴더에서 가져오기**로 옮겨요. `iptrace.exe` 가 있던 폴더를 고르면
  `config\config.json`, `config\known_hosts`, `data\history.db`(그리고 더 새 버전이면 `rules\signatures.json`)를 복사해요.
  탐정냥에 서버나 점검 이력이 없을 때만 가져오고, 원본은 그대로 둬요. 저장해 둔 AI 키·메일 토큰은 다른 PC·계정에서는 풀리지 않아 다시 넣어야 해요.
- **명령줄**은 `security-cats-cli.exe` 예요. 명령과 종료 코드(0 접속 없음 / 1 접속 있음 / 2 오류 / 3 일부 실패)는 iptrace-cli 와 같아요.

  ```powershell
  security-cats-cli.exe check --ip 203.0.113.45 --days 7 -o 결과.xlsx
  security-cats-cli.exe doctor
  ```

| 폴더 | 내용 |
|---|---|
| `seccats/` | 보안냥이 본체 (창·로딩 화면·시작 기록, 고양이 약속, 공통 서버 목록, 화면 `seccats/ui/`) |
| `seccats/cats/sleepy/`, `seccats/ui/cats/sleepy/` | 냅냥 (napi 를 옮겨 온 것) |
| `seccats/cats/detective/`, `seccats/ui/cats/detective/` | 탐정냥 (iptrace 점검 로직을 옮겨 오고 화면은 웹으로 새로 만든 것), `seccats/cli.py` 명령줄 |
| `tests/`, `tests/sleepy/`, `tests/detective/` | 본체·냅냥·탐정냥 테스트 |
| `assets/`, `scripts/`, `security-cats.spec`, `security-cats-cli.spec` | 아이콘·로딩 이미지, 빌드 |
| `napi/` | napi 원본(커밋 이력 포함). 냅냥으로 옮겨 왔고, 6단계에서 지워요 |
| `iptrace/` | iptrace 기준본(v1.1.0, 메일 기능 포함). 탐정냥으로 옮겨 왔고, 6단계에서 지워요 |
| `tools/` | 공개 저장소용 사내 정보 검사 도구 |

`napi/`·`iptrace/` 는 이관용 원본이라, 본체로 다 옮기면 6단계에서 지워요. 단계는 설계 문서 9절을 보세요.

데이터는 `%APPDATA%\security-cats\` 에 저장해요(설정 `security-cats.yaml`, 시작 기록 `security-cats.log`, 냅냥 `cats\sleepy\`,
탐정냥 `cats\detective\` — 안쪽 배치는 iptrace 와 같아요: `config\`, `data\history.db`, `rules\`, `logs\audit.log`). 비밀번호는 저장하지 않아요.

## 문서

- 설계: [docs/superpowers/specs/2026-11-26-security-cats-design.md](docs/superpowers/specs/2026-11-26-security-cats-design.md)
- 고양이·홈 화면 시안: [docs/superpowers/specs/2026-11-26-security-cats-mockups/](docs/superpowers/specs/2026-11-26-security-cats-mockups/) (브라우저로 열기)
- 단계별 구현 계획: [docs/superpowers/plans/](docs/superpowers/plans/)

## 개발 준비

Windows, Python 3.12. 저장소 루트에 가상환경 하나를 만들고 두 프로그램이 같이 써요.

```powershell
C:\Python312\python -m venv .venv
.venv\Scripts\python -m pip install "pywebview>=5" "paramiko>=3.4" "PyYAML>=6" requests "openpyxl>=3.1" pytest pyinstaller Pillow git-filter-repo
```

폐쇄망에서는 `--find-links <wheelhouse 폴더>` 를 붙여 미리 받아 둔 wheel 로 설치해요.

## 테스트

이 PC 처럼 문서 보안(DRM)이 패키지 정보 파일(`.txt`)을 암호화하는 환경에서는 pytest 플러그인 자동 로드를 끄고 돌려요.

```powershell
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = "1"
.venv\Scripts\python -m pytest tests -q
cd napi; ..\.venv\Scripts\python -m pytest -q; cd ..
cd iptrace; ..\.venv\Scripts\python -m pytest -q; cd ..
.venv\Scripts\python -m pytest tools -q -p no:cacheprovider
```

냅냥(napi) 테스트 일부는 `bash` 가 있어야 돌아요(원격 명령을 실제로 실행해 봄). PowerShell 에서 돌리면 그 테스트들은 건너뛰어요. Git for Windows 의 bash 에서 돌리면 전부 돌아요.

## 화면 미리보기 (목 API)

```powershell
.venv\Scripts\python -m http.server 8770 --bind 127.0.0.1 --directory seccats\ui
```

브라우저에서 `http://localhost:8770/?mock=1` 을 열어요. `?mock=1&empty=1` 은 확인할 것이 없는 홈(탐정냥은 서버·이력 없음 → iptrace 가져오기 카드),
`?mock=1&legacy=1#cat/sleepy` 는 예전 napi 설정 가져오기 카드, `?mock=1&ai=1&mail=1#cat/detective` 는 AI 분석·이메일을 켠 탐정냥이에요.

## 빌드

```powershell
powershell -File scripts\build.ps1
powershell -File napi\scripts\build.ps1
cd iptrace; ..\.venv\Scripts\python -m PyInstaller build\iptrace.spec --clean --noconfirm; cd ..
```

결과: `dist\security-cats.exe`(보안냥이), `dist\security-cats-cli.exe`(명령줄), `napi\dist\napi.exe`, `iptrace\dist\iptrace\iptrace.exe`·`iptrace-cli.exe`.

## 사내 정보

이 저장소는 공개 저장소예요.

- iptrace 의 메일 발송 주소·받는 사람·로그 경로 기본값은 **가짜 값**이에요(`https://internal.mailapi.com`, `security@foo.bar`, `/data/webserver/...`). 실제 값은 프로그램 설정 화면에서 넣어요.
- 실제 회사 정보(주소, 메일, 서버 경로 등)는 코드·문서·테스트·커밋 메시지 어디에도 커밋하지 않아요.
- push 하기 전에 검사해요. 치환표(원래 값 ↔ 가짜 값)는 저장소 밖 JSON 파일에 두고 넘겨요.

  ```powershell
  .venv\Scripts\python tools\scrub.py --map <저장소 밖 치환표.json> --check
  ```

  `clean` 이 나와야 push 해요.
