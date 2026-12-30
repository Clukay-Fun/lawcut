"""无参数时生成两条短样片。指定本地项目时，在临时目录重做并逐字节比对成品。"""

import filecmp
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ENTRY = Path(__file__).resolve().parents[1] / "法律口播模板" / "导出.py"


def export(project):
    # 每次都在全新目录中调用独立进程，避免同名成品触发跳过。
    subprocess.run([sys.executable, "-B", str(ENTRY), str(project)], check=True)
    out = project / "成品"
    (video,) = out.glob("*.mp4")
    srt = out / "独立字幕" / (video.stem + ".srt")
    if not srt.is_file():
        raise FileNotFoundError(srt)
    return video, srt


def compare(source):
    source = source.resolve(strict=True)
    with TemporaryDirectory(prefix="lawcut-") as tmp:
        project = Path(tmp)
        shutil.copyfile(source / "内容.py", project / "内容.py")
        for name in ("原视频", "制作资料"):
            if (source / name).is_dir():
                (project / name).symlink_to(source / name, target_is_directory=True)
        video, srt = export(project)
        files = [video, srt, *video.parent.glob("*-封面.jpg")]
        for path in files:
            reference = source / path.relative_to(project)
            if not reference.is_file() or not filecmp.cmp(path, reference, shallow=False):
                raise AssertionError(f"缺少基准或文件内容有变化，请检查 {reference}")
        print(f"{source.name} 重渲染一致，共 {len(files)} 个文件", flush=True)


def smoke():
    import cv2

    examples = {
        "图文": {
            "删去": [(0.5, 0.7)],
            "画面": [(0, 1.2, "示例", "核对*图文*")],
            "字幕": "0 第*一*句\n0.7 第二句",
        },
        "动画": {
            "片段": [("开场", 0, 0.5), ("结尾", 0.7, 1.2)],
            "开场首行": "剪辑测试",
            "开场次行": ("检查", "字幕", "?"),
            "字幕": [(0, 0.5, "第*一*句"), (0.7, 1.2, "第二句")],
        },
    }
    with TemporaryDirectory(prefix="lawcut-") as tmp:
        clip = Path(tmp) / "20000101.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-f",
                "lavfi",
                "-i",
                "color=c=gray:s=1080x1920:r=30:d=1.2",
                "-f",
                "lavfi",
                "-i",
                "anoisesrc=r=48000:d=1.2:a=0.01:s=1",
                "-c:v",
                "libx264",
                "-c:a",
                "aac",
                str(clip),
            ],
            check=True,
        )
        for name, options in examples.items():
            project = Path(tmp) / name
            (project / "原视频").mkdir(parents=True)
            (project / "原视频" / clip.name).symlink_to(clip)
            config = {"原片": clip.name, "标题": name, **options}
            (project / "内容.py").write_text(
                "".join(f"{key} = {value!r}\n" for key, value in config.items()), encoding="utf-8"
            )
            video, srt = export(project)
            text = srt.read_text(encoding="utf-8-sig")
            if video.stem != f"20000101-{name}" or text.splitlines()[2::4] != ["第一句", "第二句"]:
                raise AssertionError("请检查命名与字幕")
            streams = json.loads(
                subprocess.check_output(
                    ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(video)]
                )
            )["streams"]
            v, a = streams
            if (v["codec_name"], v["nb_frames"], v["r_frame_rate"], a["codec_name"]) != (
                "h264",
                "30",
                "30/1",
                "aac",
            ):
                raise AssertionError("请检查视频帧数或编码")
            if abs(float(a["duration"]) - 1) > 1 / 30:
                raise AssertionError("音画时长不一致")
            capture = cv2.VideoCapture(str(video))
            try:
                capture.set(cv2.CAP_PROP_POS_FRAMES, 12)
                ok, frame = capture.read()
                if not ok or frame.shape != (1920, 1080, 3):
                    raise AssertionError("样片无法解码或尺寸不符")
                # 动画标题直接叠在灰底上，图文标题有浅色底。两者都应有深色字。
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                if (gray[90:420] < 75).sum() < 500:
                    raise AssertionError(f"{name}样片缺少标题")
                line = gray[1330:1510]
                if (line > 210).sum() < 300 or (line < 70).sum() < 300:
                    raise AssertionError(f"{name}样片缺少字幕或描边")
            finally:
                capture.release()
            print(f"{name}样片通过", flush=True)


if __name__ == "__main__":
    os.environ["PATH"] = "/opt/homebrew/bin:/usr/local/bin:" + os.environ.get("PATH", "")
    if sys.argv[1:]:
        for arg in sys.argv[1:]:
            compare(Path(arg))
    else:
        smoke()
