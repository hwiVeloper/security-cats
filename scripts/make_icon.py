"""보안냥이 얼굴(턱시도 고양이, 둥근 파란 눈 + 수평 눈꺼풀)을 Pillow 로 그려 assets/security-cats.ico 를 만든다.

좌표는 시안 cats-v3.html 의 headTux·eyesCool·mouthW 와 같다. 그리기 도구는 napi scripts/make_icon.py 에서 옮겼다.
사용: .venv/Scripts/python scripts/make_icon.py  (결과 파일은 저장소에 포함)
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
OUT_ICO = ROOT / "assets" / "security-cats.ico"

SIZE = 256
SS = 4  # 슈퍼샘플링 배율
VIEW = (36, 36, 128, 132)  # 그릴 영역 (x, y, w, h)
FUR = (0x36, 0x3B, 0x47, 255)
LINE = (0x24, 0x1C, 0x17, 255)
CREAM = (0xFF, 0xFA, 0xF3, 255)
PINK_IN = (0xFF, 0xB3, 0xBD, 255)
BLUSH = (0xFF, 0x9E, 0xB0, int(255 * .55))
NOSE = (0xFF, 0x8F, 0xA3, 255)
IRIS = (0x6F, 0xB6, 0xE8, 255)
PUPIL = (0x1F, 0x2A, 0x38, 255)
WHITE = (0xFF, 0xFF, 0xFF, 255)
LID = (0xD8, 0xDD, 0xE5, 255)
MOUTH = (0x5A, 0x3D, 0x2B, 255)
HEAD = [(46, 118), (46, 80, 70, 68, 100, 68), (130, 68, 154, 80, 154, 118),
        (154, 148, 132, 160, 100, 160), (68, 160, 46, 148, 46, 118)]
LID_Y = 108.6  # 이 선 위쪽은 눈꺼풀로 가린다 (냉철한 눈)


def _cubic(p0, p1, p2, p3, n=40):
    return [((1 - t) ** 3 * p0[0] + 3 * (1 - t) ** 2 * t * p1[0] + 3 * (1 - t) * t * t * p2[0] + t ** 3 * p3[0],
             (1 - t) ** 3 * p0[1] + 3 * (1 - t) ** 2 * t * p1[1] + 3 * (1 - t) * t * t * p2[1] + t ** 3 * p3[1])
            for t in (i / n for i in range(n + 1))]


def _quad(p0, p1, p2, n=24):
    return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
             (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1])
            for t in (i / n for i in range(n + 1))]


def _head_points():
    pts, cur = [], HEAD[0]
    for seg in HEAD[1:]:
        pts += _cubic(cur, seg[0:2], seg[2:4], seg[4:6])
        cur = seg[4:6]
    return pts


class Canvas:
    def __init__(self):
        self.k = SIZE * SS / VIEW[3]
        self.ox = (SIZE * SS - VIEW[2] * self.k) / 2
        self.img = Image.new("RGBA", (SIZE * SS, SIZE * SS), (0, 0, 0, 0))

    def p(self, pt):
        return ((pt[0] - VIEW[0]) * self.k + self.ox, (pt[1] - VIEW[1]) * self.k)

    def layer(self):
        return Image.new("RGBA", self.img.size, (0, 0, 0, 0))

    def mask(self, pts):
        m = Image.new("L", self.img.size, 0)
        ImageDraw.Draw(m).polygon([self.p(q) for q in pts], fill=255)
        return m

    def _clip(self, layer, mask):
        if mask is None:
            return layer
        clipped = self.layer()
        clipped.paste(layer, mask=mask)
        return clipped

    def poly(self, pts, fill=None, outline=None, width=0, mask=None):
        layer = self.layer()
        d = ImageDraw.Draw(layer)
        xy = [self.p(q) for q in pts]
        if fill:
            d.polygon(xy, fill=fill)
        if outline:
            self._stroke(d, xy + [xy[0]], width, outline)
        self.img = Image.alpha_composite(self.img, self._clip(layer, mask))

    def ellipse(self, cx, cy, rx, ry, fill, mask=None):
        layer = self.layer()
        (x0, y0), (x1, y1) = self.p((cx - rx, cy - ry)), self.p((cx + rx, cy + ry))
        ImageDraw.Draw(layer).ellipse([x0, y0, x1, y1], fill=fill)
        self.img = Image.alpha_composite(self.img, self._clip(layer, mask))

    def line(self, pts, width, color):
        layer = self.layer()
        self._stroke(ImageDraw.Draw(layer), [self.p(q) for q in pts], width, color, caps=True)
        self.img = Image.alpha_composite(self.img, layer)

    def _stroke(self, d, xy, width, color, caps=False):
        w = max(1, round(width * self.k))
        d.line(xy, fill=color, width=w, joint="curve")
        r = w / 2
        for x, y in (xy if caps else xy[:-1]):  # 둥근 이음/끝
            d.ellipse([x - r, y - r, x + r, y + r], fill=color)


def draw() -> Image.Image:
    c = Canvas()
    left = [(58, 96), (52, 54)] + _quad((52, 54), (53, 45), (61, 49)) + [(92, 74)]
    right = [(108, 74), (139, 49)] + _quad((139, 49), (147, 45), (148, 54)) + [(142, 96)]
    c.poly(left, FUR, LINE, 4)
    c.poly([(62, 86), (59, 61), (80, 76)], PINK_IN)
    c.poly(right, FUR, LINE, 4)
    c.poly([(120, 76), (141, 61), (138, 86)], PINK_IN)
    head = _head_points()
    c.poly(head, FUR)
    hmask = c.mask(head)
    c.poly([(100, 82), (86, 126)] + _quad((86, 126), (100, 146), (114, 126)), CREAM, mask=hmask)  # 이마줄
    c.ellipse(100, 138, 30, 21, CREAM, hmask)  # 입가
    c.poly(head, None, LINE, 4)
    c.ellipse(78, 140, 7, 4, BLUSH)
    c.ellipse(122, 140, 7, 4, BLUSH)
    c.ellipse(100, 126, 3.6, 2.6, NOSE)
    # 둥근 파란 눈: 위쪽은 눈꺼풀(LID_Y)로 잘라 수평으로 반쯤 덮는다
    emask = c.mask([(60, LID_Y), (140, LID_Y), (140, 140), (60, 140)])
    for cx in (77, 123):
        c.ellipse(cx, 115, 8.6, 9.8, IRIS, emask)
        c.ellipse(cx, 116.4, 6.2, 6.2, PUPIL, emask)
        c.ellipse(cx + 3.2, 112.6, 2.7, 2.7, WHITE, emask)
        c.ellipse(cx - 2.8, 119.6, 1.4, 1.4, WHITE[:3] + (230,), emask)
    c.line([(70.6, LID_Y), (83.4, LID_Y)], 2.6, LID)
    c.line([(116.6, LID_Y), (129.4, LID_Y)], 2.6, LID)
    c.line(_quad((93, 130), (96.5, 134), (100, 130)) + _quad((100, 130), (103.5, 134), (107, 130)), 3, MOUTH)
    return c.img.resize((SIZE, SIZE), Image.LANCZOS)


def main() -> None:
    OUT_ICO.parent.mkdir(parents=True, exist_ok=True)
    draw().save(OUT_ICO, format="ICO", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print(f"wrote {OUT_ICO}")


if __name__ == "__main__":
    main()
