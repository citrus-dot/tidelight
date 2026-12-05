# 汐の塔 · Python 课程汇报素材

整理日期 2026-12-05。源码基于 TideLight 0.7.0，运行依赖为 Python 3.12+ 和 pygame-ce。游戏是一款原创精准平台游戏，玩家操控维修无人机，在水下基站里跑跳、冲刺、攀墙和点亮信标。

**按下一次跳跃键后，Python 如何处理输入、更新角色、检查碰撞，并画出结果？** 课程可以沿着这条链路展开。

本文的优化代码片段、性能数据和 153 项测试结果对应课程准备时的本地整理版。

## 项目结构

| 层 | 主要代码 | 职责 |
| --- | --- | --- |
| 入口和输入 | [`__main__.py`](../src/tidelight/__main__.py)、[`app.py`](../src/tidelight/app.py)、[`bindings.py`](../src/tidelight/bindings.py) | 解析启动参数、创建窗口、处理键盘事件、调度固定逻辑步 |
| 房间模拟 | [`world.py`](../src/tidelight/world.py) | 从地图建立房间，更新角色、碰撞、机关和单房间胜负 |
| 战役和数据 | [`campaign.py`](../src/tidelight/campaign.py)、[`story.py`](../src/tidelight/story.py)、[`data/`](../src/tidelight/data/) | 管理房间顺序、解锁、对白、交互和存档 |
| 表现 | [`view.py`](../src/tidelight/view.py)、[`campaign_view.py`](../src/tidelight/campaign_view.py)、[`passage_layout.py`](../src/tidelight/passage_layout.py)、[`passage_view.py`](../src/tidelight/passage_view.py)、[`audio.py`](../src/tidelight/audio.py) | 绘制像素画和 HUD，移动镜头，播放音效和环境声 |
| 验证和演示 | [`tests/`](../tests/)、[`tools/`](../tools/)、[`openspec/specs/`](../openspec/specs/) | 测试运动与业务规则，回放指定路线，录制视频，记录规格与验收条件 |

```mermaid
flowchart LR
    A[pygame 键盘事件] --> B[Keyboard 提取 held 和 pressed]
    R[脚本回放生成动作] --> C[Game 或 CampaignGame.step]
    B --> C
    D[ASCII 地图和 RoomSpec] --> E[World.step]
    C --> E
    E --> F[角色位置、房间状态和反馈事件]
    F --> G[View 和 Audio]
    F --> H[CampaignGame 更新进度]
    H --> I[SaveFile 写入 JSON]
```

战役包含 **28 间房**。三章主线共 12 间，另有 4 间压力训练与挑战房、3 间深潜训练房、4 间深渊试炼房、4 间隐藏房，以及独立奖励房 Overpressure。全收集共 **23 件**，包括 15 枚信号碎片和 8 件档案藏品。`--demo` 提供独立的初版单房课堂关，使用同一个 `World` 类和自己的动作配置。源码登记了 **29 条有向过场连线**，包括主线、进阶链和隐藏房的往返。

## 最适合在课堂展开的三个实现

### 1. 固定逻辑步与键盘输入

`app.main` 用 `pygame.time.Clock` 获取经过的毫秒数。`FixedStepClock.advance` 用整数累积时间，`divmod` 的商是这次要执行的步数，余数留给下一帧。每步模拟的时间间隔固定为 `1 / 60` 秒，一次渲染帧至多追赶 6 步。单帧经过的时间超过 100 ms 时，超出部分会舍弃。测试把同一条路线分别放在 30、60 和 120 Hz 的渲染时间表下，核对终点坐标、步数和死亡次数相同。源码及证据见 [`FixedStepClock` 与 `main`](../src/tidelight/app.py) 和 [`test_render_cadence_does_not_change_route_result`](../tests/test_demo.py)。

```python
elapsed_units = min(elapsed_ms * TICK_HZ, 6_000)
steps, self._remainder = divmod(self._remainder + elapsed_units, 1_000)
```

