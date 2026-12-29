"""Options shared by the Blender and offline delivery tools."""
import json
import math
from pathlib import Path

from commands import DependencyError
from project_paths import ROOT, LIBRARY, leaf


def arguments(op, s):
    if op == "check-uv":
        s.add_argument("--pixels", nargs=2, type=int, metavar=("WIDTH", "HEIGHT"))
        s.add_argument("--padding", type=float, default=0, help="岛间和图块边界的最小像素间距")
        s.add_argument("--atlas", action="store_true", help="选中的网格共享同一张图")
        s.add_argument("--reuse", nargs=2, action="append", default=[], metavar=("FROM", "TO"),
                       help="明确允许重叠的两个对象或对象#岛号")
    if op == "check-mesh":
        s.add_argument("--frame", type=int)
        s.add_argument("--only", nargs="+", default=[])
        s.add_argument("--region", help="只检查此顶点组的局部布线和权重")
        s.add_argument("--influences", type=int, default=4)
        s.add_argument("--closed", action="store_true", help="要求无开放边")
        s.add_argument("--connected", action="store_true",
                       help="逐对象要求编辑面通过共边连成一片，指定顶点组时只看组内完整面")
        s.add_argument("--profile", type=int, nargs=2, metavar=("START","END"),
                       help="顺序测量切帧和求值网格耗时，不含绘制")
        for key in ("triangles", "vertices", "materials", "slots", "bones", "texture-mib"):
            s.add_argument("--max-"+key, type=int)
    if op == "check-motion":
        s.add_argument("--rig", required=True)
        s.add_argument("--root", help="根骨名，省略时使用骨架物体")
        s.add_argument("--frames", type=int, nargs=2, metavar=("START","END"))
        s.add_argument("--contact", nargs=3, action="append", default=[], metavar=("BONE","START","END"))
        s.add_argument("--pair", nargs=2, action="append", default=[], metavar=("BODY","CLOTH"))
        s.add_argument("--loop", choices=["stationary","travel"])
        s.add_argument("--tolerance", type=float, default=.001, help="场景单位、弧度或形态键数值容差")
    if op == "render-passes":
        s.add_argument("--frame", type=int, required=True)
        s.add_argument("--out", type=leaf, required=True)
        s.add_argument("--crypto-depth", type=int, choices=list(range(2,17,2)), default=6)
        s.add_argument("--opaque", action="store_true")
    if op == "export":
        s.add_argument("--target", choices=["unity","unreal","godot","glb","vrm"], required=True)
        s.add_argument("--out", type=leaf, required=True)
        s.add_argument("--only", nargs="+", default=[], help="显式选择对象，骨架和插槽也要包含")
        s.add_argument("--motion", action="store_true", help="包含当前时间线动作")
        s.add_argument("--mapping", type=leaf, help="项目内 VRM 1.0 人形骨、表情和作者 JSON")
        s.add_argument("--addon", help="VRM Add-on 的 Python 包绝对目录，仅当前 Blender 会话启用")
    if op in ("check-runtime", "reduce"):
        s.add_argument("--source", required=True, help="项目内文件名或绝对路径")
        s.add_argument("--modules", help="含 node_modules 的依赖项目绝对目录")
        if op == "reduce":
            s.add_argument("--out", type=leaf, required=True)
            s.add_argument("--ratio", type=float, required=True, help="目标剩余三角形比例")
            s.add_argument("--error", type=float, default=.01, help="相对简化误差上限")
            s.add_argument("--keep", nargs="+", default=[], help="原样保留的 glTF mesh 名")
        else:
            s.add_argument("--poses", type=leaf, help="项目内的归一化骨骼动作 JSON")
            s.add_argument("--settle", type=int, default=24)
            s.add_argument("--require", nargs="+", default=[], help="必须产生网格变化的表情名")
            s.add_argument("--max-drift", type=float, help="弹簧静止期最大允许角位移，单位度")


def path_in(folder, name):
    path = (folder / leaf(name)).resolve()
    if path.parent != folder or not path.is_file():
        raise FileNotFoundError(path)
    return path


def destination(folder, name, ext):
    if folder == LIBRARY or Path(name).suffix.lower() != ext:
        raise ValueError(f"请指定普通项目中的新 {ext} 文件")
    if (folder / name).exists():
        raise FileExistsError(folder / name)


def prepare(a, folder, cfg):
    if a.command == "check-uv":
        if a.pixels is None and (a.padding or a.atlas or a.reuse):
            raise ValueError("图集检查需要 --pixels 宽 高")
        if (a.pixels and min(a.pixels)<1) or not 0 <= a.padding < math.inf:
            raise ValueError("贴图尺寸或边距无效")
    elif a.command == "check-mesh":
        if a.profile and a.profile[0]>a.profile[1]:
            raise ValueError("无效的性能采样区间")
        if a.influences<1 or any(v is not None and v<0 for k,v in vars(a).items() if k.startswith("max_")):
            raise ValueError("请检查权重数和资源上限")
    elif a.command == "check-motion":
        if not 0 < a.tolerance < math.inf:
            raise ValueError("容差必须是正数")
        a.contact = [[n,int(x),int(y)] for n,x,y in a.contact]
    elif a.command == "render-passes":
        destination(folder, a.out, ".exr")
    elif a.command == "export":
        ext = {"unity":".fbx","unreal":".fbx","vrm":".vrm"}.get(a.target, ".glb")
        destination(folder, a.out, ext)
        if a.target == "vrm":
            if a.motion or not a.mapping:
                raise ValueError("VRM 需要 --mapping，动作单独交付")
            addon = Path(a.addon or cfg.get("vrm_addon") or "")
            if not addon.is_absolute() or not (addon / "__init__.py").is_file():
                raise DependencyError("请通过 --addon 指定 VRM Add-on 包目录")
            a.addon = str(addon)
            path_in(folder, a.mapping)
        elif a.mapping or a.addon:
            raise ValueError("仅 VRM 使用 --mapping 和 --addon")


def runtime(a, folder, cfg, execute):
    modules = Path(a.modules or cfg.get("modules") or "")
    if not modules.is_absolute() or not (modules/"node_modules").is_dir():
        raise DependencyError("请用 --modules 指定含 node_modules 的依赖项目目录")
    source = Path(a.source)
    source = source.resolve(strict=True) if source.is_absolute() else path_in(folder, a.source)
    ext = source.suffix.lower()
    if not source.is_file() or ext not in (".glb",".vrm"):
        raise ValueError("需要 .glb 或 .vrm")
    if a.command == "reduce":
        destination(folder, a.out, ext)
        if not 0 < a.ratio < 1 or not 0 < a.error <= 1:
            raise ValueError("请检查剩余比例 (0,1) 与误差 (0,1]")
        deps = ["meshoptimizer"]
    else:
        if a.poses:
            path_in(folder, a.poses)
        if a.settle < 1 or (a.max_drift is not None and not 0 <= a.max_drift < math.inf):
            raise ValueError("静止测量帧数或角度无效")
        deps = ["three", "@pixiv/three-vrm", "pngjs", "gltf-validator"]
    for dep in deps:
        if not (modules/"node_modules"/dep/"package.json").is_file():
            raise DependencyError("缺少 Node 依赖 " + dep)
    options = {**vars(a), "source":str(source), "modules":str(modules), "ffmpeg":cfg.get("ffmpeg")}
    data = execute([cfg["node"], ROOT/"scripts"/"avatar.mjs", json.dumps(options)], folder)
    return json.loads(data.strip().splitlines()[-1])
