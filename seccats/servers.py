"""공통 서버 목록. 고양이들은 여기 등록된 서버를 골라 쓴다. 비밀번호는 저장하지 않는다."""
from __future__ import annotations

import ipaddress
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Literal

import yaml

_AUTHS = ("password", "key")
_NAME_MAX = 40
_HOST_BAD = (" ", "\t", "://", "@", "/")
_HOST_MSG = "호스트에는 주소만 넣어 주세요 (예: 10.0.0.1, was01.example). 계정은 계정 칸에 넣어요."
_FIELDS = ("name", "host", "port", "user", "auth", "key_file")


class ServerError(Exception):
    """사용자에게 그대로 보여 줄 한국어 메시지."""


@dataclass
class Server:
    name: str
    host: str
    user: str
    port: int = 22
    auth: Literal["password", "key"] = "password"
    key_file: str | None = None


def _bad_host(host: str) -> bool:
    """주소만 받는다: 공백(전각 포함)·스킴·계정·경로·역슬래시·포트(:22)를 막는다. IPv6 주소의 : 는 허용."""
    if any(ch.isspace() for ch in host) or any(b in host for b in _HOST_BAD) or "\\" in host:
        return True
    if ":" in host:
        try:
            ipaddress.IPv6Address(host)
        except ValueError:
            return True
    return False


def _key(name: str) -> str:
    return name.strip().casefold()


def load_servers(path: Path) -> list[Server]:
    path = Path(path)
    if not path.exists():
        return []
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        rows = data.get("servers") or []
        return [Server(name=str(r["name"]), host=str(r["host"]), user=str(r["user"]),
                       port=int(r.get("port", 22)), auth=str(r.get("auth", "password")),
                       key_file=r.get("key_file")) for r in rows]
    except (OSError, yaml.YAMLError, AttributeError, KeyError, TypeError, ValueError) as e:
        raise ServerError(f"설정 파일을 읽지 못했어요: {type(e).__name__} {e}".strip()) from None


def save_servers(path: Path, servers: list[Server]) -> None:
    """임시 파일에 다 쓴 뒤 바꿔 넣는다. 도중에 실패해도 기존 파일은 그대로 남는다."""
    path = Path(path)
    rows = []
    for s in servers:
        row = {k: getattr(s, k) for k in _FIELDS}
        if row["key_file"] is None:
            del row["key_file"]
        rows.append(row)
    tmp = path.with_name(path.name + ".part")
    try:
        text = yaml.safe_dump({"version": 1, "servers": rows}, allow_unicode=True, sort_keys=False)
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def validate_server(s: Server, others: list[Server]) -> list[str]:
    msgs = []
    name = s.name or ""
    if not name.strip():
        msgs.append("서버 이름을 넣어 주세요.")
    elif len(name.strip()) > _NAME_MAX:
        msgs.append("서버 이름은 40자까지 쓸 수 있어요.")
    elif any(_key(o.name) == _key(name) for o in others):
        msgs.append(f"같은 이름의 서버가 이미 있어요: {name}")
    host = s.host or ""
    if not host.strip():
        msgs.append("호스트를 넣어 주세요.")
    elif _bad_host(host):
        msgs.append(_HOST_MSG)
    if isinstance(s.port, bool) or not isinstance(s.port, int) or not 1 <= s.port <= 65535:
        msgs.append("포트는 1~65535 사이의 숫자여야 해요.")
    if not (s.user or "").strip():
        msgs.append("계정을 넣어 주세요.")
    if s.auth not in _AUTHS:
        msgs.append(f"인증 방식을 알 수 없어요: {s.auth}")
    elif s.auth == "key" and not (s.key_file or "").strip():
        msgs.append("키 파일을 골라 주세요.")
    return msgs


def upsert_server(servers: list[Server], s: Server, original_name: str | None) -> list[Server]:
    s = replace(s, name=(s.name or "").strip(), host=(s.host or "").strip(), user=(s.user or "").strip(),
                key_file=s.key_file if s.auth == "key" else None)
    idx = None
    if original_name is not None:
        idx = next((i for i, o in enumerate(servers) if _key(o.name) == _key(original_name)), None)
        if idx is None:
            raise ServerError(f"서버를 찾을 수 없어요: {original_name}")
    others = [o for i, o in enumerate(servers) if i != idx]
    msgs = validate_server(s, others)
    if msgs:
        raise ServerError("\n".join(msgs))
    out = list(servers)
    if idx is None:
        out.append(s)
    else:
        out[idx] = s
    return out


def remove_server(servers: list[Server], name: str) -> list[Server]:
    out = [o for o in servers if _key(o.name) != _key(name)]
    if len(out) == len(servers):
        raise ServerError(f"서버를 찾을 수 없어요: {name}")
    return out