`Keyboard.snapshot()` 同时返回持续按住的 `held` 和刚按下的 `pressed`。长按移动会在多步中保留 `held`，同一次跳跃按下只交付一次 `pressed`。没有逻辑步的渲染帧里，按键仍留在缓冲中。多个物理键可以映射到同一个动作，输入层还负责处理按键重复、窗口失焦、改键和战役中的方向冲突。角色逻辑只读 `"left"`、`"jump"` 等动作名。可展示 [`Keyboard.handle`、`Keyboard.snapshot`、`advance_input`](../src/tidelight/app.py) 和 [`bindings.py`](../src/tidelight/bindings.py)。

### 2. 瓦片地图、角色移动与水流查询

房间文本有 **40 列 × 22 行**，每格 **8 px**，物理网格为 **320×176**，渲染画布为 **320×180**。`World.from_text` 用 `splitlines()` 和 `tuple` 得到地图，再用两层 `enumerate` 解析位置。`P` 是出生点、`#` 是实体墙、`%` 是可冲破的墙、`U` 是水流、`B` 是信标。加载阶段会拒绝尺寸错误、未知字符、重复或缺失的出生点和信标，以及放不下角色的出生点。可以现场打开 [`campaign-dock.txt`](../src/tidelight/data/campaign-dock.txt) 或含水流的 [`campaign-upwell.txt`](../src/tidelight/data/campaign-upwell.txt)，与游戏画面对照。解析和状态集中在 [`World.__init__`、`World.from_text`](../src/tidelight/world.py)。

- **移动。** `Player` 以 `@dataclass(slots=True)` 保存坐标、速度和角色状态。普通运动让水平速度逐步接近目标，并将重力作用到竖直速度。屏幕上 Y 轴向下，起跳的竖直速度为负。松开跳跃会截短上升速度，形成可变跳高。离地宽限和跳跃输入缓冲各为 6 个逻辑步，在平台边缘或即将落地时为输入留出时间。八向冲刺的斜向分量除以 `sqrt(2)`，与水平冲刺保持相同的 300 px/s 速度大小。可讲解 [`_move_normally`、`_begin_dash`、`_launch_takeoff`](../src/tidelight/world.py)。
- **碰撞。** `_apply_velocity` 把速度乘固定步长得到位移，先解 X 再解 Y。`_move_x` 和 `_move_y` 枚举角色该轴前缘扫过的瓦片，将目标坐标限制到最近的实心边界。`_cells` 用 `floor` 和 `ceil` 把矩形映射到格子范围，边缘恰好相贴时视为零重叠。冲刺破板、喷流弹射和向上起跳时的 1–2 px 拐角修正建立在这个查询上。可展示 [`_apply_velocity`、`_move_x`、`_move_y`、`_cells`](../src/tidelight/world.py)。
- **本次优化案例。** 旧查法把角色逐一与房间里的水流瓦片做矩形重叠判断。`in_current` 现在复用 `_cells` 来枚举 6×10 px 角色包围盒覆盖的格子，最多取 **6 格**，再用水流坐标的 `set` 做成员查询。Upwelling Well 的 60 个水流格可以用来讲清为什么查询量由房间水流总数变成角色覆盖格数。新增测试分别检查边缘恰好相贴和深入 0.25 px 的结果。见 [`World.in_current`](../src/tidelight/world.py) 和 [`test_current_requires_overlap_at_a_tile_edge`](../tests/test_world_entities.py)。

```python
cells = self._cells(player.x, player.y, player.x + player.w, player.y + player.h)
return any(cell in self._currents for cell in cells)
```

**可引用的测量。** 在本机 CPython 3.15.2 上，加载同一张 Upwelling Well 地图，用 `random.Random(181)` 在 `x ∈ [0, 314]`、`y ∈ [0, 176]` 内均匀采样 6,000 个位置。两版执行同一位置序列，计时包含循环内的位置设置与 `world.in_current` 查询。`timeit.repeat` 每轮跑 5 遍，共 5 轮，取中位数后除以 5。基线约 **33.82 ms**，整理后约 **4.44 ms**，这项查询约快 **7.6 倍**。测量范围为该房间的水流查询。另在 6 张含水流的地图上对照了 240,000 个位置，包含格子边界及其两侧的浮点邻值，查询结果全部一致。

### 3. 生成器如何重放一次通关

