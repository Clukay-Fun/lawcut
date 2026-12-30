"""按项目文件夹读取内容、原片和制作资料。"""

import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory


def main():
    if len(sys.argv) != 2 or not (Path(sys.argv[1]) / "内容.py").is_file():
        raise SystemExit("请指定包含「内容.py」的项目文件夹。")

    # 每个项目在独立进程里运行，模板只加载本次指定的内容。
    sys.dont_write_bytecode = True
    os.environ["PATH"] = "/opt/homebrew/bin:/usr/local/bin:" + os.environ.get("PATH", "")
    sys.path.insert(1, str(Path(sys.argv[1]).resolve()))
    import 内容
    from 样式.时间轴 import NAME, OUT, subs

    video = OUT / (NAME + ".mp4")
    sub = OUT / "独立字幕" / (NAME + ".srt")
    if video.exists() or sub.exists():
        print(f"已保留同名成品 {NAME}。")
        return
    print(f"正在导出 {NAME}，请稍候。", flush=True)
    sub.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUT) as folder:
        work = Path(folder)
        # 导出过程只在临时文件夹里写入，成功后再交付。
        from 样式.声音 import mix
        from 样式.画面 import render

        subs(work)
        mix(work)
        render(work)
        poster = OUT / (NAME + "-封面.jpg")
        if hasattr(内容, "封面时间") and not poster.exists():
            from 样式.封面 import cover

            cover().save(work / poster.name, quality=97, subsampling=0)
            (work / poster.name).rename(poster)
        (work / sub.name).rename(sub)
        (work / video.name).rename(video)
    print(video)


if __name__ == "__main__":
    main()
