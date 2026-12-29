# HairLab 参数化头发工具

外部 Agent 通过 `scripts/run.py hair` 操作。数值部分使用 Python 和 NumPy，Blender 在独立后台进程里测量、建模和渲染。项目内没有聊天、模型调用或驻留服务。当前验证环境为 Windows、Python 3.12、Blender 5.2.6。Blender 路径沿用工程的 `local.json` 或 PATH。

## 从命令行开始

在仓库根目录执行。下文 `$py` 使用本机解释器，其他环境可换成装有 NumPy 的 Python。每条命令成功时输出一份含 `action, design, revision, result` 的 JSON。错误写到标准错误。退出码 2 表示输入错误，3 表示找不到资源，4 表示版本或路径冲突，5 表示缺少依赖。

```powershell
$py = 'D:/Tools/Python312/python.exe'
& $py -X utf8 -B scripts/run.py hair demo schema
& $py -X utf8 -B scripts/run.py hair demo create --design curl --recipe examples/hairlab/fork.json
& $py -X utf8 -B scripts/run.py hair demo inspect --design curl --lock curl.L
& $py -X utf8 -B scripts/run.py hair demo sheet --design curl --lock curl.L --out curl.html
& $py -X utf8 -B scripts/run.py hair demo edit --design curl --revision 1 --change '{"locks":{"curl.L":{"width_scale":1.15}}}' --plan wide
& $py -X utf8 -B scripts/run.py hair demo check --design curl --plan wide --full
& $py -X utf8 -B scripts/run.py hair demo preview --design curl --plan wide --views front three --out wide.png
& $py -X utf8 -B scripts/run.py hair demo apply --design curl --revision 1 --plan wide
& $py -X utf8 -B scripts/run.py hair demo build --design curl --mode hybrid --out curl.blend
& $py -X utf8 -B scripts/run.py hair demo restore --design curl --revision 2 --to 1
& $py -X utf8 -B scripts/run.py hair demo history --design curl
```

项目名是 `hair` 之后的第一个位置参数，`--design` 用于区分同一项目中的不同发型。示例输出位于 `artifacts/demo/hair/curl/`。省略 `--design` 时使用 `main`。发型名、提案名和文件名不能带目录。命令不会覆盖已有版本、提案或同名输出。重复试验时使用新名称。PowerShell 传递内联 JSON 有引号问题时可直接传 UTF-8 JSON 文件路径。

- `schema` 返回可选动作、输出模式、参数名、默认值与说明路径。`inspect --full` 返回完整设计，`inspect --lock ID` 读取一束的控制参数、测量和展开数据。
- `edit`、`solve`、`fit-head` 需要当前版本号。省略 `--plan` 只计算，指定名称则保存具名提案，不改变当前版本。读取历史提案时同时传它的原始 `--revision`。
- 检查返回值中的 `result.passed` 和 `issues`。进程退出码 0 仅表示完成了命令。约束不满足的试验可以预览，`apply` 和 `build` 会拒绝不满足设计硬约束的结果。需要排查实体接触时另外运行 `audit`。检查结果没有写成隐式全局限制。
- `apply` 在提案的基准版本仍是最新版时新增一个版本。恢复会保留全部旧版本。提案、原始采样和版本文档与可交付的 Blender 工程分开保存。版本文件记录参数，重建会使用当前安装的算法和关联的参考文件。
- `--change` 使用 JSON Merge Patch，对象递归合并，数组整体替换，字段设为 `null` 表示移除该覆盖。关闭自动发束应设 `enabled:false`。删除其覆盖会恢复自动生成。

## 以真实头模创建整头短发

先准备朝向 −Y、Z 轴向上的独立头部网格。可传入眼睛对象、只包含头模和五官的集合。如果模型包含全身或帽子，先选择独立头部。下面的对象名适用于本机夜希 Fiber190 示例，仓库不附带源模型。

