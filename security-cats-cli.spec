# -*- mode: python ; coding: utf-8 -*-
# 보안냥이 명령줄 도구 빌드: scripts/build.ps1 이 security-cats.spec 다음에 만든다.
# 결과: dist\security-cats-cli.exe (콘솔, 단일 파일). 명령·종료 코드는 예전 iptrace-cli 와 같다.
import os

# DRM이 entry_points.txt를 암호화해서 hook 자동 탐색이 불가능하다 (scripts/pyi_shim 참고).
import _pyinstaller_hooks_contrib

hookspath = _pyinstaller_hooks_contrib.get_hook_dirs()

a = Analysis(
    ["scripts/seccats_cli_launcher.py"],
    pathex=["."],
    # 실행에 필요한 데이터는 공격 규칙 하나뿐이다 (설정 파일은 첫 실행 때 기본값으로 만들어진다)
    datas=[("seccats/cats/detective/rules", "seccats/cats/detective/rules")],
    hiddenimports=[],
    hookspath=hookspath,
    excludes=["webview", "tkinter", "pytest", "setuptools", "pkg_resources", "_distutils_hack", "PyInstaller"],
)
# 패키지 정보 중 .txt(top_level.txt, entry_points.txt)는 실행에 쓰지 않는다. 문서 보안(DRM)이 .txt를 암호화해
# 깨진 파일이 섞이므로 넣지 않는다.
a.datas = [d for d in a.datas if not (".dist-info" in d[0].replace("\\", "/") and d[0].lower().endswith(".txt"))]
pyz = PYZ(a.pure)

exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name="security-cats-cli", console=True,
          icon="assets/security-cats.ico")
