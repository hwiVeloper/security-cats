"""탐정냥이 쓰는 파일·폴더 창 (pywebview). 테스트는 DetectiveApi(dialogs=...) 로 바꿔 끼운다.

pywebview(webview.util.parse_file_type)는 "이름 (*.확장자;*.확장자)" 꼴만 받고, 이름에는 글자·숫자·공백만 쓸 수 있다.
"""
from __future__ import annotations

FILE_TYPES = {
    "ioc": ("IP 목록 (*.txt;*.csv;*.list)", "모든 파일 (*.*)"),
    "key": ("모든 파일 (*.*)",),
    "rules": ("규칙 파일 (*.json)", "모든 파일 (*.*)"),
    "report": ("HTML 보고서 (*.html)", "Excel (*.xlsx)"),
}


def _first(picked) -> str | None:
    if not picked:
        return None
    if isinstance(picked, (list, tuple)):
        return str(picked[0])
    return str(picked)


def open_file(kind: str) -> str | None:
    import webview
    return _first(webview.windows[0].create_file_dialog(webview.FileDialog.OPEN, file_types=FILE_TYPES[kind]))


def save_file(default_name: str, kind: str, directory: str = "") -> str | None:
    import webview
    return _first(webview.windows[0].create_file_dialog(
        webview.FileDialog.SAVE, directory=directory, save_filename=default_name, file_types=FILE_TYPES[kind]))


def pick_folder(title: str) -> str | None:
    import webview
    # pywebview 6 의 폴더 창은 제목을 받지 않는다. 제목은 화면 쪽 안내 글로 보여 준다.
    return _first(webview.windows[0].create_file_dialog(webview.FileDialog.FOLDER))


def open_path(path: str) -> None:
    import os
    os.startfile(path)  # noqa: S606 - 사용자가 고른 보고서 파일·폴더를 연다


DEFAULT = {"open_file": open_file, "save_file": save_file, "pick_folder": pick_folder, "open_path": open_path}