```powershell
$src = (Resolve-Path 'artifacts/midnight-cat/Midnight-Cat-Hair-Fiber190.blend').Path
$head = '参考 · 80 · Visage'
$iris = '参考 · 80 · Iris'
& $py -X utf8 -B scripts/run.py hair demo create --design bob --recipe examples/hairlab/bob.json --blend $src --head $head --eye $iris --eye "$iris.001" --context '06  头模参考'
& $py -X utf8 -B scripts/run.py hair demo edit --design bob --revision 1 --change examples/hairlab/eye-clearance.json --plan face
& $py -X utf8 -B scripts/run.py hair demo apply --design bob --revision 1 --plan face
& $py -X utf8 -B scripts/run.py hair demo audit --design bob
& $py -X utf8 -B scripts/run.py hair demo fit-head --design bob --revision 2 --limit-mm 10 --plan nape
& $py -X utf8 -B scripts/run.py hair demo audit --design bob --plan nape
& $py -X utf8 -B scripts/run.py hair demo apply --design bob --revision 2 --plan nape
& $py -X utf8 -B scripts/run.py hair demo build --design bob --out portrait.blend
& $py -X utf8 -B scripts/run.py hair demo preview --design bob --views front three side back --out portrait.png --size 896 --samples 20
```

`analyze-head --blend ... --head ...` 可单独读取尺寸。创建时会自动测量。工具沿 96 个方位和 49 个极角采样外表面，缺失方向使用头部包围椭球近似。检查 `coverage`、下巴和头顶标记是否符合预期。头部有凹处、开口、耳朵、张开的嘴或非标准朝向时可能有误差。发型的毫米坐标记录在当前世界坐标系。新工程链接原文件的头部集合，移动工程时请保留相对位置，或在 Blender 重定向链接。无头模时由 `head.center` 和 `head.radii` 决定参考椭球，只输出头发。

## 夜希的分层短发

[夜希配方](../examples/hairlab/nyxie.json) 使用 `layered_bob`。它读取头部中心、半径、下巴和眼部位置。三次样条描述主发束，卷尾按入口切线接圆弧，宽度、厚度、扭转和收尖比例沿弧长变化。原始工程只链接头脸、猫耳和月亮发夹三个集合。建模尺寸以毫米计。可以从另一个项目目录重建同一设计。

```powershell
$src = (Resolve-Path 'artifacts/midnight-cat/Midnight-Cat-Hair-Fiber197.blend').Path
$iris = '参考 · 80 · Iris'
& $py -X utf8 -B scripts/run.py hair demo create --design midnight --recipe examples/hairlab/nyxie.json --blend $src --head '参考 · 80 · Visage' --eye $iris --eye "$iris.001" --context '06  头模参考' --context '07  猫耳与耳毛' --context '08  月亮发夹（可隐藏）'
& $py -X utf8 -B scripts/run.py hair demo edit --design midnight --revision 1 --change '{"recipe":{"layered":{"cheek_turn_deg":117,"cross_mm":18}}}' --plan curl
& $py -X utf8 -B scripts/run.py hair demo preview --design midnight --plan curl --views front side three back --out curl.png
& $py -X utf8 -B scripts/run.py hair demo audit --design midnight --plan curl
& $py -X utf8 -B scripts/run.py hair demo sheet --design midnight --plan curl --lock C.R2 --out cheek.html
```

在这台机器上，现有项目为 `hair-studio`，发型名为 `midnight`。先用 `inspect` 读取当前版本再提出修改。更换模型时调整 `--context` 和 `recipe.mounts` 的集合名。没有配饰时省略对应集合并将 `mounts` 设为 `{}`。缺少眼部标记时还要去掉依赖眼睛的两项 limits。

