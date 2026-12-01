"""탐정냥 — 침해의심 IP 점검. 4단계에서 iptrace 가 이사 온다. 그때까지는 빈 자리."""
from seccats.contract import CatInfo

CAT = CatInfo(id="detective", name="탐정냥", role="침해의심 IP 점검", legacy="iptrace.exe", briefing=lambda ctx: [])
