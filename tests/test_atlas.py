"""Research 21's 2D-3 (and research 20's Spine atlas): steps/_atlas.py packs pictures into power-of-two pages, each
with an edge bleed, none overlapping, the same pictures always to the same places."""

import numpy as np
import pytest
from PIL import Image

from steps import _atlas


def _pictures(n=40, seed=0):
    rng = np.random.default_rng(seed)
    shapes = [(int(rng.integers(1, 90)), int(rng.integers(1, 90))) for _ in range(n)]
    return [Image.fromarray(rng.integers(0, 256, (h, w, 4), np.uint8), "RGBA") for h, w in shapes]


def test_every_picture_once_inside_its_page_with_its_bleed_and_no_overlap():
    pictures = _pictures()
    pages, places = _atlas.pack(pictures, page=256, bleed=2, gap=1)
    assert len(pages) > 1  # 40 pictures up to 89 px are more than one 256 px page
    taken: dict[int, list[tuple[int, int, int, int]]] = {}
    for k, (p, x, y) in enumerate(places):
        a, page = np.asarray(pictures[k]), np.asarray(pages[p])
        h, w = a.shape[:2]
        assert x >= 2 and y >= 2 and x + w + 2 <= page.shape[1] and y + h + 2 <= page.shape[0]
        assert np.array_equal(page[y : y + h, x : x + w], a)  # cut back out: the same picture
        bled = np.pad(a, ((2, 2), (2, 2), (0, 0)), "edge")
        # the bleed is its edge
        assert np.array_equal(page[y - 2 : y + h + 2, x - 2 : x + w + 2], bled)
        taken.setdefault(p, []).append((x - 2, y - 2, w + 4, h + 4))
    for boxes in taken.values():
        for i, (ax, ay, aw, ah) in enumerate(boxes):
            for bx, by, bw, bh in boxes[i + 1 :]:
                assert ax + aw <= bx or bx + bw <= ax or ay + ah <= by or by + bh <= ay
    assert all(s & (s - 1) == 0 and s <= 256 for page in pages for s in page.size)
    assert _atlas.pack(pictures, page=256, bleed=2, gap=1)[1] == places


def test_a_page_is_cropped_to_a_power_of_two_and_too_large_a_picture_refused():
    pages, places = _atlas.pack([Image.new("RGBA", (30, 10), (1, 2, 3, 4))], page=2048)
    assert places == [(0, 1, 1)] and pages[0].size == (32, 16)
    with pytest.raises(ValueError, match="does not fit"):
        _atlas.pack([Image.new("RGBA", (300, 10))], page=256)