| 造型 | 参数和检查 |
|---|---|
| 交叉刘海 | `recipe.layered.cross_mm` 是每侧向另一边跨过分线的距离，`sweep_mm` 平移交叉中心，`opening_mm` 控制眉上开口。主刘海启用 `keep_front`，避让前额时只动深度。 |
| 贴脸卷发 | `cheek_tiers` 控制两侧各有几层，`cheek_step_mm` 决定每层高差，`cheek_reach_mm` 是卷尖到头部中线的目标距离，`cheek_turn_deg` 决定卷曲角度。`profile_clearance_mm` 调整鬓发在眼角的退让，`jaw_depth_mm` 控制发尾向脸颊回卷的深度。 |
| 后发和碎发 | `back_pairs`、`back_cross_mm` 控制背面交叠。顶层的 `recipe.nape` 指定后颈内层数量，`layered.nape_raise_mm` 控制内层上提。外卷的伸展和回勾由 `loop_reach_mm`、`loop_turn_deg` 控制。分支的 `root_inset` 取 0 到 1，越大越靠近主束中心。 |
| 呆毛与配色 | `tuft_height_mm`、`tuft_span_mm`、`tuft_width_mm` 和 `tuft_direction` 控制呆毛。`recipe.finish` 的 `tip` 和 `fringe` 分开染色，染色与高光高度使用相对头部中心的 Z 除以头部半高。`portrait` 开启白光人像预览。 |
| 配饰 | `recipe.mounts` 以独立配饰集合为键。先按 `x_mm`、`z_mm` 和 `tilt_deg` 移动和倾斜，再沿正面视线测量各部件下方的头发表面，按 `gap_mm` 统一移动实例。深度估计使用每个网格的采样分位数，需从斜侧检查小挂件。 |

`limits.eyes_clear` 检查正面虹膜椭圆。`limits.min_profile_mm` 检查虹膜中间一半高度内、眼睛外侧的头发截面到眼球中心平面的最小后退量。两者只检查头发。发饰、睫毛和侧脸轮廓需要结合渲染判断。`audit` 还会返回按三角面相交关系得到的 `component_count` 和主组之外的 `outside_main`。完全包在其他发束里的小束也可能被列出。一个相交组仍由多个可编辑物体组成。

## 从直发裁片到交叉造型

[夜希日光版配方](../examples/hairlab/nyxie-daylight.json) 在 `recipe.dress` 中指定裁片和交叉。可在上面的 `create` 命令中替换配方并改用新设计名。下列例子查看本机已有的 `midnight`。生成的预览文件名需要尚未使用。

```powershell
& $py -X utf8 -B scripts/run.py hair hair-studio inspect --design midnight --stage cut --lock A.R
& $py -X utf8 -B scripts/run.py hair hair-studio preview --design midnight --stage cut --only A.L A.R A.arc D.L1 D.R1 U1.03 --out strips.png
& $py -X utf8 -B scripts/run.py hair hair-studio preview --design midnight --stage straight --views front side --out comb.png
& $py -X utf8 -B scripts/run.py hair hair-studio preview --design midnight --stage styled --views front three side back --out dressed.png
& $py -X utf8 -B scripts/run.py hair hair-studio audit --design midnight
```

`cut` 是沿局部 −Z 展开的无扭转直束。每个截面有左右宽度和厚度。默认长度由拟合前的引导线估算，要在改造型时锁住长度，用 `cuts_mm` 写入发束 ID 和毫米数。比如日光版将 `A.R` 固定为 209 mm。`straight` 将发根和分支接到头上，发梢顺着重力方向垂下。`styled` 沿目标方向逐段弯曲，用同一批截面收尖和染色。`max_length_error_mm` 只比较三个阶段的中心线长度。Blender 实体与发片的 `HairCut`、`HairStraight` 点属性保存前两阶段的物体空间坐标。它们供检查和二次变形使用，不含动态模拟。

每条 `crossings` 指定外侧的 `over`，再用 `under` 指定另一束，或者用 `under_group` 指定整层。下面让右侧刘海在最后 31% 压过左侧刘海，同时让后发细束露在外层之上。

```json
[
  {"over":"A.R","under":"A.L","view":"front","start":0.69,"gap_mm":0.9},
  {"over":"D.L1","under_group":"veil","view":"back","start":0.53,"gap_mm":0.36}
]
```

工具按依赖顺序计算遮挡。在 `over` 的指定区间内找投影范围重叠的截面段，沿视线平滑调整深度，并在恢复段长后复测。`front` 朝 −Y 为外侧，`back` 朝 +Y 为外侧。`measured_mm` 是重叠截面包围盒之间的保守间距，容差 0.005 mm。未投影重叠会得到 `null`，间隙不足、未重叠和循环依赖都会阻止应用。该判断不覆盖其它发束。`audit.tail_pair_count` 另统计两束各自末段 30% 的网格面相交对数，包含刻意叠放的分支。

