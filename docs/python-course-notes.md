# 汐の塔 · Python 课程讲解笔记

《汐の塔 TideLight》是用 Python 3.12+ 和 pygame-ce 制作的原创 2D 精准平台游戏。玩家操控维修无人机 KEEL-7，在水下基站移动、冲刺、攀墙并点亮信标。课程演示关注同一条输入链路如何支撑实机、固定输入回放和可复查的测试。

## 最终汇报与演示

讲台使用[《TideLight 课程汇报 · 组 3》](TideLight_课程汇报_组3.pptx)。第 1–7 页是正文，第 8–10 页是隐藏的问答备用页。第 2 页内嵌约 15 秒实机片段。简短现场操作可展示一次移动、跳跃和冲刺，再接着讲 Python 如何更新画面。

| 页码 | 讲解重点 |
| --- | --- |
| 1–2 | 从实机首页引出目标。播放短片，指出角色怎样跳跃、穿过封板，或借水流上升 |
| 3 | 说明 Python、pygame-ce 和打包入口。用字符地图、像素画布和 JSON 存档说明数据如何组织 |
| 4 | 左侧讲模块分工，右侧按箭头走一遍主循环。指出音频随逻辑步更新，画面每帧提交一次 |
| 5 | 用 `FixedStepClock.advance` 的整数累积和 `divmod` 说明一帧如何分配 0–6 个逻辑步 |
| 6 | 并排讲地图字符、生成式表现和存档。用增加一个房间的例子解释数据与主循环的边界 |
| 7–10 | 正文在第 7 页结束，问答可按需翻开早期单房复跑、最终房中继回充慢放和起跳时机图 |

第 2 页已在 macOS PowerPoint 中点播验证。第 8、9 页的视频数据在 PPTX 包内，幻灯片仍带外部媒体引用，跨设备播放以实际点播为准。

第 8 页是早期课堂关的存档录像。现在可运行的入口是战役，自动验证使用 `python -m tools.campaign_demo check`。需要现场试玩时，将进度写到课堂专用文件。

```sh
python -m tidelight --save-file /tmp/tidelight-course-demo.json
```

