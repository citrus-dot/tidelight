# 汐の塔 · TideLight 架构说明

本文描述重构后的 TideLight 架构。项目使用 Python 3.12 + pygame-ce，采用 320×180 像素画布、60 Hz 固定步长模拟，以及 MVVM-lite 的视图分层。

## 渲染文件

- [总体分层架构 SVG](diagrams/architecture-overview.svg)
- [模块依赖方向 SVG](diagrams/module-dependencies.svg)
- [单次 tick 与渲染时序 SVG](diagrams/tick-sequence.svg)

Mermaid 源文件位于 `docs/diagrams/*.mmd`，可由 Mermaid CLI 重新生成。

## 总体分层

```mermaid
flowchart TD
    A["pygame 事件 / 窗口"] --> B["app.py<br/>Keyboard · FixedStepClock · main"]
    B --> C["campaign.py<br/>CampaignGame 状态机<br/>Progress · SaveFile"]
    D["world.py<br/>World 单房间有状态模拟"]
    C -->|"step(held, pressed)"| D
    D -->|"events · feedback · deaths · won"| C
    E["story.py<br/>RoomSpec 内容目录"] --> C
    F["data/campaign-*.txt<br/>40×22 ASCII 地图"] --> C
    C --> G["viewmodel.py<br/>只读 ViewModel"]
    G --> H["view.py / campaign_view.py<br/>画布与场景渲染"]
    H --> I["chapter_art · passage_view<br/>tide_effects · archive_art"]
    C --> J["audio.py<br/>合成音乐与音效"]
    B --> K["bindings.py<br/>键位映射与改键校验"]
    K --> C
```

## 模块依赖方向

```mermaid
flowchart LR
    APP["app.py"] --> CAMPAIGN["campaign.py"]
    CAMPAIGN --> WORLD["world.py"]
    CAMPAIGN --> STORY["story.py"]
    CAMPAIGN --> BINDINGS["bindings.py"]
    CAMPAIGN --> LAYOUT["passage_layout.py"]

    VIEW["view.py"] --> VM["viewmodel.py"]
    VIEW -. "延迟导入" .-> CVIEW["campaign_view.py"]
    CVIEW --> VM
    CVIEW --> ART["chapter_art.py"]
    CVIEW --> PVIEW["passage_view.py"]
    CVIEW --> FX["tide_effects.py"]
    CVIEW --> ARCHIVE["archive_art.py"]
    PVIEW --> LAYOUT

    AUDIO["audio.py"] --> CAMPAIGN
    APP --> AUDIO
    APP --> VIEW
```

依赖方向基本单向：

- `app → campaign → world`
- `campaign_view → viewmodel → campaign/world`
- `audio → campaign`
- `view → viewmodel + campaign_view`

`viewmodel.py` 对 `CampaignGame` / `World` 的导入仅用于类型检查；运行时通过包装对象读取状态，避免 View 直接依赖模型实现。

## 单次 tick 与渲染时序

```mermaid
sequenceDiagram
    autonumber
    participant OS as pygame
    participant Main as app.main
    participant KB as Keyboard
    participant Game as CampaignGame
    participant World as World
    participant VM as CampaignViewModel
    participant View as CampaignView
    participant Audio as Audio

    OS->>Main: 事件 + elapsed_ms
    Main->>KB: handle(event)
    Main->>Main: FixedStepClock.advance(elapsed_ms)

    loop 每个固定步
        Main->>KB: snapshot()
        KB-->>Main: held / pressed
        Main->>Game: step(held, pressed)
        Game->>World: step(held, pressed)
        World-->>Game: events / feedback / deaths / won
        Game->>Game: 更新 Progress / mode / 存档
        Main->>Audio: tick(game)
    end

    Main->>VM: CampaignViewModel(game)
    Main->>View: draw(vm)
    View-->>Main: 320 × 180 canvas
    Main->>Main: viewport 缩放 + flip
```

## 分层职责

| 层 | 代表模块 | 职责 |
| --- | --- | --- |
| Model | `world.py`、`Progress`、`RoomSpec` | 房间模拟、玩家物理、战役进度、内容数据 |
| Application / Controller | `CampaignGame` | 集中式状态机：接收输入，驱动 `World.step()`，处理过场、对白、菜单、存档 |
| ViewModel | `viewmodel.py` | 每帧生成只读表现模型，限制 View 可访问的字段 |
| View | `view.py`、`campaign_view.py`、`chapter_art.py`、`passage_view.py`、`tide_effects.py`、`archive_art.py` | 只消费 ViewModel，绘制 320×180 画面 |
| Service | `audio.py`、`bindings.py`、`SaveFile` | 音频合成与播放、键位映射、存档持久化 |

## ViewModel 约束

`viewmodel.py` 提供 `CampaignViewModel`、`LevelViewModel`、`PlayerViewModel`、`RoomViewModel`、`ProgressViewModel`、`PassageViewModel` 等只读表现模型。

- 通过 `_FIELDS` 白名单暴露字段，访问模型内部字段会抛出 `AttributeError`。
- 集合以 `frozenset` 返回，`best` 以 `MappingProxyType` 返回，避免 View 反向修改。
- 使用 `identity`（对象 id）代替暴露原始 `World` / `Passage`，供渲染缓存比较。
- `campaign_view.py`、`passage_view.py`、`tide_effects.py` 的类型注解使用 ViewModel 类型。

这不是带响应式绑定的完整 MVVM；在 pygame 立即模式渲染下，采用每帧只读 ViewModel + 拉取式渲染。

## 内容与数据组织

- 房间地图：`src/tidelight/data/campaign-<room>.txt`，固定 40 列 × 22 行字符网格。
  - `P` 出生点、`B` 信标、`#` 实体、`U/J/E` 水流/喷流/继电器、`*` 信号碎片、`L` 日志、`?` 暗门、`!` 回声、`Q` 蓄力台、`r/m/a` 收集品等。
- 房间元数据：`story.py` 中的 `ORIGINAL_ROOMS` 与 `EXPEDITION`，由 `campaign.py` 派生主线/进阶/隐藏房间、测深图坐标、解锁关系与动作门槛。
- 能力开关：`World` 的 `responsive_input / advanced_moves / super_dashes / neutral_jumps` 默认开启，测试可按需关闭。
- 字体：`data/fonts/` 随包分发 Silkscreen、Tiny5 及 OFL 许可证。

## 存档策略

- `SAVE_VERSION = 2`。
- 已移除 `best_revisions` 与 `RoomSpec.layout_revision`。
- 旧版 `progress.json` 会自动重命名为 `progress.json.v1.bak`，然后以新格式重新开始。
- `SaveFile` 保留原子替换、文件锁和跨会话合并，避免多实例丢档。

## 验证方式

```sh
python -m pytest -q
python -m tools.campaign_demo check
```

- 单元测试覆盖世界物理、战役流程、存档、改键、响应性、过场、死亡转场、音频事件、房间实体、进阶动作与路线回归。
- `campaign_demo check` 使用固定输入回放 28 间房、隐藏路线与全收集路线。
