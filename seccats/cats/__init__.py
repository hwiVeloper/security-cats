"""보안냥이에 붙은 고양이들. 레일에 이 순서로 선다."""
from seccats.cats import detective, sleepy
from seccats.contract import CatInfo

CATS: list[CatInfo] = [sleepy.CAT, detective.CAT]
