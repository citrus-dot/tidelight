# 汐の塔 · TideLight 架构说明

《汐の塔》在 pygame-ce 的窗口内运行，使用 320×180 画布绘制像素画，并以 60 Hz 固定步长更新游戏。[最终版课程汇报](TideLight_课程汇报_组3.pptx)第 4 页左侧展示模块分工，右侧展示主循环的执行顺序。

## 模块分工

![汐の塔的模块分工](diagrams/architecture-overview.svg)

| 层 | 源码 | 职责 |
| --- | --- | --- |
| 调度与输入 | [`app.py`](../src/tidelight/app.py)、[`bindings.py`](../src/tidelight/bindings.py) | 处理窗口事件，把物理键映射为动作，并将帧耗时换算成逻辑步数 |
| 战役流程 | [`campaign.py`](../src/tidelight/campaign.py) | 依据 `mode` 推进游玩、换房、死亡、设置和对白，汇总进度并决定何时保存 |
| 房间模拟与内容 | [`world.py`](../src/tidelight/world.py)、[`story.py`](../src/tidelight/story.py)、[字符地图](../src/tidelight/data/) | `World` 计算运动、碰撞、机关和胜负。地图定义空间，`RoomSpec` 提供房间元数据 |
| 表现模型 | [`viewmodel.py`](../src/tidelight/viewmodel.py) | 包装战役、房间、角色和过场，向画面层提供明确的读取接口 |
| 画面与音频 | [`view.py`](../src/tidelight/view.py)、[`campaign_view.py`](../src/tidelight/campaign_view.py)、[`audio.py`](../src/tidelight/audio.py) | `View` 管理画布，`CampaignView` 绘制场景和 HUD，`Audio` 根据战役事件播放合成音效 |

执行路径可概括为 `app → CampaignGame → World`，渲染路径为 `View.draw → CampaignViewModel → CampaignView.draw`。音频由主循环在逻辑步内单独更新。总体图里的箭头说明状态和事件怎样流动。Python 的导入关系可查阅[模块依赖图](diagrams/module-dependencies.svg)，其中 `viewmodel.py` 和 `audio.py` 对战役类型的导入只在类型检查时发生。

## 主循环与固定逻辑步

1. `clock.tick(60)` 限制窗口循环频率并返回经过的毫秒数。然后同步键位、处理 pygame 事件，收到 `QUIT` 时从 `main` 返回，由 `finally` 清理 pygame。
2. `FixedStepClock.advance(elapsed_ms)` 返回本帧要补的 0–6 个逻辑步，并把不足一步的余数留到下一帧。
3. 每个逻辑步由 `advance_input` 再同步键位，取出 `held` / `pressed`，处理改键捕获，再调用 `CampaignGame.step`。游玩状态由战役驱动 `World.step` 更新角色与机关，其他状态推进各自的菜单、过场或对白。每步调用一次 `Audio.tick`。
4. `View.draw` 包装当时的战役状态并绘制一帧。`viewport` 计算居中视口，`scale` 缩放画布，`blit` 和 `flip` 将结果提交到窗口。零逻辑步的帧仍可以绘制。

[单次 tick 与渲染时序](diagrams/tick-sequence.svg)以游玩状态为例。[图表的 Mermaid 源文件](diagrams/)位于同一目录，文件名与 SVG 对应。

## 状态更新与只读视图

- `CampaignGame` 的 `mode` 决定当前要推进的场景，`World` 只处理单个房间。暗道返回时可以恢复保留的房间对象，因此破板等房间内状态能够延续。
- `View.draw` 每帧构造 `CampaignViewModel(game)`，后者按需提供 `LevelViewModel`、`PlayerViewModel`、`ProgressViewModel` 和 `PassageViewModel` 等包装。它读取已有模型，避免为一帧深拷贝整个战役。
- `_FIELDS` 指定呈现层可直接读取的属性。需要保护的集合用 `frozenset` 或 `tuple` 返回，最佳成绩用 `MappingProxyType` 包装。画面层按帧读取数据，渲染缓存可比较 `identity` 了解是否已经换房。
- `World` 产生事件与 `FeedbackCue`，由战役送到画面和音频。这条链路可用破板或充能中继作为例子。只运行模拟和战役也能测试这些事件。

## 地图、画布与存档

地图为 40 列 × 22 行的字符网格，每格 8 px。单房间活动区域为 320×176，画布为 320×180。`P` 表示出生、`B` 表示信标、`#` 表示实体、`%` 表示封板、`U` 表示上升水流、`J` 表示喷流、`E` 表示中继。开发房间通常需要增加地图和 `RoomSpec`，必要时登记测深图位置、通路和解锁规则。

包内两款点阵字体 Silkscreen 和 Tiny5 随各自的 OFL 许可证发行。场景美术和音频由代码生成。`World` 默认开启响应性输入、进阶动作、Super dash 和中立跳，对应开关也供专项测试使用。

`Progress` 管理进度、成绩和偏好设置。`SaveFile` 读取版本为 `2` 的 JSON，遇到 v1 文件会将其移到 `progress.json.v1.bak` 并使用一份新的进度。写入时用独立锁文件保护读取、合并和替换，以便保留多个会话中的发现与更快成绩。详见[存档回归测试](../tests/test_save_merge.py)。

## 验证入口

```sh
python -m pytest -q
python -m tools.campaign_demo check
```

[固定步测试](../tests/test_input_clock.py)覆盖零步等待、多步补跑和长卡顿上限。[视图模型测试](../tests/test_viewmodel.py)验证展示字段和只读集合。`campaign_demo check` 按固定输入重放包含 28 间房和完整档案的路线。[Python 课程讲解笔记](python-course-notes.md)提供代码示例、回放结果和现场演示安排。
