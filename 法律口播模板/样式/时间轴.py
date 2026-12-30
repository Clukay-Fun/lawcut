import json
import re
import subprocess
from fractions import Fraction
from pathlib import Path

import 内容
from 内容 import 原片, 标题

PROJECT = Path(内容.__file__).resolve().parent
SRC = PROJECT / "原视频" / 原片
if Path(原片).name != 原片 or not SRC.is_file():
    raise SystemExit(f"请检查原视频文件名 {SRC}")
if not re.fullmatch(r"[0-9]{8}", SRC.stem) or not 标题.strip() or "/" in 标题:
    raise SystemExit("原片请按八位日期命名，并填写成片标题。")
NAME = f"{SRC.stem}-{标题.strip()}"
OUT = PROJECT / "成品"
DATA = PROJECT / "制作资料"
FPS = 30
SR = 48000
info = json.loads(
    subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height,nb_frames,avg_frame_rate,duration:stream_side_data=rotation",
            "-of",
            "json",
            str(SRC),
        ]
    )
)["streams"][0]
w, h = info["width"], info["height"]
if any(s.get("rotation", 0) % 180 for s in info.get("side_data_list", [])):
    w, h = h, w
if (w, h) != (1080, 1920) or abs(float(Fraction(info["avg_frame_rate"])) - FPS) > 0.1:
    raise SystemExit("本模板使用 1080 × 1920、30 帧的竖屏原片。")
TOTAL = int(info.get("nb_frames") or round(float(info["duration"]) * FPS))
# 原片的单独微调保留在项目中，换片时从默认值开始。
settings = DATA / (SRC.stem + "-微调.json")
tune = json.loads(settings.read_text()) if settings.exists() else {}
if tune and tune.get("原片大小") != SRC.stat().st_size:
    tune = {}


def sound():
    import numpy as np

    pcm = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(SRC),
            "-vn",
            "-af",
            "aresample=48000:async=1:first_pts=0",
            "-ac",
            "2",
            "-f",
            "f32le",
            "-",
        ]
    )
    audio = np.frombuffer(pcm, np.float32).reshape(-1, 2)
    return np.pad(audio, ((0, max(0, TOTAL * 1600 - len(audio))), (0, 0)))


def f(t):
    return round(t * FPS)


# 手选保留片段和按时间删除停顿，最终都转换为同一条时间轴。
def segments():
    if hasattr(内容, "片段"):
        for name, start, stop in 内容.片段:
            yield name, f(start), f(stop)
        return
    cursor = 0
    for i, (start, end) in enumerate(getattr(内容, "删去", [])):
        a, b = f(start), f(end)
        if not cursor <= a < b <= TOTAL:
            raise SystemExit(f"请检查删去的时段 {start} 至 {end} 秒")
        if a > cursor:
            yield str(i), cursor, a
        cursor = b
    if cursor < TOTAL:
        yield "末段", cursor, TOTAL


SHOTS = []
START = {}
N = end = 0
for name, a, b in segments():
    if name in START or not end <= a < b <= TOTAL:
        raise SystemExit(f"请检查片段「{name}」的名称或起止时间。")
    camera = tune.get("构图", {}).get(name, [1, 1, 560, 560])
    SHOTS.append((name, a, b, *camera))
    START[name] = N
    end = b
    N += b - a
if not SHOTS:
    raise SystemExit("请至少保留一段画面。")
keep = [(a, b) for _, a, b, *_ in SHOTS]
if hasattr(内容, "封面时间") and not 0 <= f(内容.封面时间) < TOTAL:
    raise SystemExit("封面时间超出了原片时长。")


def time(t):
    fr = f(t)
    return sum(max(0, min(b, fr) - a) for a, b in keep)


def stamp(fr, ass=False):
    n = 100 if ass else 1000
    ms = round(fr * n / 30)
    if ass:
        return f"{ms // (3600 * n):01}:{ms // (60 * n) % 60:02}:{ms // n % 60:02}.{ms % n:02}"
    return f"{ms // (3600 * n):02}:{ms // (60 * n) % 60:02}:{ms // n % 60:02},{ms % n:03}"


cues = []
for start, end, *items in getattr(内容, "画面", []):
    if not 0 <= f(start) < f(end) <= TOTAL or time(start) >= time(end):
        raise SystemExit(f"请检查配图时段 {start} 至 {end} 秒")
    if cues and time(start) < time(cues[-1][1]):
        raise SystemExit(f"第 {start} 秒有两张图片重叠。")
    if len(items) == 1:
        item = DATA / "配图" / items[0]
    elif len(items) in (2, 3, 6):
        item = items
    else:
        raise SystemExit(f"请检查第 {start} 秒的画面内容。")
    cues.append((start, end, item))


# 逐句时间表可指定结束秒数，纯文本则在下一句开始时切换。
def captions():
    if isinstance(内容.字幕, str):
        lines = [line.strip().split(maxsplit=1) for line in 内容.字幕.splitlines() if line.strip()]
        points = [(float(start), text) for start, text in lines]
        for i, (start, text) in enumerate(points):
            end = points[i + 1][0] if i + 1 < len(points) else TOTAL / FPS
            yield start, end, text
    else:
        yield from 内容.字幕


CAPS = []
for start, stop, text in captions():
    a, b = time(start), time(stop)
    if (
        not 0 <= f(start) < f(stop) <= TOTAL
        or a >= b
        or (CAPS and a < CAPS[-1][1])
        or text.count("*") % 2
    ):
        raise SystemExit(f"请检查字幕时段或星号「{text}」")
    CAPS.append((a, b, text))


def subs(work):
    text = "".join(
        f"{i}\n{stamp(a)} --> {stamp(b)}\n{s.replace('*', '')}\n\n" for i, (a, b, s) in enumerate(CAPS, 1)
    )
    (work / (NAME + ".srt")).write_text(text, encoding="utf-8-sig")
