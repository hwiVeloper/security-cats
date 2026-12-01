"""냅냥 — 잠든 API 찾기. napi 를 옮겨 왔다 (napi/napi → seccats/cats/sleepy, import 만 바꿈)."""
from seccats.cats.sleepy.briefing import sleepy_briefing
from seccats.contract import CatInfo

CAT = CatInfo(id="sleepy", name="냅냥", role="잠든 API 찾기", legacy="napi.exe", briefing=sleepy_briefing)