内层卷尖太密时，先调 `curl_fork_spacing_mm` 错开分支高度，再用 `curl_fork_scale` 调整露在外面的分叉粗细。`temple_turn_mm` 指定鬓角向脸颊回拢的距离，`guide_smooth_mm` 控制引导线平滑距离，`tier_spacing_mm` 控制内外层距离。`finish.sun`、`rim` 和 `translucence` 分别调整受光面的暖光、轮廓反光和发梢透亮感。

## 从原画识别走向和局部遮挡

`trace-reference` 需要 Pillow、SciPy 和 NumPy。读取结果和编辑已保存的配方只需要 NumPy。下面从本机夜希的第 3 版生成一份可预览的提案。其它设计可以从日光版配方创建，换成对应的名称和版本。每次运行请用新的输出文件名和提案名。

```powershell
$ref = 'artifacts/midnight-cat/Nyxie-V178-高清参考'
$out = 'artifacts/hair-studio/hair/midnight'
& $py -X utf8 -B scripts/run.py hair hair-studio trace-reference --design midnight --image "$ref/02-正背面.png" --guide examples/hairlab/nyxie-back-guide.json --out back-reading.json
& $py -X utf8 -B scripts/run.py hair hair-studio trace-reference --design midnight --image "$ref/04-斜后方.png" --guide examples/hairlab/nyxie-flank-guide.json --out flank-reading.json
& $py -X utf8 -B scripts/run.py hair hair-studio edit --design midnight --revision 3 --flow "$out/back-reading.json" --flank "$out/flank-reading.json" --change examples/hairlab/nyxie-swirl-change.json --plan back-flow
& $py -X utf8 -B scripts/run.py hair hair-studio check --design midnight --plan back-flow --lock G.S07
& $py -X utf8 -B scripts/run.py hair hair-studio preview --design midnight --plan back-flow --stage primary --views back --out broad.png
& $py -X utf8 -B scripts/run.py hair hair-studio preview --design midnight --plan back-flow --views back rear-three side front --out sweep.png
```

打开两个 JSON 旁边的同名 HTML 就能在原画上看箭头。点一组编号看转向，点交点看两条边，取消显示走向可直接查看原图。移动原画后需要维持相对路径。原画上的分发点和头顶最高处是两个位置。

- `part_px` 标分发点，`bounds_px` 限制找线范围，`section` 和 `extra_sections` 指定横向扫描线的左端、纵坐标和右端。坐标从图像左上角起算。扫描线只给出找线的范围。工具在亮度低谷寻找起点，沿局部方向向两端追踪。虚线表示图像证据不足的段。`sweep_px` 记录可见路径首尾和显著横向转弯。只追踪向发梢逐渐下降的可见段，回钩和隐藏的发根仍靠造型推断。
- `selection` 用覆盖率、纵向跨度和末端高度筛选主要边线，合并重复线。有多个交点支持时会保留一部分可见度偏低的局部边线。发顶到下缘的距离为 `H = hem_y - crown_y`。末端高度 `(y - crown_y) / H` 达到 `liner_start` 的组归入内层，这是两层短发的造型假设。需要人工指定时可用 `bundles` 替换 `selection`，按边线编号指定 `kind`、`level`、`members` 或 `width`。
- `crossings` 另外记录交点两侧的连续度和局部方向吻合度。两种判断一致且证据足够时才写入 `over`、`under`。两边都连续、弱线条或相互矛盾时保留 `unresolved`。只把双方都入选且有顺序的交点放入三维约束。此顺序只在交点附近生效。

背面用 `u = (x - center_x) / H`、`v = (y - crown_y) / H`。默认横向中心取分发点。设头模发型高度为 L，背面主束的横向坐标为 `part - L*u`，高度为 `top - L*v`，深度由头部椭圆截面、分层间距及交点附近的抬升共同决定。边线作为整组的走向参考，宽度由相邻线距估算。小束跟随主束弯曲，到后段才分离。`--flank` 可选，用于有同方向斜后方参考的耳后区域。此处按相对背面 42° 放置，`F.` 来自图中可见侧，`M.` 镜像到另一侧。两个视角独立选区，避免同一发束生成两遍。它们不用于三角测量。旧配方中独立的 D、W 发束和对应的裁剪、交叉规则由本例的变更文件停用。

