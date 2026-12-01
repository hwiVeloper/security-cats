"""탐정냥 — 침해의심 IP 점검 (옛 iptrace)."""
# 코어 모듈이 `from .. import __version__` 으로 읽으므로 다른 import 보다 먼저 정의한다.
from seccats import __version__  # noqa: F401  (코어의 이력·리포트에 남는 프로그램 버전)

APP_NAME = "보안냥이"

from seccats.cats.detective.briefing import detective_briefing  # noqa: E402
from seccats.contract import CatInfo  # noqa: E402

CAT = CatInfo(id="detective", name="탐정냥", role="침해의심 IP 점검", legacy="iptrace.exe", briefing=detective_briefing)
