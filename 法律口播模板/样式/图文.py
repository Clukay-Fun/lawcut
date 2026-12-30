from html import escape
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright
from 样式.时间轴 import cues

style = """
*{box-sizing:border-box}html,body{margin:0;background:transparent;color:#102d45;font-family:'Source Han Sans SC',sans-serif}
section{position:relative;width:1080px;height:1920px;overflow:hidden;background:#f6f4ee;border-top:14px solid #153952}
main{margin:99px 70px 0}
header{font-size:34px;letter-spacing:1px;display:flex;align-items:center;color:#225875;font-weight:600;line-height:52px}
header:before{content:"";display:block;width:9px;background:#b6442b;height:34px;margin-right:17px}
header:after{content:"";height:2px;flex:1;background:#b2bfc5;margin-left:23px}
h1{font-family:'Source Han Serif SC';font-weight:900;font-size:72px;line-height:1.37;margin:22px 0 45px;letter-spacing:-1.4px}
h1 em,em{font-style:normal;color:#a83322}
.capture{background:white;position:relative;box-shadow:0 8px 24px #102d4512;border:1px solid #d1d7d6;padding:18px}
img{width:100%;display:block}
.note{font-size:46px;margin-top:43px;font-weight:700;line-height:1.64}
.line{border-top:2px solid #a6b5bd;margin-top:40px;padding-top:28px}
.key{margin-top:30px;display:flex;align-items:center;column-gap:16px;font-size:38px;line-height:70px;font-weight:700}
.key b{font-size:36px;font-family:'DIN Alternate';color:#b53d28;font-weight:bold;line-height:54px;margin-right:10px}
.key div{border-bottom:1.5px solid #ced3d3}
footer{position:absolute;left:0;right:0;top:1310px;height:610px;background:#102d45}
footer:before{content:'';position:absolute;left:68px;right:68px;top:277px;background:#778a95;height:1px}
footer p{font-size:33px;margin:317px 68px 0;color:#e4e8eb;letter-spacing:.3px;font-weight:500;line-height:1.65}
footer strong{font-size:32px;color:#f7cd89;letter-spacing:3px}
.cap{font-weight:700;color:#9d3424;margin:0 14px 0 0}
.quote{font-size:50px;font-family:'Source Han Serif SC';font-weight:900;line-height:1.57;border-left:7px solid #b23725;padding-left:28px;margin-top:42px;letter-spacing:1px}
.strip{position:relative}
.box{position:absolute;border:3px solid #b22f21;box-shadow:0 0 0 1px #ffffff94;background:#df4a2011}
.tiny{font-size:33px;font-weight:600;letter-spacing:.2px;color:#355368}
.tab{border-spacing:0;border-collapse:collapse;width:100%;background:white;font-size:36px}
.tab td,.tab th{border:2px solid #a8b7be;padding:7px;text-align:center;height:106px}
.tab th{height:83px;color:#f5f3ef;background:#173c55;font-weight:600;font-size:32px}
.tab tr td:first-child{width:259px;font-weight:700;font-size:36px}
.dot{position:absolute;border-radius:50%;background:#b6452b;width:28px;height:28px}
.top{width:1080px;height:542px;position:relative;background:linear-gradient(180deg,rgba(249,249,246,.94) 0%,rgba(249,249,246,.94) 62%,rgba(249,249,246,.70) 78%,rgba(249,249,246,0));display:flex;flex-direction:column;align-items:center;justify-content:center;padding-bottom:20px}
.top h2{font-weight:900;font-family:'Source Han Serif SC';font-size:78px;line-height:1.42;letter-spacing:1px;margin:0;text-align:center}
.top label{display:flex;align-items:center;gap:20px;color:#a43624;font-size:37px;line-height:1.5;font-weight:700;letter-spacing:5px;margin-bottom:19px}
.top label:before,.top label:after{content:'';width:66px;height:2px;background:#ad503e}
.top .extra{font-size:48px;margin-top:16px;color:#234c65;font-weight:700;letter-spacing:3px}
"""


