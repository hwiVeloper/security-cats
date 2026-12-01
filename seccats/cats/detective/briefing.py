"""탐정냥 브리핑: 점검 이력 전체의 검토 상태로 '확인할 것'을 만든다 (스펙 6절).

- 검토 "조치 필요" → 조치 필요(점검마다 한 줄)
- "검토 전" + 위험(CRITICAL·HIGH) IP 가 있는 점검 → 조치 필요(점검마다 한 줄)
- 그 밖의 "검토 전" → 확인(건수로 묶어 한 줄)
점검 이력에서 "확인 완료"로 바꾸면 사라진다. 서버에 접속하지 않고, 이력 파일도 만들지 않는다(읽기 전용).
"""
from __future__ import annotations

import logging
import sqlite3
from datetime import datetime

from seccats.cats.detective.core import history
from seccats.contract import BriefItem, CatContext

log = logging.getLogger("seccats")

_CAT = "detective"


def _when(started: str) -> str:
    try:
        return datetime.fromisoformat(started).strftime("%m/%d %H:%M")
    except (TypeError, ValueError):
        return str(started or "")


def _checks(db) -> list[dict]:
    con = sqlite3.connect(f"{db.as_uri()}?mode=ro", uri=True)
    try:
        con.row_factory = sqlite3.Row
        rows = con.execute("SELECT * FROM checks WHERE review != '확인 완료' ORDER BY started DESC, id DESC").fetchall()
        return [history._decode(r) for r in rows]
    finally:
        con.close()


def detective_briefing(ctx: CatContext) -> list[BriefItem]:
    db = ctx.data_dir / "data" / "history.db"
    if not db.is_file():
        return []
    try:
        checks = _checks(db)
    except (sqlite3.Error, ValueError) as e:
        log.warning("탐정냥 점검 이력을 읽지 못했어요: %s", e)
        return []
    items: list[BriefItem] = []
    pending = 0
    for c in checks:
        n = len(c["iocs"])
        source, target = f"{_when(c['started'])} 점검", f"history/{c['id']}"
        if c["review"] == "조치 필요":
            memo = (c.get("memo") or "").strip().splitlines()
            items.append(BriefItem(_CAT, "action", "조치가 필요한 점검이에요", memo[0] if memo else f"IP {n}개 점검",
                                   source, target))
        elif (c["counts"] or {}).get("danger", 0) > 0:
            items.append(BriefItem(_CAT, "action", f"위험 IP {c['counts']['danger']}개가 나왔어요",
                                   f"검토 전 · IP {n}개 점검", source, target))
        else:
            pending += 1
    if pending:
        items.append(BriefItem(_CAT, "review", f"검토 전 점검 {pending}건", "점검 이력에서 확인 완료로 바꿔 주세요",
                               "점검 이력", "history"))
    return items
