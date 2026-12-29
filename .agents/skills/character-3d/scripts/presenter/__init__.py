"""Transparent presenter takes. Reuse by immutable take name and evaluated poses."""
import json
import math
import os
from pathlib import Path
import struct
import sys
import time

from project_paths import ROOT, LIBRARY, WORK, leaf

HERE = Path(__file__).resolve().parent


def arguments(parser):
    parser.add_argument("--take", type=leaf, required=True, help="项目内镜头名。变更内容用新名")
    parser.add_argument("--profile", help="assets/presenter 中的预设名或自定义 JSON 文件")
    parser.add_argument("--engine", choices=["webgl", "eevee", "cycles"], help="按已配置的角色预设选择渲染方式")
    parser.add_argument("--blend", help="替代预设的 Blender 工程，不能和实时 GLB 混用")
    parser.add_argument("--fps", type=int, help="每秒人物姿势数")
    parser.add_argument("--size", nargs=2, metavar=("WIDTH", "HEIGHT"), type=int)
    parser.add_argument("--samples", type=int, help="Blender 渲染采样数")
    parser.add_argument("--frames", nargs="+", type=int, help="只生成上述镜头指定的帧，从 0 编号")
    parser.add_argument("--window", nargs=2, type=float, action="append", metavar=("START", "END"),
                        help="仅截取出镜区间，单位秒。可按原时间顺序多次提供，共用一个渲染会话")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--poses", help="按帧排列的完整表情和动作 JSON")
    source.add_argument("--voice", help="定稿干声 WAV，配合 --cues 使用")
    source.add_argument("--reuse", action="store_true", help="只读原镜头，缺帧时直接报告")
    parser.add_argument("--cues", help="中文 SRT 或已对齐的 [开始秒,结束秒,读音] 和动作事件 JSON")


def load(file):
    return json.loads(Path(file).read_text(encoding="utf-8-sig"))


def stamp(path):
    path = Path(path).resolve(strict=True)
    info = path.stat()
    return [str(path), info.st_size, info.st_mtime_ns]


def input_file(root, name):
    path = (root / name).resolve(strict=True)
    if not path.is_file():
        raise FileNotFoundError(path)
    return path


def select(poses, duration, fps, windows):
    """Keep the actual source clock even when only isolated shots are needed."""
    selected, spans = [], []
    previous = 0.
    for start, end in windows or [(0., duration)]:
        if not (previous <= start < end <= duration + 1e-6 and start < duration):
            raise ValueError("--window 须按顺序给出，在素材时长内且彼此不重叠")
        first = math.floor(start * fps + 1e-7)
        final = min(len(poses), math.ceil(end * fps - 1e-7))
        if final <= first:
            raise ValueError("出镜范围短于可采样区间")
        spans.append(dict(first=len(selected), frames=final-first, start=start,
                          trim=max(0., start-first/fps), duration=min(end,duration)-start))
        selected.extend(poses[first:final])
        previous = end
    return selected, spans


def build(folder, args, cfg):
    if not args.profile:
        raise ValueError("首次生成需要指定 --profile")
    if bool(args.cues) != bool(args.voice):
        raise ValueError("--voice 需要配套 --cues，已提供逐帧动作时不再分析语音")
    profile = load(Path(args.profile) if args.profile.endswith(".json")
                   else ROOT / "assets/presenter" / (leaf(args.profile) + ".json"))
    fps, size = args.fps or profile["fps"], args.size or profile["size"]
    if (type(fps) is not int or not 1 <= fps <= 120 or args.fps == 0 or len(size) != 2
            or any(type(v) is not int or not 16 <= v <= 8192 for v in size)):
        raise ValueError("无效的出镜帧率或画面尺寸")
    engine = args.engine or ("webgl" if profile.get("webgl") and not args.blend else "cycles")
    spec = dict(version=1, profile=profile, engine=engine, fps=fps, size=size)
    if engine == "webgl":
        if args.samples is not None or args.blend or not profile.get("webgl"):
            raise ValueError("WebGL 需对应的演播室和模型，不能使用 Blender 参数")
        web = profile["webgl"]
        studio = (folder / web["studio"]).resolve(strict=True)
        if type(web["scale"]) is not int or not 1 <= web["scale"] <= 4:
            raise ValueError("WebGL 采样倍率应为 1 至 4")
        path = input_file(studio, web["model"])
        support = (folder / web["support"]).resolve(strict=True)
        files = [HERE / "webgl.mjs", HERE / "stage.mjs", studio / "engine.html",
                 studio / "expressions.json", studio / "gestures11.json"]
        for base in {studio, support}:
            for pattern in ("*.mjs", "*.bin", "*.png"):
                files.extend(base.glob(pattern))
        if web.get("fit"):
            fit = input_file(ROOT / "assets/presenter", leaf(web["fit"]))
            spec.update(fit=str(fit))
            files.append(fit)
        spec.update(studio=str(studio), dependencies=[stamp(p) for p in sorted(files)])
    else:
        path = input_file(folder, args.blend or profile["blend"])
        if path.suffix.lower() != ".blend":
            raise ValueError("请使用 .blend 工程")
        samples = args.samples if args.samples is not None else (32 if engine == "eevee" else 3)
        if not 1 <= samples <= 4096:
            raise ValueError("无效采样数")
        files = [HERE / "blender.py", *[input_file(folder, f) for f in profile.get("external", [])]]
        spec.update(samples=samples, dependencies=[stamp(p) for p in files])
    spec.update(scene=str(path), model=stamp(path))
    if args.poses:
        poses = load(args.poses)
        if not isinstance(poses, list) or not poses:
            raise ValueError("需要非空逐帧姿势列表")
        duration = len(poses) / fps
        spec["source"] = {"poses": str(Path(args.poses).resolve())}
    else:
        from .speech import track
        poses, duration = track(args.voice, args.cues, fps, profile["motion"], cfg.get("ffmpeg"))
        spec["source"] = {"voice": str(Path(args.voice).resolve()), "cues": str(Path(args.cues).resolve())}
    poses, spans = select(poses, duration, fps, args.window)
    controls = set(profile["motion"])
    for f in poses:
        if (not isinstance(f, dict) or set(f) - controls or
                any(type(v) not in (int, float) or not math.isfinite(v) for v in f.values())):
            raise ValueError("无法映射的动作 " + str(f)[:160])
    return dict(spec, start=spans[0]["start"], duration=sum(s["duration"] for s in spans),
                spans=spans, poses=poses)