`layer_checks` 对造型后的实体截面投射正交射线，同时核对所有发束和仅保留主束时最靠外的一组。遮挡对象缺失或被其它组挡住时不能应用。此项只验证指定交点。用 `check --lock G.S07` 或 `check --full` 获取 `direction_checks`，其中 `reversed_or_flat` 统计原画中横向移动超过发高 2.8% 的采样段里，投影反向或变直的数量。这只衡量引导线传递到模型的情况。要判断读图是否正确仍需核对原画，查看发尾相交可用 `audit`。Blender 实体上的 `hair_bundle` 和 `hair_primary` 可对应到识别结果。

### 纠正接错的发束

第 5 版用[背面引导参数](../examples/hairlab/nyxie-back-lines.json)和[斜后方引导参数](../examples/hairlab/nyxie-flank-lines.json)复现标注。这里的引导点是原画坐标。截图有缩放或留白时先对齐原画。旧的第 4 版和两个初次识别结果仍然可用。

```powershell
& $py -X utf8 -B scripts/run.py hair hair-studio trace-reference --design midnight --image "$ref/02-正背面.png" --guide examples/hairlab/nyxie-back-lines.json --out ink-rear.json
& $py -X utf8 -B scripts/run.py hair hair-studio trace-reference --design midnight --image "$ref/04-斜后方.png" --guide examples/hairlab/nyxie-flank-lines.json --out ink-side.json
$settings = '{"recipe":{"dress":{"flow":{"nape_tuck_mm":21,"liner_inset_mm":17,"curl_relief_mm":14,"width_scale":1.01,"side_release_mm":31,"fan_mm":3.5}}}}'
& $py -X utf8 -B scripts/run.py hair hair-studio edit --design midnight --revision 4 --flow "$out/ink-rear.json" --flank "$out/ink-side.json" --change $settings --plan ink-guided
& $py -X utf8 -B scripts/run.py hair hair-studio check --design midnight --plan ink-guided --lock G.F.B1.S03
& $py -X utf8 -B scripts/run.py hair hair-studio preview --design midnight --plan ink-guided --views rear-three back --out ink-check.png
```

在引导文件里设置 `lineart: true`，HTML 允许在原图和从原图提取的线稿之间切换。`ribbons` 的键对应初次找线的候选编号，改动扫描线后要检查编号是否还对应同一条线。每个条目的 `via_px` 从靠近发根的一端按顺序指向发梢，`width_px` 给出搜寻两侧边线的大致宽度。可设置 `taper_start` 控制何时开始收尖。`kind` 明确选择这个发组所属的层，`parent` 可把背面局部分叉附着到一束已选的主发上。用“修正处”检查浅色区域，打开“旧路径”核对错接处和新路径的差别。

工具沿引导线的法向寻找成对的边缘，并在连续截面之间约束中心位置和宽度变化。浅色纸面上的深发还检查两条边之间的背景空隙。只有双侧均有图像证据的截面参与估宽，中断部分沿同一束插值。`tracks[id].ribbon` 记录两侧边界、引导点和原始路径。`paired_fraction` 是双边有证据的采样比例，不能当作准确率。交叉时 `contacts` 记录边界接触位置和支持方向，只有至少两个有效判断且方向一致才采用。模型里的 `widths` 保存相对发高的逐段宽度。侧面分叉沿父束的深度移动，斜后方仍使用镜像假设。未加引导的区域继续使用原有单线方法。

### 从五视图线稿调整三维发束

夜希第 6 版的输入是 [线稿标注](../examples/hairlab/nyxie-atlas.json) 和 [三维发束对应表](../examples/hairlab/nyxie-atlas-weave.json)。`atlas` 生成的 `Nyxie-Atlas.json` 记录各视图的可见段。不同角度可能画到同一束头发，`routes` 指定哪些段属于同一束，`runs` 可用编号或 `[编号, 起始行, 结束行]`。发根被挡住时沿头模弧面接到发顶。两侧外卷用正背轮廓确定宽高，用侧面走向控制前后弯曲。`mirror` 用于缺少对应线稿的另一侧。

