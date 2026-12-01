"""본체와 고양이의 약속.

고양이 하나 = CatInfo 하나. 본체는 고양이들의 브리핑(briefing)을 모아 급한 순으로 정렬하고,
레일 배지와 홈 말풍선 요약을 만든다. 브리핑은 저장된 최근 결과만 읽고 서버에 접속하지 않는다.
"""
from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path

from seccats.servers import Server

LEVELS = ("action", "warn", "review")  # 조치 필요 → 주의 → 확인
log = logging.getLogger("seccats")


@dataclass(frozen=True)
class BriefItem:
    cat: str
    level: str
    title: str
    detail: str
    source: str
    target: str = ""  # 고양이 화면 안 위치. [보기]는 #cat/<cat>/<target> 으로 이동


@dataclass(frozen=True)
class CatContext:
    data_dir: Path
    servers: list[Server]


@dataclass(frozen=True)
class CatInfo:
    id: str
    name: str
    role: str
    legacy: str  # 이사 오기 전 프로그램 이름
    briefing: Callable[[CatContext], list[BriefItem]]


@dataclass
class HomeData:
    items: list[BriefItem]
    badges: dict[str, dict[str, int]] = field(default_factory=dict)


def collect_briefing(cats: list[CatInfo], ctx_for: Callable[[CatInfo], CatContext]) -> HomeData:
    ranked: list[tuple[int, int, int, BriefItem]] = []
    for order, c in enumerate(cats):
        try:
            items = list(c.briefing(ctx_for(c)))
            for item in items:
                if not isinstance(item, BriefItem):
                    raise TypeError(f"BriefItem 이 아닌 항목: {type(item).__name__}")
        except Exception as e:  # 고양이 하나가 실패하거나 엉뚱한 항목을 줘도 홈은 뜬다
            log.exception("%s 브리핑 실패", c.id)
            items = [BriefItem(cat=c.id, level="review", title="브리핑을 읽지 못했어요",
                               detail=type(e).__name__, source=c.name)]
        for n, item in enumerate(items):
            if item.level not in LEVELS:
                item = replace(item, level="review")
            ranked.append((LEVELS.index(item.level), order, n, item))
    ranked.sort(key=lambda r: r[:3])
    items = [r[3] for r in ranked]
    badges = {c.id: {lv: 0 for lv in LEVELS} for c in cats}
    for item in items:
        if item.cat in badges:
            badges[item.cat][item.level] += 1
    return HomeData(items=items, badges=badges)


def home_summary(items: list[BriefItem], cats: list[CatInfo]) -> str:
    if not items:
        return "지금은 확인할 게 없어요. 고양이들이 조용히 지키고 있어요."
    names = {c.id: c.name for c in cats}
    first = items[0]
    return (f"확인할 게 {len(items)}건 있어요. 가장 급한 것부터 볼게요: "
            f"{names.get(first.cat, first.cat)} · {first.title}")