`tools.demo.held_frames` 把 `(持续步数, 动作字符串)` 展开为每步的 `frozenset`。单房和战役共用 `input_frames`，以集合差 `held - previous` 得到刚按下的动作。脚本每产出一帧，就通过相同的 `game.step` 入口推进状态。战役的 `follow` 可以在 `yield` 后读取刚刚发生的事件，并通过 `return events` 把它们交给 `yield from` 的外层。路线由预先编写的输入序列构成，测试可以断言到达房间、触发回声或取得藏品。见 [`held_frames`、`input_frames`](../tools/demo.py) 和 [`follow`、`replay`](../tools/campaign_demo.py)。

```python
previous: frozenset[str] = frozenset()
for held in actions:
    yield held, held - previous
    previous = held
```

例子中，第 1 步 `held = {"right"}` 会产生 `{"right"}`，第 2 步 `held = {"right", "jump"}` 只产生 `{"jump"}`，第 3 步继续按住两键则产生空集合。这段代码可以和游戏内的按住移动、短按跳跃做对应演示。

## 其他可以选用的技术和工程素材

| 主题 | 可讲的 Python 写法和实现细节 | 源码 |
| --- | --- | --- |
| 用数据定义战役 | `RoomSpec`、`ArchiveItem` 用 `frozen=True, slots=True` 表达固定元数据。`pairwise` 把进阶路线里的相邻房间变成后继和前置索引。解锁用字典查询、`all` 和集合包含判断，奖励房要求全通主线并取得至少 8 枚碎片。 | [`story.py`](../src/tidelight/story.py)、[`CampaignGame.is_unlocked`](../src/tidelight/campaign.py) |
| 状态机与反馈 | `CampaignGame.step` 按 `mode` 分发房间、过场、死亡、选关、设置和对白。`World` 提供即时事件与不可变的 `FeedbackCue`，渲染和音频各自消费，便于只运行模拟做测试。 | [`CampaignGame.step`](../src/tidelight/campaign.py)、[`World.step`](../src/tidelight/world.py)、[`CueTracker`](../src/tidelight/audio.py) |
| 进阶动作 | `_Takeoff` 记录招式、方向和截止步。Hyper 和 Wave 在斜冲触地时开启 8 步接跳窗口。Wave 起跳会恢复冲刺。信标用 `required_techniques <= used_techniques` 核对本次尝试的动作印记。 | [`_open_takeoff`、`_launch_takeoff`、`_check_room_triggers`](../src/tidelight/world.py)、[`test_pressure_expansion.py`](../tests/test_pressure_expansion.py) |
| 机关与交互 | 回充站用集合差得到新接触的格子，用字典记录各格的可复用时刻。交互目标按类别优先级查找，再用 `min(key=...)` 比较平方距离，等距时以行、列决胜。 | [`_check_relays`、`_interaction_target`、`_nearest_interaction`](../src/tidelight/world.py) |
| 连续换房 | `PassagePath.sample` 用 `pairwise` 取折线相邻点，`hypot` 求每段长度，再沿总路程做分段线性插值。`PassageView._travel` 为播放添加缓动。过场用两个独立 `World` 的画面，隐藏房返回时恢复原房间对象。 | [`passage_layout.py`](../src/tidelight/passage_layout.py)、[`passage_view.py`](../src/tidelight/passage_view.py)、[`CampaignGame._start_passage`](../src/tidelight/campaign.py) |
| 像素画与动效 | 用 `pygame.Surface`、绘图函数、`blit` 叠加背景、墙体、机关、角色和 HUD。`CampaignView` 缓存房间背景，在房间切换时构建静态墙层。窗口优先采用整数倍放大，空间不足时缩小，画面始终居中。 | [`CampaignView._prepare_room`、`_room_scene`](../src/tidelight/campaign_view.py)、[`viewport`、`main`](../src/tidelight/app.py) |
| 程序生成音效 | 用正弦波、谐波、振幅包络和延迟叠加，生成 `array('h')` 的单声道 16 位 PCM。程序在启动时准备缓冲区，mixer 可用时播放，音频设备无法启动时仍可运行。FFmpeg 用于录屏工具的编码。 | [`effect_samples`、`score_samples`、`Audio`](../src/tidelight/audio.py)、[`campaign_demo.record`](../tools/campaign_demo.py) |
| 存档与兼容 | `Progress` 对集合和字典字段使用 `default_factory`，读 JSON 时验证格式与关卡修订号。`SaveFile.write` 用独立锁文件保护读取、合并和提交，合并发现记录、保留更短的成绩，再用 `NamedTemporaryFile`、`fsync` 和 `Path.replace` 写入。重新设计过的房间会按布局修订号筛掉旧成绩，其他进度可继续读取。 | [`Progress`、`SaveFile`](../src/tidelight/campaign.py)、[`test_save_merge.py`](../tests/test_save_merge.py) |
| 打包与交付 | `pyproject.toml` 声明最低 Python 版本、依赖、命令入口和地图/字体资源。`importlib.resources` 从包内读取数据，安装后可以从其他目录打开游戏。`pytest` 负责单元与集成回归，`TemporaryDirectory` 隔离窗口演示的存档。 | [`pyproject.toml`](../pyproject.toml)、[`load_room`](../src/tidelight/campaign.py)、[`campaign_demo.exercise_window`](../tools/campaign_demo.py) |