要调整交叉关系，先检查 `crossings` 中由上到下排列的两个编号，再沿发束长度修改 `relief` 的毫米偏移。`taper` 控制从何处开始收尖，`hook` 用半径和转角控制回卷。检查遮挡时同时看背面、两侧斜后方和俯视。下例从第 6 版起草新提案，保留当前版本。

```powershell
$out = 'artifacts/hair-studio/hair/midnight'
& $py -X utf8 -B scripts/run.py hair hair-studio edit --design midnight --revision 6 --flow "$out/Nyxie-Atlas.json" --change examples/hairlab/nyxie-atlas-weave.json --plan weave-adjust
& $py -X utf8 -B scripts/run.py hair hair-studio preview --design midnight --plan weave-adjust --views back rear-three rear-three-left top --out weave-adjust.png
```

### 成对调整后脑弧线

夜希第 7 版使用[左右成对的后发配方](../examples/hairlab/nyxie-paired-back.json)。沿用 `edit --flow` 命令时，指定当前版本、新配方和未使用过的提案名。`zone: pair` 用 `id` 和 `opposite` 关联左右两束。每对只需修改一次 `arch`，工具按头顶分缝镜像整条弧线。相同发束在斜后图中另有编号时，在 `matches` 登记对应关系。比如耳后的 H22 对应背面 B04，检查 H06 的遮挡时仍从斜后方观察。

`root`、`turn`、`end` 分别是发根、最宽处、发尾沿发型高度向下的位置。`span`、`inset` 是最宽处和发尾离中线的距离。五个量都以发型高度为单位。`pitch` 控制起弧的斜度，`sweep` 控制收尾的斜度，`relief` 仍用毫米控制前后层次。用 `check --full` 读 `pair_checks`，查看造型后左右中心线的镜像偏差、是否越过中线、前四分之一的展开距离和发尾回收距离。截面是否相交另看 `audit`。

## 怎样描述造型

参考 [短发配方](../examples/hairlab/bob.json)、[局部修改](../examples/hairlab/eye-clearance.json) 和 [镜像分叉](../examples/hairlab/fork.json)。

| 范围 | 参数与作用 |
|---|---|
| 整体 | `recipe.style` 支持 bob、layered_bob、long、wave、ponytail、twins、braid、bun、custom。后四种束发造型使用简化路径，可在生成后继续编辑。custom 仅使用明确给出的发束。 |
| 刘海 | `bangs` 可选 sweep、parted、straight、airy、none，`fringe_count` 指定束数，`part` 调节分缝，`bang_offset_mm` 调整末端高度，正值上移。 |
| 长度和层次 | `length_offset_mm` 以模型下巴为基准，正值向下。分层、贴脸和发尾错位还会产生局部偏移。`layers` 和 `count` 决定主束数量，`nape` 控制后颈内层。 |
| 体积和卷曲 | `crown_volume_mm`、`side_volume_mm`、`curl_radius_mm`、`curl_angle_deg`。正角内扣，负角外翻。主束以圆弧为起始造型，再叠加横向弯曲和间距修正。 |
| 细节 | `wisps` 控制碎发数量，`accents` 控制每组的分支数，`ahoge` 开关头顶翘发。`seed` 固定随机差异，`symmetry` 影响成对束的随机差异。严格对称请使用 mirror。 |
| 输出 | `stations` 为沿发束采样点数，`sides` 为实体环分段数，`strokes` 为表面细线数，`strands` 为纤维模式每束根数。`color` 和 `highlight` 使用 0～1 线性 RGB。 |

`locks` 以名称为索引。A01 等为刘海，B1.01 等为分层主束，N01 为后颈内层，W01 为碎发，F01 为翘发，.d1 等为自动子束。Agent 应先读取当前 ID，改变配方的束数后重新检查引用。

每束选择一种来源。以下数据用毫米和角度，表格第一列为比例时必须从 0 严格递增到 1。

