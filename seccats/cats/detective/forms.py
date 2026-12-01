"""탐정냥 설정 초안 다루기 (iptrace gui/settings_page.py 의 collect·add_server·add_account 를 화면과 떼어 옮김).

화면(JS)은 설정 dict 를 그대로 고쳐서 보내고, 숫자 칸은 문자열로 올 수 있다. 비밀번호·API 키·메일 토큰은
설정과 따로 받아 메모리(Session)에 두고, [키 저장]·[토큰 저장]을 켰을 때만 Windows 계정으로 암호화해 설정에 넣는다.
"""
from __future__ import annotations

import copy
import re

from seccats.cats.detective.core import ai
from seccats.cats.detective.core import config as cfgmod
from seccats.cats.detective.session import Session

_NUMERIC = (("detect", "scan_404_threshold"), ("ssh", "connect_timeout"), ("ssh", "command_timeout"),
            ("ssh", "server_timeout"), ("ssh", "max_lines_per_file"), ("ssh", "workers"),
            ("ai", "max_lines"), ("ai", "timeout"), ("email", "timeout"))
_INT = re.compile(r"-?\d+")


def _num(v):
    if isinstance(v, str) and _INT.fullmatch(v.strip()):
        return int(v.strip())
    return v   # 숫자가 아니면 그대로 두어 [저장] 때 검사(config.validate)가 알려 준다


# iptrace 설정 화면(collect)이 앞뒤 빈칸을 지우던 글 칸. 키·토큰 앞 글자('Bearer ')는 뒤 빈칸이 뜻이 있어 그대로 둔다.
_STRIP = (("general", "save_dir"), ("general", "local_log_format"), ("detect", "signature_file"), ("ssh", "user"),
          ("ai", "url"), ("ai", "model"), ("ai", "key_header"), ("ai", "extra_headers"),
          ("email", "url"), ("email", "service_seq"), ("email", "token_header"), ("email", "sender"), ("email", "to"),
          ("email", "cc"), ("email", "title_prefix"), ("email", "success_code"), ("email", "extra_headers"))
_STRIP_SERVER = ("name", "host", "port", "user", "key_file")


def _strip(v):
    return v.strip() if isinstance(v, str) else v


def coerce_numbers(draft: dict) -> dict:
    """화면에서 온 초안: 글 칸 앞뒤 빈칸을 지우고, 숫자 칸은 숫자로 바꾼다 (원본 settings_page.collect)."""
    out = copy.deepcopy(draft)
    for sec, key in _STRIP:
        if key in out.get(sec, {}):
            out[sec][key] = _strip(out[sec][key])
    for s in out.get("servers", []):
        for key in _STRIP_SERVER:
            if key in s:
                s[key] = _strip(s[key])
    for sec, key in _NUMERIC:
        if key in out.get(sec, {}):
            out[sec][key] = _num(out[sec][key])
    for s in out.get("servers", []):
        if "port" in s:
            s["port"] = _num(s["port"])
    return out


def new_server(draft: dict, after: str | None) -> tuple[dict, int, str]:
    """[+ 서버 추가] (after 없음) / [+ 같은 서버에 계정 추가] (after = 지금 서버 이름). (서버, 넣을 위치, 안내)"""
    servers = draft.get("servers", [])
    names = {s["name"] for s in servers}
    src_i = next((i for i, s in enumerate(servers) if s["name"] == after), None) if after else None
    if src_i is None:
        n = len(servers) + 1
        name = next(f"web{i:02d}" for i in range(n, n + 100) if f"web{i:02d}" not in names)
        return dict(copy.deepcopy(cfgmod.SERVER_DEFAULTS), name=name), len(servers), ""
    src = servers[src_i]
    # 이름 전체 뒤에 번호를 붙인다 (M-web01-api -> M-web01-api-2). 이미 번호가 있으면 다음 번호로
    base = re.sub(r"-\d+$", "", src["name"]) or src["name"]
    name = next(f"{base}-{i}" for i in range(2, 1000) if f"{base}-{i}" not in names)
    return (dict(copy.deepcopy(src), name=name, user=""), src_i + 1,
            f"'{name}'을 추가했습니다. 필요하면 이름을 바꾸고, 계정·로그 경로를 입력한 뒤 [저장]하세요.")


def _saved(section: dict, field: str, typed: str, remembered: str, save: bool) -> None:
    if not save:
        section[field] = ""
    elif typed or not section.get(field):
        value = typed or remembered
        try:
            section[field] = ai.protect(value) if value else ""
        except (OSError, AttributeError, ai.AiError):
            section[field] = ""


def apply_secrets(cfg: dict, secrets: dict, session: Session) -> None:
    """secrets = {passwords: {서버 이름: 비밀번호}, ai_key, ai_save, mail_token, mail_save} (없는 키는 건드리지 않음)."""
    for name, pw in (secrets.get("passwords") or {}).items():
        if not pw:
            continue
        Session.check_ascii(pw)
        try:
            server = cfgmod.server_by_name(cfg, name)
        except KeyError:
            continue
        # 비밀번호는 설정 파일에 저장하지 않고, 프로그램이 켜져 있는 동안만 '계정@주소:포트' 단위로 기억한다
        session.passwords[cfgmod.password_key(cfg, server)] = pw
    key = (secrets.get("ai_key") or "").strip()
    token = (secrets.get("mail_token") or "").strip()
    Session.check_ascii(key)
    Session.check_ascii(token)
    if key:
        session.ai_key = key
    if token:
        session.mail_token = token
    if "ai_save" in secrets:
        _saved(cfg["ai"], "key_saved", key, session.ai_key, bool(secrets["ai_save"]))
    if "mail_save" in secrets:
        _saved(cfg["email"], "token_saved", token, session.mail_token, bool(secrets["mail_save"]))
