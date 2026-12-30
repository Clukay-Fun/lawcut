"""用虚拟的 10 秒原片验证剪辑规则，无需安装 FFmpeg 或提供真实视频。"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parents[1] / "法律口播模板"

# 时间轴在导入时读取项目，每个用例都在独立进程加载自己的「内容.py」。
RUNNER = """
import json, runpy, sys
from pathlib import Path
from unittest.mock import patch

template = Path(sys.argv[1])
sys.path.insert(0, str(template))
stream = dict(width=1080, height=1920, avg_frame_rate="30/1", nb_frames="300")
with patch("subprocess.check_output", return_value=json.dumps({"streams": [stream]}).encode()):
    if sys.argv[2] == "export":
        sys.argv = [str(template / "导出.py"), str(Path.cwd())]
        runpy.run_path(sys.argv[0], run_name="__main__")
    else:
        from 样式 import 时间轴 as timeline
        timeline.subs(Path.cwd())
        print(json.dumps([timeline.N, timeline.keep, timeline.CAPS]))
"""


class TimelineTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        (self.root / "原视频").mkdir()
        (self.root / "原视频/20000101.mp4").touch()

    def run_project(self, export=False, **settings):
        data = {"原片": "20000101.mp4", "标题": "示例", "字幕": [], **settings}
        script = "".join(f"{key} = {value!r}\n" for key, value in data.items())
        (self.root / "内容.py").write_text(script, encoding="utf-8")
        return subprocess.run(
            [sys.executable, "-B", "-c", RUNNER, str(TEMPLATE), "export" if export else "timeline"],
            cwd=self.root,
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        )

    def test_cut_and_text_subtitles(self):
        result = self.run_project(删去=[(0, 1), (3, 5)], 字幕="1 第*一*句\n6 第二句")
        self.assertEqual(result.returncode, 0, result.stderr)
        frames, keep, captions = json.loads(result.stdout)
        self.assertEqual(frames, 210)
        self.assertEqual(keep, [[30, 90], [150, 300]])
        self.assertEqual(captions, [[0, 90, "第*一*句"], [90, 210, "第二句"]])
        srt = (self.root / "20000101-示例.srt").read_text(encoding="utf-8-sig")
        self.assertEqual(
            srt,
            "1\n00:00:00,000 --> 00:00:03,000\n第一句\n\n2\n00:00:03,000 --> 00:00:07,000\n第二句\n\n",
        )

    def test_named_shots_and_explicit_ends(self):
        result = self.run_project(片段=[("甲", 1, 3), ("乙", 5, 8)], 字幕=[(1, 2.5, "甲"), (5, 7, "乙")])
        self.assertEqual(result.returncode, 0, result.stderr)
        frames, keep, captions = json.loads(result.stdout)
        self.assertEqual(frames, 150)
        self.assertEqual(keep, [[30, 90], [150, 240]])
        self.assertEqual(captions, [[0, 45, "甲"], [60, 120, "乙"]])

    def test_invalid_ranges(self):
        for data, message in [
            ({"片段": [("甲", 1, 3), ("乙", 2, 4)]}, "片段"),
            ({"片段": [("甲", 2, 2)]}, "片段"),
            ({"删去": [(0, 10)]}, "保留"),
            ({"删去": [(1, 4)], "字幕": [(2, 3, "被删")]}, "字幕"),
            ({"字幕": [(0, 2, "甲"), (1, 3, "乙")]}, "字幕"),
            ({"画面": [(0, 2, "甲.png"), (1, 3, "乙.png")]}, "重叠"),
        ]:
            with self.subTest(data=data):
                result = self.run_project(**data)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message, result.stderr)

    def test_existing_file_is_preserved(self):
        for name in ["20000101-示例.mp4", "独立字幕/20000101-示例.srt"]:
            with self.subTest(name=name):
                target = self.root / "成品" / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(b"original")
                result = self.run_project(export=True, 字幕="0 示例")
                self.assertNotIn("Traceback", result.stderr)
                self.assertEqual(target.read_bytes(), b"original")
                target.unlink()