| 来源 | 输入 |
|---|---|
| 明确空间路径 | `points` 为若干 [x,y,z]，按路径长度插值。 |
| 正面与深度 | `front` 为 [t,x,z]，`depth` 为 [t,y]，共享从发根到发尾的参数 t。 |
| 贴头区域 | `surface` 为 [t,方位角,极角,外抬毫米]。方位 0 朝前，90 朝 +X，极角 0 在顶部。 |
| 分叉 | `parent` 指定父束，`at` 为父束弧长比例，`root_across` 为横向位置，0 在中心，±1 在两侧。偏移从零平缓展开。 |
| 镜像 | `mirror` 指向另一束，绕头部中心的 X 平面镜像，交换左右半宽并反转扭转角。 |

截面 `profile` 每行是 [弧长比例,左半宽,右半宽,全厚度,扭转角]。尖端默认合并成单个顶点。`tip:"flat"` 需要末端宽厚都大于零。用 `axis` 指定发根宽度方向，后续采用平行移动标架。可单独覆盖 `width_scale`、`thickness_scale`、`roll_deg`、`tip_offset_mm`。`offset` 每行是 [t,dx,dy,dz]，`bend` 每行是 [t,局部横移,局部法向位移]。使用 `fit:true` 时会根据头皮采样和 `clearance_mm` 尝试外推。

`project` 在指定视图固定中心线。front 为 [s,x,z]，side 为 [s,y,z]，top 为 [s,x,y]。两张图共用的坐标必须一致，冲突会报告具体轴和差值。图像需先换算到同一套正交毫米坐标。单张图片不能唯一确定隐藏深度。

## 约束、检查和局部求解

```json
{
  "rules": [
    {"kind":"cover","lock":"A06","other":"A07","view":"front","range":[0.55,0.9],"mm":1,"adjust":true,"preserve":"front","limit_mm":6},
    {"kind":"clearance","lock":"A06","mm":2,"adjust":true},
    {"kind":"eye","lock":"A04","eye":"参考 · 80 · Iris","mm":1,"adjust":true}
  ],
  "limits":{"max_peak_deg":20,"min_scalp_mm":0,"eyes_clear":true}
}
```

这些是可选的设计条件。规则默认只检查，`adjust:true` 才会移动指定束，关联子束随父束重新计算。cover 只在选定视角的截面投影框相交时比较前后间隔，没有重合区域会报告未覆盖。gap 对两束的采样截面使用外接球估计间距。eye 使用标记眼部的投影椭圆。clearance 使用头皮采样。可设置 `range` 限定评估区段、`limit_mm` 限制位移。约束形成环或不可同时满足时，请检查具体 ID 和冲突，避免自动放宽受保护的条件。

`check` 检查中心线、截面、眼部采样、规则和全局 limits。峰值折角指相邻采样段的转向角，跨不同采样密度时不可直接比较。`min_scalp_mm` 是径向估值。`audit` 另用 Blender 三角面测试头模接触、退化和发束间交叠。交叠包括刻意叠放的发根和分层，不会一律拒绝。实体完全包围、细丝、未指定的配件和运动中的碰撞不在该检查范围内。`fit-head` 对发生接触的主束逐步提升间距并复查，超过移动预算时返回剩余冲突。发片和实体建议用各自的输出模式检查。

局部平滑使用共享深度位移，按原始弧长最小化二阶差分。区段前后各两点固定。默认固定正面投影和区段内各条路径的平均长度。报告另列单条长度变化上限。用 `--range 0.68 0.98` 跨采样密度选择范围，或 `--knots 79 99` 精确指定原有采样点。后者含两端，编号从 0 开始。可用 `--preserve side` 或 `top` 固定其他平面，`--allow-shorten` 放开平均长度约束。正交坐标保持不变仍可能发生可见遮挡变化。

## 修正已有发束

```powershell
& $py -X utf8 -B scripts/run.py hair demo bind --design b03 --blend $src --head $head --object '纯发丝 · B03' --lock B03 --rows '206:265,414:456'
& $py -X utf8 -B scripts/run.py hair demo solve --design b03 --revision 1 --lock B03 --knots 79 99 --limit-mm 1 --preserve front --max-peak-deg 13 --plan soft
& $py -X utf8 -B scripts/run.py hair demo audit --design b03 --plan soft
& $py -X utf8 -B scripts/run.py hair demo sheet --design b03 --plan soft --lock B03 --out B03.html
& $py -X utf8 -B scripts/run.py hair demo apply --design b03 --revision 1 --plan soft
```

