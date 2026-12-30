import numpy as np
import 内容 as 文
from PIL import Image, ImageDraw
from 样式.排版 import INK, RED, eyebrow, finish, layer, swash, typography
from 样式.画面 import SHADE, grab, grade


def cover():
    img = grab(round(文.封面时间 * 30))
    z = 1.188
    mat = np.array([[z, 0, 540 * (1 - z) - 9], [0, z, 0]], np.float32)
    base = Image.fromarray(grade(img, mat))
    base.paste(SHADE, (0, 1150), SHADE)
    im = layer(1080, 680)
    d = ImageDraw.Draw(im)
    eyebrow(d, 540, 179, 文.封面眉题, 1, 41, 7, 87)
    left, amount, right = 文.封面首行
    typography(
        d,
        540,
        335,
        [
            (left + " ", "s", 86, INK, 0),
            (amount, "d", 144, RED, -1),
            (" " + right, "s", 86, INK, 0),
        ],
    )
    left, focus, mark = 文.封面次行
    typography(
        d,
        551,
        496,
        [
            (left, "s", 119, INK, 1),
            (focus, "s", 119, RED, 1),
            (mark, "s", 122, RED, 0),
        ],
    )
    swash(d, 610, 583, 310)
    im = finish(im)
    base.paste(im, (0, 0), im)
    return base
