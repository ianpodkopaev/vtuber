# 制作工具与夜希经验复用

入口是 [scripts/run.py](../scripts/run.py)。命令负责打开、检查、另存和重读，函数负责在项目自己的 `build(project, refs)` 或 `patch(project)` 里制作。脚本目录由启动器提供，函数不用安装为 Blender 插件。示例沿用[工具说明](tools.md)里的 PowerShell 变量 `$p`、`$run`。`mio`、版本和对象名都要换成实际工程值。

| 想处理的问题 | 直接入口 | 怎样判断 |
| --- | --- | --- |
| AI 生成的模型有脏斑、粘连、毛边 | [分层排查和局部精修](generated-models.md) · [clean_pigment、repair_outline](../scripts/generated_cleanup.py) | 无光照底色查串色，灰模和真实轮廓查锯齿。先确认选区，再独立开关补色和修边，保留分叉、图案和接触间隙 |
| 侧发换个角度就认不出、指不清要动哪一段 | [原线稿分色与网格对照](hair-revision.md)、[probe 定位与回读](tools.md#从另一机位找回同一个表面点) | 先追同一主束的各个尖，再看同一层的实际表面。一个点不能代表整束的归属 |
| 想用多面轮廓试做发束，担心夹子下凹、共根处分离 | [silhouette_volume](hair-revision.md#在项目脚本里裁出局部体积)、[surface_point](hair-revision.md#发饰附近出现凹痕)、[check-mesh --connected](topology.md#检查是否真的连在一起) | 保留遮挡未知区，先修发面再贴底座，在分叉前查共边 |
| 单束顺了，整头却没了原画的层次 | [preview --baseline](tools.md#固定重建前的预览)、[整头分层](hair.md#从单束扩到整头) | 用动工前的实物和当前候选对同一套线稿，分清改变的是交叠顺序、发尾留白还是材质 |
| 看真实头部线框，核实眼周偏方、嘴角挤压或头部过密 | [preview --style topology](topology.md#查看真实头部拓扑)、[按表现选修法](topology.md#先判断哪里值得改) | 分开皮肤与描边层。用同一条环线看静置与变形，再看原材质 |
| 眼角挤出尖点、嘴角与下巴串动 | [check-mesh](topology.md#让线沿着变形走)、[recover](topology.md#在新拓扑上恢复表情和蒙皮) | 找到实际点和面，在眨眼和张口时看局部弧线 |
| 骨架换控制方式跳动，手臂扭成细绳 | [limb、switch、twist、sample_skin](rigging.md) | 比切换帧、肩肘接触与留出的动作 |
| 一个动作带坏另一个，循环有顿挫 | [clip、presenter、bake_fk、check-motion](animation.md) | 先单轨，再合成，看根位移、脚和循环差值 |
| 录音口型、讲解动作和透明出镜 | [wav_opening、face_track、录屏合成](presenter.md) | 对照声音看闭唇、重音和停顿，在实际画面里看遮挡和透明边 |
| 图案糊、出血、共图冲突 | [check-uv](textures.md#图集密度和重叠) | 按目标尺寸测像素间隔，列明允许叠用的岛 |
| 高模细节转到实时模型 | [sculpt_copy、conform、bake、pack_channels](sculpting-baking.md) | 查实际法线、遮蔽和投射笼，再在目标光下复核 |
| 袖子碰裙摆、绣线滑动、预滚失效 | [cloth、contact、cache_shapes](cloth-simulation.md) | 从第一次接触看起，分开看代理、成衣和饰边 |
| 插画色块、细发实时化 | [cel、outline](textures.md#色阶与描边)、[guides、hair_atlas、cards](hair.md#从引导线到实时发片) | 明暗随光、逆光漏底、斜角和远景可读性 |
| 正式展示与后期 | [camera、lights](cinematography.md)、[passes、render-passes](rendering.md) | 试动机位、真实通道、透明边和颜色 |
| 配件、链条、资产版本 | [hardware、trim、collection](assembly.md) | 铰链极限、实例数量、链接及本地编辑边界 |
| 超预算或目标软件丢内容 | [性能与 reduce](optimization.md)、[export 与 check-runtime](exchange.md) | 分开记录制作工程、交换文件和实际读入器 |

## 从已存版本继续

先运行 `inspect` 找准基准上的对象、材质和父级。下面是一个针对衣物碰撞的项目脚本片段，只有确认出错顶点、运动区间和静置空间修正方向后才适用。`project` 是项目目录的 Path。数据写入新候选，原工程不回存。

```python
# artifacts/mio/sleeve.py
import bpy
from fit_tools import contact

def patch(project):
    cloth = bpy.context.scene.objects["Sleeve"]
    contact(cloth, "Elbow compression", [62, 63],
            radius=.035, shift=(0, .004, 0), region="Inside",
            keys=[(16, 0), (21, 1), (26, 0)])
```

```powershell
& $p -X utf8 -B $run inspect mio --version fitted --only Sleeve
& $p -X utf8 -B $run patch mio --from-version fitted --version elbow --script sleeve.py --protect Face
& $p -X utf8 -B $run check-motion mio --version elbow --rig Rig --frames 16 26 --pair Sleeve Cuff
```

`capabilities` 给出参数和返回结构。进程成功表示命令做完。检查命令再看 `passed`、`exceeded`、具体异常或 `readback.passed`。减面看 `reduced` 和 `reached`。`check-uv` 单列疑点，按材质和允许的复用决定处置。出错时查标准错误中的 `kind` 和 `exit`。已生成的外部文件独立于 .blend，重试使用新名字。

## 夜希项目里哪些方法值得保留

| 原来遇到的问题 | 可迁移的处理 | 下次先排除什么 |
| --- | --- | --- |
| 只改眼线，闭眼时睫毛悬空 | 固定眼睑边带，按同组表情传递相对位移。独立部件用 `recover(..., follow=True)`，曲率大时沿睑缘分段约束 | 先遮发检查眼睑本身，再看眼线。外眼角不能跨到下睑最近面 |
| 修脸后眼球、耳饰与侧发一起错位 | 保留裸头、带发和整装三种同机位观察。先改支撑面，再让附着点跟随，分别看静止和极端表情 | 头部投影、眼球旋转中心和局部贴附是不同问题 |
| 褶裥两侧世界距离很小，缝线吸到另一层 | 用源顶点组限制投射。`edge_distances` 沿网格边计算距离，`contact` 在局部平滑衰减并于接触前后回零 | 回折处和另一层必须在拓扑或蒙版上隔开。最近距离无法辨认布的正反 |
| 转身时肩肘突然跳边、袖口被拉长 | `joint` 在两段骨长约束下保留原来弯向。`switch` 匹配后才切换。用 `sample_skin` 在多个姿势上拟合有限权重 | 不可达目标需重新安排动作。用没参与拟合的抬臂和回落检验 |
| 分叉像硬插上去，遮住亮缝又出现凹槽 | 顺母束预排支尖的边线，在同一切面看宽厚、分流和实际开口，恢复接触或覆盖后复看侧逆光 | 发根是否有连续来处，原图是否真的要露底，成品有无破坏正面轮廓与发饰位置 |
| 发丝近看好、直播端成本高 | 按同一批主束生成可重复的发片和透明纹理，给不同距离保留相同分缝和遮挡。逐级测面数和透明层 | 主束轮廓、发际线、材质透明与碎发是不同层。先修最早出错处 |
| 减面后表情没了、冷启动头发弹开 | 播放版尽量沿用原顶点。编辑网格换点后按[对应关系](topology.md#保住已有绑定并交回新版本)恢复修形和蒙皮。用实际文件驱动表情并复位，再回放归一化姿态 | 先区分文件结构、运行时变形、真实客户软件三层证据 |

这些方法来自角色工程的眼睑、裙边、接触、关节、发束和交付脚本。角色名称、旧网格行列、骨名、配色和创作参数留在原项目。专项划分也参考了 [Blender Skills 1.3.0](https://github.com/arjun988/blender-skills) 中有关布线、绑定、动作、材质、烘焙和交付的做法。此处按本项目的构建、补丁和验收方式实现，无需外部技能包。