每份绑定针对一个对象或一个子组，行选择采用从 0 起的半开区间。CURVES 和 CURVE 需要各条路径的点数一致，至少 6 点。CURVE 使用控制点。夜希 Fiber 系列的配套抽样走向、控制线和方向属性会按对应关系同步。网格需要 `--guide` 指定单条导向线，并用 `--group` 或 `--radius` 指定作用范围。顶点和形态键按原始导向线的位移变形，保留原有拓扑。原网格需要已有可用的导向线，这一步不会自动从融合网格反推出全部发束。

也可以用 `--npz 文件 --lock 键名` 导入形状为 [条数,采样点数,3] 的毫米坐标，导入时仅保存选定数据。绑定支持 `offset`、`tip_offset_mm`、`width_scale`，以及设置 `taper_at` 和 `taper_ratio` 控制末端收拢。绑定工程的 `build` 会重开来源并另存完整新文件，可能与原工程大小接近。只检查改动时直接用 `audit`，查看 `binding.guide_error_mm` 和 `binding.evaluated`。未测试头部三角面时，`audit.head_tested` 为 false。

## 从画面定位到发束

```powershell
& $py -X utf8 -B scripts/run.py hair demo probe --design bob --views front --size 896 --pixel 445 452
& $py -X utf8 -B scripts/run.py hair demo probe --design bob --size 896 --lock A06 --at 0.83
```

`probe` 使用相同的正交相机，原点在左上。定位时保持文档版本、提案、模式、尺寸、视图和 `--only` 一致。`first` 是首先遇到的表面，`layers` 按射线距离列出每束的第一次命中，包含实际世界坐标和弧长比例。模型后面的发束可能被头模遮住。该命令检测发片或实体，忽略附加细丝、透明材质和眼部装饰。绑定工程可用仓库原有的 `run.py probe`。

`sheet --lock ID` 默认给出二维投影、展开宽度、厚度、扭转和深度的数值表。加 `--out 文件.html` 生成离线滑动查看页面。导入发丝的宽度来自采样，截面没有原始扭转设计数据。

## Blender 输出和人工微调

`--mode` 可选 solid、cards、fibers、hybrid。混合模式为实体加细线。实体和发片带 Flow UV。各束共用 0～1 的流向空间，适合程序化材质，不是互不重叠的烘焙图集。`--only A06 A06.1` 只生成指定束。`--turntable 12` 输出 12 张环绕静帧，多视图文件名按顺序和角度自动区分。

在 Blender 打开生成的配方工程，文本编辑器打开并运行仓库的 `scripts/hairlab_panel.py`。在三维视图侧栏 HairLab 中读取发束、单独显示，调整宽厚与发尾，或选中导向线进入编辑模式。返回物体模式后使用“转为独立路径”，该束原来的生成关系将被当前路径替代。局部修改会重建受影响的部件。直接手工改最终网格不会更新设计参数。

工程的 `HairLab.json` 保存设计。用面板改变后另存为新文件，再用 `edit --blend 修改后的.blend --revision 当前版本 --plan 名称` 把内嵌参数读回 CLI。检查后再 apply。面板只在当前 Blender 会话注册，无需安装服务。已有曲线或网格绑定请走 CLI。

## 检查头顶和发束交界

先用灰模和截面检查相邻发束的高度与走向。把局部截面放回整头的弧面上看，保留分缝、主束体积和发梢分流。几何连续但换光时仍有亮暗断层，再查法线和材质。

直接生成的三角网格可能没有可编辑的导向线和截面。只清理发缘时，按[生成模型精修](generated-models.md#毛刺锯齿和轮廓修复)处理。

## 复核

`python -B tests/test_hairlab.py` 在内存中检查分叉连接、镜像、平均长度、固定投影、不可行约束和收尖。需要真实 Blender 时，请在对应设计上调用 preview、audit 或 build。其他发型模板和新角色仍需独立检查造型、眼睛遮挡和局部接触。