本轮还统一了冲刺结束的冷却与回充规则，合并了房间和过场画面上重复的暂停、对白分支，并让关卡加载从同一个目录条目读取标识。可以在书面报告里把水流查询作为复杂度案例，把单房和战役复用 `input_frames` 作为代码组织案例。

## 复现命令和验收记录

在项目根目录运行。以下 `python` 指已经安装项目及测试依赖的解释器，安装方式见 [README](../README.md#启动)。

```sh
python -m tidelight --demo
python -m pytest -q
python -m tools.demo check
python -m tools.campaign_demo check
python -m tools.campaign_demo controls-window
```

| 回放范围 | 通过房间 | 碎片 | 隐藏入口 | 死亡 | 游戏逻辑步 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 初版单房 | 1 | — | — | 0 | 254 |
| 战役主线 | 12 | 9 | 0 | 0 | 2,098 |
| 加主线支线与奖励 | 15 | 12 | 2 | 0 | 2,827 |
| 完成压力课程 | 19 | 12 | 2 | 0 | 3,463 |
| 完整战役与档案 | 28 | 15 | 4 | 0 | 6,229 |

整理前后复跑得到上表同样的结果，完整回放取得 **23/23** 件藏品。游戏逻辑步是回放统计中的游戏内计数，过场、菜单和阅读停留另有各自的时间。单房的 254 步约为 4.23 秒模拟时间，适合现场讲解后快速演示。

- **自动化测试。** 本机 macOS 上，CPython 3.12.13 和 3.15.2 各通过 **153 项** pytest 测试，两套环境均通过单房和战役回放。
- **安装检查。** 在独立的 Python 3.12 环境安装包后，从项目目录之外运行 `python -m tidelight --help` 和 `tidelight --help`，加载全部地图、检查两套字体资源，并绘制单房和战役标题画面。
- **原生窗口。** macOS Cocoa 窗口通过 `controls-window`，覆盖改键冲突、取消、实际跳跃、过场中暂停、死亡重生、重新启动读取和恢复默认。验收用了临时存档。

## 以后制作报告和 PPT 时的取材顺序

1. **开场。** 用初版单房的断桥或蹬墙跳片段交代作品，接着展示一次按键从 `Keyboard` 到 `World.step` 的流向。见 [初版课堂演示](../汐の塔-演示.mp4)。
2. **实现。** 把地图字符和游戏截图并排，画出一个角色包围盒覆盖瓦片的示意图。依次展示 `divmod` 固定步、冲刺向量归一化，以及 `_cells` 加集合查询的对比。
3. **验证。** 演示 `held - previous` 如何得到按下事件，运行 `python -m tools.demo check` 或 `python -m tools.campaign_demo check`。讲书面报告时可补充边界测试、存档合并测试和水流查询测量条件。
4. **作品展示。** 用一段换房或喷流关卡收尾。需要展示镜头算法可截取横向通道和竖井，需要展示进阶状态可截取喷流、回充与破板串联。见 [连缀预览](../汐の塔-连缀预览.mp4) 和 [路线改版预览](../汐の塔-路线改版预览.mp4)。

如需现场进入战役，可以用 `python -m tidelight --save-file /path/to/class-demo-progress.json` 指定一份课堂存档。`controls-window` 会在临时目录验证改键、冲突、暂停过场、死亡和重启读取。动作回放覆盖表中所列路线，平台和输入设备的差异可按各自运行环境另做确认。
