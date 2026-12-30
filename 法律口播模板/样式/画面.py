import subprocess as sp
import time
from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image
from 样式.排版 import H, W, smooth, subtitle, top
from 样式.时间轴 import CAPS, NAME, SHOTS, SRC, START, N, cues, keep, tune
from 样式.时间轴 import time as cut_time

cv.setNumThreads(4)


def decode(t=None):
    args = ["ffmpeg", "-v", "error", "-threads", "4"]
    if t is not None:
        args += ["-ss", f"{t:.6f}"]
    args += [
        "-i",
        str(SRC),
        "-an",
        "-sn",
        "-dn",
        "-vf",
        "scale=w=1080:h=1920:in_range=full:out_range=full:in_color_matrix=bt709:flags=accurate_rnd+full_chroma_int+bilinear,format=rgb24",
        "-fps_mode",
        "passthrough",
    ]
    if t is not None:
        args += ["-frames:v", "1"]
    return sp.Popen(args + ["-f", "rawvideo", "-"], stdout=sp.PIPE)


def get(p):
    b = p.stdout.read(1080 * 1920 * 3)
    return np.frombuffer(b, np.uint8).reshape(1920, 1080, 3)


def grab(f):
    proc = decode(f / 30)
    im = get(proc)
    proc.wait()
    return im


def camera(name, s, e, z0, z1, head0, head1, n):
    t = n / max(1, e - s - 1)
    k = t if name != "结尾" else smooth(t)
    z = z0 + (z1 - z0) * k
    head = head0 + (head1 - head0) * k
    x = 540 * (1 - z)
    y = max(H * (1 - z), min(0, head - 560 * z))
    return np.array([[z, 0, x], [0, z, y]], dtype=np.float32)


# Gentle contrast with slightly cooler shadows. Keep the wall warm and the skin natural.
def lookup():
    xs = [0, 14, 40, 80, 128, 170, 218, 245, 255]
    out = []
    for vals in (
        [4, 14, 36, 77, 130, 175, 223, 248, 254],
        [6, 15, 37, 78, 131, 175, 223, 248, 254],
        [10, 20, 43, 82, 134, 177, 224, 248, 254],
    ):
        out.append(np.interp(np.arange(256), xs, vals))
    return np.uint8(np.round(np.stack(out, axis=-1)))[None, :, :]


LUT = lookup()


def grade(img, mat):
    out = cv.warpAffine(img, mat, (W, H), flags=cv.INTER_CUBIC, borderMode=cv.BORDER_REPLICATE)
    return cv.LUT(out, LUT)


def ramp():
    im = Image.new("RGBA", (1, H))
    for y in range(H):
        a = smooth((y - 1150) / 535) * 0.39 + 0.075 * smooth((y - 1620) / 370)
        im.putpixel((0, y), (7, 15, 26, round(255 * a)))
    return im.resize((W, H), Image.Resampling.NEAREST).crop((0, 1150, W, H))


SHADE = ramp()


def comp(img, shot, n, cards):
    name = shot[0]
    num = START[name] + n
    base = Image.fromarray(grade(img, camera(*shot, n)))
    base.paste(SHADE, (0, 1150), SHADE)
    g = top(name, n)
    if g is not None:
        base.paste(g, (0, 0), g)
    for start, stop, card in cards:
        if start <= num < stop:
            base.paste(card, (0, 0), card)
            break
    for i, (a, b, s) in enumerate(CAPS):
        if num >= a and num < b:
            sub = subtitle(i)
            if i == len(CAPS) - 1 and b - num <= 5:
                sub = sub.copy()
                fade = smooth((b - num) / 6)
                sub.putalpha(sub.getchannel("A").point(lambda x, factor=fade: x * factor))
            base.paste(sub, (0, 1308), sub)
            break
    return base