在游戏标题按 Enter 开始，方向键移动，Z 跳跃，X 冲刺，C 抓墙。其余键位和安装步骤见 [README](../README.md#启动)。版式和交付检查见 [前端与 PPT 设计工作流](design-workflow.md)。

## 1. 主循环与固定步

[架构说明](architecture.md)展示入口、战役、房间、表现模型与声画的分工。讲解可以从 [`app.main`](../src/tidelight/app.py) 开始：

- `clock.tick(60)` 限制窗口循环频率并测量经过的毫秒数。实机帧间隔可能变化。
- `FixedStepClock.advance` 每累计 1,000 单位就产出一个逻辑步，余数留给下一帧。单帧时间增长最多按 100 ms 计算，因此最多追赶六步。
- 每步调用 `advance_input` 和 `Audio.tick`。前者把 `held`、`pressed` 交给 `CampaignGame.step`。游玩时由战役推进 `World.step`，在菜单、换房或对白时则更新相应的战役状态。
- 一帧最后调用一次 `View.draw`，再缩放、提交到窗口。只要初始状态和每步输入相同，渲染次数就不会改变回放路线的模拟结果。

```python
elapsed_units = min(elapsed_ms * TICK_HZ, 6_000)
steps, self._remainder = divmod(self._remainder + elapsed_units, 1_000)
```

例如，第一帧经过 8 ms，累计 480 单位，执行零步。下一帧经过 26 ms，再累积 1,560 单位，合计 2,040，执行两步并留下 40。若第一帧按了跳跃且一直按住，第二帧的第一个逻辑步会同时收到 `held` 和 `pressed`，第二步只收到 `held`。[输入与时钟测试](../tests/test_input_clock.py)覆盖这条路径、长卡顿上限及窗口缩放。

渲染端的 [`View.draw`](../src/tidelight/view.py) 构造只读的 [`CampaignViewModel`](../src/tidelight/viewmodel.py) 供绘制调用。`CampaignGame` 和 `World` 保有状态更新职责，画面只读取需要的字段，因而测试可以直接驱动模拟。

## 2. 地图、跳跃、冲刺与碰撞

[`World.from_text`](../src/tidelight/world.py) 用 `splitlines()` 和 `tuple` 得到地图，再用两层 `enumerate` 读行列。房间有 40 列 × 22 行，每格 8 px。地图验证会拒绝尺寸错误、未知字符、重复或缺失的出生点或信标，以及放不下角色的出生点。可把 [`campaign-dock.txt`](../src/tidelight/data/campaign-dock.txt) 或有水流的 [`campaign-upwell.txt`](../src/tidelight/data/campaign-upwell.txt) 与实机画面对照。

- **跳跃。** `Player` 用 `@dataclass(slots=True)` 保存坐标、速度和角色状态。屏幕 Y 轴向下，起跳速度为负。提前按跳键会暂存输入，离开平台会短暂保留起跳资格，两项窗口各为 6 个逻辑步，也就是约 0.1 秒。上升途中松键会限制上升速度，因此轻点跳得更低。可对照 PPT 第 10 页和 `World.step`、`_land`、`_move_normally`。
- **冲刺。** `_begin_dash` 用 `sqrt(2)` 归一化斜向输入。水平、竖直与斜向的初始速度大小都是 300 px/s。无方向输入时朝角色面向冲刺。冲刺、回充、进阶接跳和状态转移都可以用速度向量与计时器解释。
- **碰撞。** `_apply_velocity` 将速度乘以 `DT = 1 / 60` 得到分步位移，先解 X 再解 Y。角色的碰撞箱为 6×10 px。`_move_x`、`_move_y` 检查运动前缘扫过的瓦片，把目标位置限制到实体边界。`_cells` 用 `floor` 和 `ceil` 把像素矩形换成瓦片范围。
- **水流。** `U` 字符生成水流瓦片。`World.in_current` 检查碰撞箱与水流格是否有正面积重叠，贴着边界本身不会触发。`_move_normally` 在水流中改变竖直运动。画出一个角色框和相邻瓦片，就能说明为什么判定依据来自碰撞箱。
- **机关。** `_check_relays` 用集合差识别新接触的中继格，并记录各格的再充能时刻。PPT 第 9 页的顺序是首次冲刺、触发回充、第二次冲刺破板。`World` 把结果写入事件，画面和音频分别消费。

## 3. 生成器回放怎样复用实机逻辑

[`held_frames`](../tools/input_script.py) 把 `(持续步数, 动作字符串)` 展开为每步的 `frozenset`。[`replay`](../tools/campaign_demo.py) 用集合差计算新按下的动作，每步调用与实机相同的 `CampaignGame.step`。

```python
previous: Keys = frozenset()
for held in actions:
    game.step(held, held - previous)
    previous = held
    yield
```

三步输入依次为 `{"right"}`、`{"right", "jump"}`、`{"right", "jump"}` 时，刚按下的动作分别是 `{"right"}`、`{"jump"}` 和空集合。`follow` 在 `yield` 后读取该步产生的事件，外层用 `yield from` 收集返回值。这让路线脚本可以断言是否到达房间、触发回声和取得藏品。

## 4. 工程细节备查

| 主题 | 实现 | 源码 |
| --- | --- | --- |
| 关卡数据 | 地图配置出生点、墙、喷流和收藏品。`RoomSpec` 记录标题、章次、对白和藏品，战役负责解锁和切换房间 | [`story.py`](../src/tidelight/story.py)、[`load_room`](../src/tidelight/campaign.py) |
| 状态机 | `CampaignGame.step` 按 `mode` 分发游玩、过场、死亡、选关、设置和对白。房间交互以事件和 `FeedbackCue` 输出 | [`campaign.py`](../src/tidelight/campaign.py)、[`world.py`](../src/tidelight/world.py) |
| 连续换房 | `PassagePath.sample` 用 `pairwise` 取折线段，`hypot` 求长度，再沿累计路程做分段线性插值。暗道返回可恢复原房间对象 | [`passage_layout.py`](../src/tidelight/passage_layout.py)、[`passage_view.py`](../src/tidelight/passage_view.py) |
| 像素画与音频 | 用 `pygame.Surface` 分层绘制背景、角色和 HUD，并按视口缩放。用波形、谐波和包络生成 `array('h')` PCM，再由 mixer 播放 | [`chapter_art.py`](../src/tidelight/chapter_art.py)、[`audio.py`](../src/tidelight/audio.py)、[`viewport`](../src/tidelight/app.py) |
| 存档 | `Progress` 用 `default_factory` 为集合和字典提供实例默认值。JSON v2 校验版本及字段。写入时加锁、合并记录，用临时文件和 `Path.replace` 进行原子替换。v1 文件会存为备份并以新进度开局 | [`SaveFile`](../src/tidelight/campaign.py)、[存档测试](../tests/test_save_merge.py) |
| 打包 | `pyproject.toml` 声明版本、依赖、入口和包内资源，`importlib.resources` 从包内读取地图及字体 | [`pyproject.toml`](../pyproject.toml)、[`load_room`](../src/tidelight/campaign.py) |

战役共有 28 间房，包含 12 间主线、4 间压力课程、3 间深潜训练、4 间深渊试炼、4 间隐藏房和独立奖励房 Overpressure。档案包含 15 枚碎片和 8 件其他藏品。

## 复现与验收

使用已安装项目和测试依赖的解释器，在仓库根目录执行：

```sh
python -m pytest -q
python -m tools.campaign_demo check
python -m tools.campaign_demo controls-window
```

后两条命令分别运行固定输入回放和真实窗口验证。窗口验证使用临时存档，检查改键冲突、取消、恢复默认、重启读取、过场暂停和死亡重生。

| 回放阶段 | 完成房间 | 碎片 | 隐藏入口 | 死亡 | 游戏逻辑步 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 主线 | 12 | 9 | 0 | 0 | 2,098 |
| 主线加支线与奖励 | 15 | 12 | 2 | 0 | 2,827 |
| 完成压力课程 | 19 | 12 | 2 | 0 | 3,463 |
| 完整战役与档案 | 28 | 15 | 4 | 0 | 6,229 |

2026-12-06 复核了课程交付所用源码 `4172d0b`。macOS 上的 CPython 3.15.2 通过 150 项 pytest 测试，自动回放完成全部 28 间房，收集 23/23 件档案，零死亡。表中逻辑步为回放的游玩计数，菜单、对白和过场有各自的计时。
