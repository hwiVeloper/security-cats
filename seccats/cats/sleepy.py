"""냅냥 — 잠든 API 찾기. 3단계에서 napi 가 이사 온다. 그때까지는 빈 자리."""
from seccats.contract import CatInfo

CAT = CatInfo(id="sleepy", name="냅냥", role="잠든 API 찾기", legacy="napi.exe", briefing=lambda ctx: [])
