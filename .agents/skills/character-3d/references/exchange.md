# 按目标导出和实际回放

从已确认的可编辑工程派生交付件。先在副本处理实例、曲线、修改器、驱动器、材质转换和必要的烘焙。导出器不替你决定哪些高模、切割体、布料代理和辅助骨该交付。`--only` 支持通配符。显式列出关联骨架、网格、插槽和所需父级，省略时选当前可见且可渲染的 Mesh、Armature 和 Empty。输出只能是普通项目目录中的新文件。

```powershell
& $p -X utf8 -B $run export mio --version game --target unity --out hero.fbx --only Rig Body Head --motion
& $p -X utf8 -B $run export mio --version game --target unreal --out hero-ue.fbx --only Rig Body Head "SOCKET_*" --motion
& $p -X utf8 -B $run export mio --version game --target godot --out hero.glb --only Rig Body Head
& $p -X utf8 -B $run export mio --version live --target vrm --out hero.vrm --mapping avatar.json --only Rig Body Head
```

每次导出后在空场景重读，比较骨名、表情名、绑定网格数、`SOCKET_` 前缀插槽及请求的动作是否读到。查看 `readback.source`、`imported`、`missing`、`actions` 和 `passed`。失败的文件也保留供定位。只读回同名数据无法判断轴向、关节权重、动画或材质完全一致。用户指定的目标软件仍需按实际导入结果判断。

| 目标 | 当前输出策略 | 到目标端检查 |
| --- | --- | --- |
| Unity | FBX，负 Z 前向、Y 朝上，单位写入文件，关闭额外末端骨 | 先核对身高和朝向。Humanoid 校准必需骨、休息姿势和肌肉限制，通用骨架按 Generic，另看 BlendShape 与根运动 |
| Unreal | FBX，负 Y 前向、Z 朝上，保留辅助骨、形态与自定义属性 | 核对骨架根数量、身高、前向、Morph Target 导入、插槽父骨与武器握点。一个名为 SOCKET 的空物体未必会被解释为骨骼插槽 |
| Godot 或通用 glTF | `godot` 和 `glb` 都输出 Y 向上的 GLB，保留蒙皮、形态与额外属性 | 看 Skeleton 层级、重定向、Blend Shapes、透明发片排序、动画循环与根轨道 |
| VRM | VRM 1.0 人形骨与表情映射，可附弹簧链，不输出动作片 | 查正面、作者和许可、必需骨、实际表情、注视、头发与裙摆静置和转动 |

FBX 和 GLB 默认不主动应用网格修改器，避免丢失形态键。需要外观结果时先在可丢弃副本落实最终几何，核对三角划分、蒙皮和表情。`--motion` 采样当前场景时间线，不批量导出所有库存动作。多段独立动作保留各自范围和命名。复杂节点材质按[颜色与烘焙](textures.md#色阶与描边)处理。

## VRM 映射

将 `avatar.json` 放在项目内，用实际作者与骨名替换示例。`meta` 可补充当前插件支持的元数据字段，如 `version`、`copyright_information`、`allow_redistribution`。对交付前的许可和使用范围逐项核实，未给出的字段沿用当前插件或工程设置。

```json
{
  "meta": {"name":"Example", "authors":["Example Artist"], "version":"1.0"},
  "bones": {
    "hips":"Hips", "spine":"Spine", "head":"Head",
    "leftUpperArm":"UpperArm.L", "leftLowerArm":"Forearm.L", "leftHand":"Hand.L",
    "rightUpperArm":"UpperArm.R", "rightLowerArm":"Forearm.R", "rightHand":"Hand.R",
    "leftUpperLeg":"Thigh.L", "leftLowerLeg":"Shin.L", "leftFoot":"Foot.L",
    "rightUpperLeg":"Thigh.R", "rightLowerLeg":"Shin.R", "rightFoot":"Foot.R"
  },
  "expressions":{
    "blink":[["Head","Blink.L",1],["Head","Blink.R",1]],
    "happy":[["Head","Smile",1]], "aa":[["Head","Open",0.8]]
  },
  "springs":[{"name":"Side lock","bones":["Lock1","Lock2","Lock3"],
              "stiffness":0.7,"drag_force":0.4,"gravity_power":0.1,"hit_radius":0.008}]
}
```

`bones` 按 VRM 人形语义到 Blender 骨名一一映射，另需颈、胸、眼球和手指时显式加入。`expressions` 每项为对象名、相对形态键名和权重，多个部件共用一个表情时逐项绑定。弹簧链按连续父子排列，末端提供方向。指定 `springs` 会重建弹簧列表，已有碰撞组、中心骨或限制配置要在原工程和读回版本逐项复查。材料切换、MToon、眼球注视和复杂碰撞不由基础映射自动设计。

`--addon` 可临时指定兼容的 VRM Add-on Python 包目录。持久路径写在本机 `local.json` 的 `vrm_addon`，不会安装插件。检查工具需要 Node 和已有的 `three`、`@pixiv/three-vrm`、`pngjs`、`gltf-validator`，`--modules` 或 `local.json` 的 `modules` 指向含 `node_modules` 的目录。非 PNG 内嵌纹理还要 FFmpeg。使用自包含的 VRM 1.0，普通 GLB 的结构回读由 `export` 完成。

## 从冷启动到动作

```powershell
& $p -X utf8 -B $run check-runtime mio --source hero.vrm --require blink happy aa --settle 30 --max-drift 8
& $p -X utf8 -B $run check-runtime mio --source hero.vrm --poses poses.json
```

先查 `report.errors` 与 `warningCodes`。工具加载实际纹理和场景，按每秒 60 步静置，报告弹簧相对初始方向的最大角位移。`--max-drift` 单位为度，门槛根据项目姿态和重力设置决定。接着逐项触发表情，测索引实际引用的顶点最大局部位移和复位结果。`--require` 只列必须改变网格的键。中性或纯材质表情可没有位移。默认驱动头骨转动再复位，检查骨骼矩阵有效性。

自定义 `poses.json` 用归一化人形骨的局部四元数，顺序为 x、y、z、w。每行是一帧，未列出的控制量保持上一帧。旋转按子步球面插值，表情按帧赋值。示例只演示格式。

```json
{"fps":30,"frames":[
  {"bones":{"head":[0,0,0,1]},"expressions":{"happy":0}},
  {"bones":{"head":[0,0.08,0,0.9968]},"expressions":{"happy":0.5}},
  {"bones":{"head":[0,0,0,1]},"expressions":{"happy":0}}
]}
```

回放通过只覆盖 three-vrm 对该文件的实际加载、变形与矩阵检查。纹理颜色、眼神、形态幅度、真实应用的物理顺序与镜头观感仍要按目标环境复核。格式警告与失效项分别报告。
