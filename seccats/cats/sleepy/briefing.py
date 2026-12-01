"""냅냥 브리핑: 서비스마다 가장 최근 스캔 결과에서 홈에 올릴 "확인할 것"을 만든다 (설계 6절).

서버에 접속하지 않고 저장된 결과만 읽는다. 결과 파일을 못 읽는 서비스는 건너뛴다.
"""
from __future__ import annotations

import logging

from seccats.cats.sleepy.config import load_config
from seccats.cats.sleepy.legacy import legacy_status
from seccats.cats.sleepy.models import Status
from seccats.cats.sleepy.store import load_result, refresh_notes
from seccats.contract import BriefItem, CatContext

log = logging.getLogger("seccats")


def _date(scanned_at: str) -> str:
    s = scanned_at or ""
    return f"{s[5:7]}/{s[8:10]}" if len(s) >= 10 else s


def _item(level: str, title: str, detail: str, service: str, scanned_at: str) -> BriefItem:
    return BriefItem(cat="sleepy", level=level, title=title, detail=detail,
                     source=f"{service} · {_date(scanned_at)} 스캔", target=f"service/{service}")


def sleepy_briefing(ctx: CatContext) -> list[BriefItem]:
    config = ctx.data_dir / "config.yaml"
    if not config.exists():
        if legacy_status(ctx.data_dir)["available"]:
            return [BriefItem(cat="sleepy", level="review", title="예전 napi 설정이 있어요",
                              detail="냅냥으로 가져올 수 있어요", source="napi", target="import")]
        return []
    items: list[BriefItem] = []
    for svc in load_config(config).services:
        try:
            r = load_result(svc.name, ctx.data_dir / "results")
            if r is None:
                continue
            r = refresh_notes(r, svc.notes)
            talk = sum(1 for a in r.apis if a.status == Status.SLEEPTALK and a.note is None)
            ghost = sum(1 for a in r.apis if a.status == Status.GHOST)
            if talk:
                items.append(_item("warn", f"잠꼬대 {talk}개", "deprecated 인데 아직 호출되는 API가 있어요",
                                   svc.name, r.scanned_at))
            if ghost:
                items.append(_item("warn", f"유령 {ghost}개", "명세에 없는데 호출되는 API가 있어요",
                                   svc.name, r.scanned_at))
            if r.reliability.level == "low":
                reason = r.reliability.reasons[0] if r.reliability.reasons else "수집이 다 되지 않았어요"
                items.append(_item("review", "결과를 그대로 믿기 어려워요", reason, svc.name, r.scanned_at))
        except Exception:
            log.warning("냅냥 브리핑: %s 결과를 읽지 못해 건너뜀", svc.name, exc_info=True)
    return items