def output(work, dynamic):
    # 统一竖屏色彩、封装和声音参数，保留各类画面的原编码精度。
    options = [
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-colorspace",
        "bt709",
        "-color_range",
        "tv",
        "-c:v",
        "libx264",
    ]
    if dynamic:
        options += [
            "-preset",
            "fast",
            "-crf",
            "16",
            "-maxrate",
            "18M",
            "-bufsize",
            "30M",
            "-profile:v",
            "high",
            "-level",
            "4.1",
            "-g",
            "60",
            "-threads",
            "5",
        ]
    else:
        options += [
            "-preset",
            "veryfast",
            "-crf",
            "16.5",
            "-profile:v",
            "high",
            "-threads",
            "6",
            "-g",
            "60",
            "-maxrate",
            "18M",
            "-bufsize",
            "40M",
        ]
    options += ["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart"]
    return options + [str(work / (NAME + ".mp4"))]


def render(work):
    from 样式.图文 import overlays

    images = overlays(work) if cues else []
    if tune.get("构图") or set(START).intersection({"开场", "案情", "资金", "判决"}):
        cards = [
            (cut_time(s), cut_time(e), Image.open(p).convert("RGBA"))
            for (s, e, _), p in zip(cues, images)
        ]
        animate(work, cards)
    else:
        static(work, images)


def static(work, images):
    from 样式.图文 import write_ass

    write_ass(work)
    ff = "/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg"
    if not Path(ff).is_file():
        ff = "ffmpeg"
    args = [
        ff,
        "-hide_banner",
        "-y",
        "-loglevel",
        "warning",
        "-filter_complex_threads",
        "4",
        "-threads",
        "4",
        "-i",
        str(SRC),
        "-i",
        "混音.wav",
    ]
    # Use only 1:1 overlays; the whole source image stays fixed in its original 1080 x 1920 frame.
    filt = [
        "[0:v]select='"
        + "+".join(f"between(n,{a},{b - 1})" for a, b in keep)
        + "',settb=expr=1/30,setpts=N,setsar=1[v0]"
    ]
    for i, (s, e, k) in enumerate(cues):
        fp = images[i]
        args += ["-i", str(fp)]
        # ffmpeg composites static frames in BT.709 YUVA
        filt.append(
            f"[{i + 2}:v]scale=in_range=full:out_range=tv:out_color_matrix=bt709:flags=accurate_rnd+bilinear,format=yuva420p[p{i}]"
        )
        filt.append(
            f"[v{i}][p{i}]overlay=0:0:enable='between(n,{cut_time(s)},{cut_time(e) - 1})':eof_action=repeat:format=yuv420[v{i + 1}]"
        )
    filt.append(f"[v{len(cues)}]ass=字幕.ass,format=yuv420p[v]")
    (work / "合成.txt").write_text(";\n".join(filt))
    args += [
        "-/filter_complex",
        "合成.txt",
        "-map",
        "[v]",
        "-map",
        "1:a:0",
        "-map_metadata",
        "-1",
        "-fps_mode",
        "passthrough",
    ]
    sp.run(args + output(work, False), check=True, cwd=work)


def animate(work, cards):
    t = time.time()
    count = 0
    for i in range(len(CAPS)):
        subtitle(i)
    proc = decode()
    enc = sp.Popen(
        [
            "ffmpeg",
            "-y",
            "-v",
            "warning",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-video_size",
            "1080x1920",
            "-framerate",
            "30",
            "-i",
            "-",
            "-i",
            str(work / "混音.wav"),
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-map_metadata",
            "-1",
            "-vf",
            "scale=1080:1920:in_range=full:out_range=limited:out_color_matrix=bt709:flags=accurate_rnd+full_chroma_int+bicubic,format=yuv420p,setsar=1",
        ]
        + output(work, True),
        stdin=sp.PIPE,
    )
    try:
        idx = -1
        for shot in SHOTS:
            for f in range(shot[1], shot[2]):
                while idx < f:
                    img = get(proc)
                    idx += 1
                im = comp(img, shot, f - shot[1], cards)
                enc.stdin.write(im.tobytes())
                count += 1
                if count % 90 == 0:
                    print(count, "/", N, round(time.time() - t, 1), flush=True)
        while proc.stdout.read(1 << 20):
            pass
    finally:
        proc.stdout.close()
        enc.stdin.close()
        proc.wait()
        enc.wait()
    if count != N or proc.returncode or enc.returncode:
        raise RuntimeError("视频导出中断，请检查原片及时间范围。")
    print(count, round(time.time() - t, 1), flush=True)