def styled(s):
    if s.count("*") % 2:
        raise SystemExit(f"标记强调的星号需成对出现，检查「{s}」")
    parts = escape(s).replace("\n", "<br>").split("*")
    return "".join(f"<em>{t}</em>" if i % 2 else t for i, t in enumerate(parts))


def heading(label, title, extra=""):
    note = f'<div class="extra">{styled(extra)}</div>' if extra else ""
    return f'<div class="top"><label>{styled(label)}</label><h2>{styled(title)}</h2>{note}</div>'


def figure(contents):
    return f'<div class="capture">{contents}</div>'


def page(eyebrow, title, inside, scope, cite):
    return f"<section><main><header>{eyebrow}</header><h1>{title}</h1>{inside}</main><footer><p><strong>{scope}</strong><br>{cite}</p></footer></section>"


def card(filename, label, title, body, foot, detail):
    from base64 import b64encode

    from 样式.时间轴 import DATA

    img = DATA / "配图" / filename
    if not img.is_file():
        raise SystemExit(f"缺少图片 {img}")
    with Image.open(img) as im:
        mime = Image.MIME[im.format]
    uri = "data:" + mime + ";base64," + b64encode(img.read_bytes()).decode()
    picture = figure(f'<img style="max-height:525px;object-fit:contain" src="{uri}">')
    inside = picture + f'<div class="note">{styled(body)}</div>'
    return page(styled(label), styled(title), inside, styled(foot), styled(detail))


def overlays(work):
    paths = []
    for i, (_, _, item) in enumerate(cues):
        if isinstance(item, Path):
            if not item.is_file():
                raise SystemExit(f"缺少配图 {item}")
            with Image.open(item) as im:
                if im.size != (1080, 1920):
                    raise SystemExit(f"配图应为 1080 × 1920，请检查 {item.name}")
            paths.append(item)
        else:
            paths.append(work / f"标题{i}.png")
    if all(isinstance(item, Path) for _, _, item in cues):
        return paths
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width": 1080, "height": 1920})
        for path, (_, _, item) in zip(paths, cues):
            if isinstance(item, Path):
                continue
            full = len(item) == 6
            html = card(*item) if full else heading(*item)
            page.set_content('<!doctype html><meta charset="utf-8"><style>' + style + "</style>" + html)
            page.evaluate("document.fonts.ready")
            overflow = (
                "document.querySelector('main').getBoundingClientRect().bottom > 1310 || document.querySelector('footer p').getBoundingClientRect().bottom > 1920"
                if full
                else "document.querySelector('.top').scrollHeight > 542"
            )
            if page.evaluate(overflow):
                raise SystemExit(f"图文过长，请简写 {item[1]}")
            page.locator("section" if full else ".top").screenshot(path=path, omit_background=True)
        browser.close()
    return paths


def write_ass(work):
    from 样式.时间轴 import CAPS, stamp

    ass = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Speech,Source Han Sans SC Heavy,86,&H00FDFFFF,&H00FFFFFF,&H00180D07,&H72090604,0,0,0,0,100,100,1.4,0,1,4.0,3,5,0,0,0,1
[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
"""
    for a, b, s in CAPS:
        t = s.replace("*", "")
        if len(t) > 14:
            raise SystemExit(f"请检查字幕时间、星号或字数（最多 14 字）{s}")
        px = min(94, round(1230 / (len(t) + 0.1)))
        line = "".join(
            ("{" + chr(92) + "c&H82DEFF&}" + z + "{" + chr(92) + "c&HFDFFFF&}") if j % 2 else z
            for j, z in enumerate(s.split("*"))
        )
        st = "{" + chr(92) + "pos(540,1436)" + chr(92) + "fs" + str(px) + "}"
        ass += f"Dialogue: 0,{stamp(a, True)},{stamp(b, True)},Speech,,0,0,0,,{st}{line}\n"

    (work / "字幕.ass").write_text(ass, encoding="utf-8-sig")