def intervals(indices):
    """Compact ranges keep long renders below the platform command-line limit."""
    result = []
    for idx in indices:
        if not result or idx != result[-1][1]:
            result.append([idx, idx+1])
        else:
            result[-1][1] += 1
    return result


def present(path, size):
    if not path.exists():
        return False
    with path.open("rb") as f:
        head = f.read(26)
        if len(head) == 26 and head[:8] == b"\x89PNG\r\n\x1a\n" and head[25] == 6:
            f.seek(-12, 2)
            if list(struct.unpack(">II", head[16:24])) == size and f.read(8) == b"\0\0\0\0IEND":
                return True
    raise FileExistsError(f"该帧不完整或并非预定的透明图像，保留现场，请换镜头名：{path}")


def render(folder, args, cli):
    if folder == LIBRARY:
        raise ValueError("出镜镜头需保存在角色项目中")
    root = folder / "presenter"
    dest = root / args.take
    if root.resolve().parent != folder or dest.resolve().parent != root:
        raise ValueError("请使用项目内普通出镜目录")
    manifest = dest / "take.json"
    cfg = cli.settings()
    if args.reuse:
        if any(getattr(args, name) is not None for name in
               ("profile", "engine", "blend", "fps", "size", "samples", "window", "cues")):
            raise ValueError("--reuse 直接沿用原始配置，只能额外选择 --frames")
        spec = load(manifest)
        if "spans" not in spec and spec.get("version") == 1:
            start, fps = spec["start"], spec["fps"]
            spec["spans"] = [dict(first=0, frames=len(spec["poses"]), start=start,
                                  trim=max(0., start-math.floor(start*fps+1e-7)/fps), duration=spec["duration"])]
    else:
        spec = build(folder, args, cfg)
        if manifest.exists():
            if spec != load(manifest):
                raise FileExistsError("原镜头的模型、动作或出镜设置不同，请另取 --take 名")
        elif dest.exists():
            raise FileExistsError(dest)
    count = len(spec["poses"])
    indices = sorted(set(args.frames)) if args.frames else list(range(count))
    if min(indices) < 0 or max(indices) >= count:
        raise ValueError(f"帧号应在 0 与 {count - 1} 之间")
    pattern = str(dest / "%06d.png")
    missing = [i for i in indices if not present(Path(pattern % i), spec["size"])]
    timing = {}
    if missing:
        if args.reuse:
            raise FileNotFoundError(f"原镜头缺 {len(missing)} 帧，首个缺帧 {missing[0]}")
        if spec["engine"] == "webgl":
            cfg["headless"] = (cfg.get("headless") or os.environ.get("NYXIE_WEBGL")
                               or os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH"))
            if not cfg["headless"]:
                tools = Path(sys.executable).resolve().parents[1]
                found = sorted((tools / "playwright").glob("chromium_headless_shell-*/**/chrome-headless-shell.exe"))
                if found:
                    cfg["headless"] = str(found[-1])
            cli.need(cfg, "node", "headless")
            work = WORK / ".temp" / "presenter"
            work.mkdir(parents=True, exist_ok=True)
            cmd = [cfg["node"], HERE / "webgl.mjs", manifest, cfg["headless"], work]
        else:
            cli.need(cfg, "blender")
            cmd = [cfg["blender"], "-b", "--factory-startup", "--disable-autoexec", spec["scene"],
                   "--python-exit-code", "1", "--python", HERE / "blender.py", "--", manifest]
        if not manifest.exists():
            dest.mkdir(parents=True)
            with manifest.open("x", encoding="utf8") as stream:
                json.dump(spec, stream, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        started = time.perf_counter()
        log = cli.execute([*cmd, json.dumps(intervals(missing), separators=(",", ":"))], dest)
        results = [json.loads(line[10:]) for line in log.splitlines() if line.startswith("PRESENTER ")]
        if len(results) != 1 or not all(present(Path(pattern % i), spec["size"]) for i in missing):
            raise RuntimeError("出镜引擎缺帧或没有返回结果 " + log[-1200:])
        timing = dict(results[0], elapsed=time.perf_counter()-started)
    return dict(scene=spec["scene"], engine=spec["engine"], manifest=str(manifest), pattern=pattern,
                fps=spec["fps"], frames=count, start=spec["start"], duration=spec["duration"],
                spans=spec["spans"], indices=indices, rendered=len(missing),
                reused=len(indices)-len(missing), timing=timing)
