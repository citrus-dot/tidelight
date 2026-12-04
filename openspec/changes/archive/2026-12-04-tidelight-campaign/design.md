# Design: 潮汐信标战役

## Context

原课堂路径在单个房间展示越隙冲刺、蹬墙和抓墙。战役将这套操作扩展到一座发出异常回声的海底救援站。前四间房从启动、冲刺和墙面恢复过渡到可破裂面板，中间四间房逐步引入水流与接力，最后四间房组合这些操作并追查信号来源。

## Decisions

### 关卡组织与参考

| 章节 | 主线房间 |
| --- | --- |
| The Unanswered Call | Quiet Dock → Cold Intake → Antenna Plenum → Blind Service |
| Below the Pressure Line | Exhaust Deck → Upwelling Well → Relay Grid → Turbine Crossing |
| A Light for the Lost | Blackbox Vault → Breakwater → Antenna Spire → Last Beacon |

Blind Service 和 Blackbox Vault 分别通向 Cable Annex 和 Listening Gallery。支线入口与主出口在画面上区分，终端录音提供可略读的方向线索。两条支线的通关记录决定 Last Beacon 的结局文本。完成主线且至少找回八枚碎片后，关卡选择开放 Overpressure。

- GDC 讲座的公开简介说明该场讲座涵盖平台关卡制作、区域地图组织与把叙事融入游戏空间。战役采用短房间串联操作挑战，并让玩家在可选终端发现线索。 [GDC Vault 讲座简介](https://gdcvault.com/play/1024307/Level-Design-Workshop-Designing-Celeste)
- Maddy Thorson 的文章以离地宽限和跳跃缓冲解释如何扩大有效输入窗口。这里沿用项目已有的两种输入容错，在新房间验收时检查边缘起跳和落地后的接招空间。 [Celeste & Forgiveness](https://maddymakesgames.com/articles/celeste_and_forgiveness/index.html)
- Dustforce 的官方介绍包含从探索关到高难挑战的梯度，也列出成绩和回放。这里据此将完成挑战与追求更快时间设为两层目标。 [Hitbox Team 的 Dustforce 介绍](https://dustforce.com/about)
- Yacht Club Games 描述了用宽裕的跳距和一致的路径提示降低误读。这里为主线落点留出空间，让隐藏入口可以通过不同走向和线索被发现。 [Specter of Torment Level Design Deep Dive](https://www.yachtclubgames.com/blog/specter-of-torment-level-design-deep-dive-5-of-5/)

### 模拟、场景与进度

- `world.py` 保持单房间、固定步、无图形依赖。40 列×22 行的 ASCII 数据区分实体。房间向外报告移动、死亡、收集、终端、支线与通关事件。碰撞过程在各轴上结算喷流和可破裂面板，危险碰撞优先进入重生。
- `campaign.py` 将 `story.py` 中的房间顺序、提示与对白用在默认游戏流程。房间通关、章节对白、信号档案、暂停、关卡选择和结局各自管理输入。不同房间分别建立模拟；转换时消费菜单输入，避免同一次按键触发房间动作。
- 进度写入本地 JSON，记录已解锁房间、经过的剧情、收集状态、最好时间和设置。重新进入房间时从该房间出生点开始。R 清理当前尝试与临时实体，应用已存的收集状态。历史最佳时间只接受从未启用辅助的尝试。
- 保存时重新读取最新磁盘进度，合并已解锁的内容与该会话改动的设置，再在目标目录通过临时文件替换。读取失败时用会话进度启动，并保留原文件供恢复。自动化和窗口验收使用隔离存档。
- `app.py` 继续以 60 Hz 固定步推进，`view.py` 保持 320×180 画布。章节配色和房间提示进入战役视图。`audio.py` 由章节和动作事件驱动合成配乐及提示音，音频设备不可用时游戏仍可运行。`--demo` 走原课堂入口并保留该入口的固定回放。

## Acceptance

用固定输入从默认标题完成十二房，独立验证两个隐藏房和 Overpressure 的可达性，再核验普通与隐藏结局、碎片门槛、回档、开关及成绩规则。用短时真实 macOS 窗口检查地图、对白、过关与配色，检查实际或受控混音器中的合成声音、静音和设备不可用路径。复跑单房间课堂回放与已有物理测试。
