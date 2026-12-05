# 汐の塔 · TideLight

一座沉默了十一年的基站突然发出求救信号，发信人用的是你的声音。操控维修无人机 KEEL-7 穿过水下设施，修复信标，查清回声从哪里来。

《汐の塔》是用 Python 和 pygame-ce 制作的原创精准平台游戏。**0.7.0** 重排了基站后段和深渊试炼。战役共 **28 间房**，包括三章主线、四间隐藏房和两层进阶挑战。画面采用 320×180 像素画布，游戏模拟固定在 60 Hz。界面和对白为英文。

[观看路线改版预览](汐の塔-路线改版预览.mp4) · [连缀预览](汐の塔-连缀预览.mp4) · [设置与自定义键位](#设置与自定义键位)

## 启动

在本项目已配置的工作区运行 `.venv/bin/python -m tidelight`。在新的工作区，用 Python 3.12 或更新版本执行以下命令。

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[test]'
python -m tidelight
```

标题画面按 `Enter` 出发或继续。按 `Tab` 打开测深图，用左右键沿路线移动，上下键切换深度，`Enter` 进入选中的已解锁房间。按 `J` 查看信号档案。读对白时按 `Enter` 或互动键翻页，`Esc` 关闭。主线触发出口后，镜头会沿通道自动跟进下一间房。训练和试炼保留计时结算，按 `Enter` 后继续。`Esc` 可暂停移镜，`F3` 可使用静态切场。房间之间自动保存。

| 默认按键 | 动作 |
| --- | --- |
| 方向键 / WASD | 移动、指定冲刺方向、抓墙时攀爬 |
| Z / Space | 跳跃，按住跳得更高。靠墙时可蹬墙 |
| X | 八向冲刺。松开方向键时朝面向冲刺 |
| C / Shift | 按住抓墙，配合上下键攀爬 |
| E | 读取附近终端或进入隐蔽通道 |
| R / Esc | 重开当前房间 / 暂停或返回 |
| O | 在标题或暂停界面打开设置 |
| F1 | 切换物理调试信息 |
| F2 / F3 / F4 | 辅助冲刺与抓握 / 减少动态效果 / 静音 |

## 设置与自定义键位

在标题或暂停界面按 `O` 打开 **Settings**。用固定的上下键选中一行，按 `Enter` 切换选项或开始捕获新键。支持修改四个方向、跳跃、冲刺、抓墙、互动和重开。自定义键会取代该动作默认的键与别名，并在成功设置时保存。

如果新键已用于其他动作，设置页会显示冲突。捕获时按 `Esc` 可以取消，退出设置也用 `Esc`。选择 **Restore defaults** 可恢复默认键位与辅助、动态、声音选项。菜单用固定的方向键、`Enter` 和 `Esc` 导航。

## 战役与探索

| 区域 | 关卡重点 |
| --- | --- |
| 第一章 · The Unanswered Call | 在岸站学会跑跳、冲刺与贴墙，再从检修沟的工作岛跨到高处封板。也能绕上柜架取碎片 |
| 第二章 · Below the Pressure Line | 从喷流池和错层水井开始，接着横跨充能中继。转子房把喷流、回充、上浮和破封接成一段 |
| 第三章 · A Light for the Lost | 沿听音阵列的高桥和下层通路接近防波堤。天线井与最终信标逐步改变行进方向 |
| 进阶区 · Pressure Course | 在三间训练房练习连招，再在 Surge Lock 的折返路线上依次点亮三种动作印记 |
| 深潜训练 · Deep Drills | 在平台边缘练狼跳、靠中立跳往回攀墙，再练高弧 Super 和蓄力台 |
| 深渊试炼 · Hadal Trials | Flood Knot 有高低两路。墙反弹后还能接上层剪流门、罩檐下的低位切入或反向破封 |

- 走偏一点，留意维修顶棚和地图边缘。两条暗道各藏一枚封印核心，找到两枚才能潜入 **Abyss Crown** 和 **Hadal Engine**。沿暗道返回时会回到原入口，保留原房间的破板和进度。
- 信号碎片、遗物、备忘录与核心在拾取时写入存档。**23 件全收集**后播放像素画庆祝演出。标题或暂停界面按 `J` 打开档案，全收集后在档案里再按一次 `J` 可重播。
- 留意分岔附近的灯、标线与录音。站里有些旧设备仍会对来客作出回应。
- 主线全通且收集至少 **8 枚信号碎片**后，选区会开放 **Overpressure**。标准模式的房间成绩会记录为最佳时间，辅助模式同样能解锁进度。
- 当前版本使用 JSON v2 存档，按房间记录最佳成绩。载入 v1 时，旧文件会备份为 `progress.json.v1.bak`，游戏用新进度开局。
- macOS 的存档默认位于 `~/Library/Application Support/TideLight/progress.json`。也可以用 `python -m tidelight --save-file /path/to/progress.json` 指定单独的存档用于课堂展示或独立试玩。

## 进阶动作

通关第一章末尾的 **Blind Service** 后，按 `Tab` 打开测深图，在 **Pressure Drills** 一排选择 **Rake Lock**。依次完成三间训练房和 **Surge Lock** 后进入 **Deep Drills**。设有动作门槛的房间会在顶部显示印记，集齐后信标亮起。死亡或重开会清除本次动作印记。

| 动作 | 操作 |
| --- | --- |
| Hyper dash | 站在地板上，按住斜下方向冲刺，贴地时按跳跃。按住跳跃可以保持低平的前冲轨迹 |
| Wave dash | 离开平台后斜下冲刺，在接触落脚面前后按跳跃，反弹时恢复一次冲刺 |
| Wall bounce | 紧靠墙面向正上方冲刺，在上升期间按住跳跃，朝远离墙面的方向弹起 |
| Super dash | 在地面水平冲刺时接跳跃，走出比 Hyper 更高的长弧 |
| 狼跳 · Coyote jump | 跑过平台边缘，在短暂的离地宽限内按跳跃 |
| 中立跳 · Neutral jump | 靠墙时松开左右方向和抓墙，按跳跃，起跳后再转回同一面墙。可重复攀升，节省抓握体力 |
| 蓄力冲刺 · Charge rig | 站到蓄力台，按住冲刺键约 0.2 秒并选择方向，灯格满后松手。发射后还能接普通冲刺 |

Hyper 和 Wave 的落地接跳窗口从 6 帧放宽到 8 帧。各动作、收集品、暗门和信标有各自的声光提示。主线可以用基础动作通关，也可以带着进阶连招回来优化路线。

## 复现与验收

```sh
python -m pytest -q
python -m tools.campaign_demo check
python -m tools.campaign_demo window
python -m tools.campaign_demo controls-window
```

`check` 重放自动过门、四处隐藏入口、全收集和 28 间房的通关路线。`window` 通过真实窗口中的按键处理重放完整路线。`controls-window` 使用临时存档检查改键、冲突、取消、恢复默认、重启读取、换房途中暂停与死亡重生。安装 FFmpeg 后，用 `python -m tools.campaign_demo record --refit '路线改版预览副本.mp4'` 可重录新版代表路线。

## Python 课程汇报

[最终版 PPT（第 3 组）](docs/TideLight_课程汇报_组3.pptx)以实机片段开场，依次介绍技术栈、模块分工与主循环、60 Hz 固定步，以及字符地图和程序化表现。下载后用 PowerPoint 放映。第 2 页含演示视频，第 8–10 页是隐藏的问答备用页。

| 配套资料 | 内容 |
| --- | --- |
| [Python 课程汇报素材](docs/python-course-notes.md) | 五分钟讲解顺序、Python 实现、算法示例和复现命令 |
| [程序架构](docs/architecture.md) | MVVM 分工、模块依赖及每帧执行顺序 |
| [前端与 PPT 设计工作流](docs/design-workflow.md) | 从定稿提取布局规则并核验成品 |

## 项目文件与录屏

| 位置 | 内容 |
| --- | --- |
| [游戏代码](src/tidelight/) | 模拟、战役、界面、输入、存档和合成音频 |
| [游戏数据](src/tidelight/data/) | 原创房间和随包分发的点阵字体 |
| [测试](tests/) | 移动、存档、键位、渲染和通关回归 |
| [工具](tools/) | 固定输入回放、窗口验收和录屏脚本 |
| [OpenSpec](openspec/) | 当前规格与历次设计、任务和验收记录 |

- [路线改版预览](汐の塔-路线改版预览.mp4)展示检修沟、转子房、防波堤，以及几条深渊试炼的路线。
- [连缀预览](汐の塔-连缀预览.mp4)展示三章环境、横向与竖向移镜，以及跨章时的短对白。
- [深渊档案预览](汐の塔-深渊档案预览.mp4)展示训练、高难连招和全收集画面，含少量路线及奖励剧透。
- [进阶预览](汐の塔-进阶预览.mp4)展示 0.5.0 的破板、隐藏入口与 Surge Lock 连招。
- [界面细节预览](汐の塔-细节预览.mp4)展示点阵字体、键位设置、死亡重生和战役房间，在最终房间前结束。
- [早期战役录屏](汐の塔-战役预览.mp4)包含隐藏路线和结局。
- [初版课堂录屏](汐の塔-演示.mp4)记录早期单房版本的练习路线和通关，约 3 分 21 秒。

角色、关卡、对白、场景美术和合成音频均由本项目制作。战役随包提供两套点阵风格字库及原版许可证文本。[Silkscreen 作者库](https://github.com/googlefonts/silkscreen) · [Silkscreen 许可证](src/tidelight/data/fonts/Silkscreen-OFL.txt) · [Tiny5 作者库](https://github.com/Gissio/font_Tiny5) · [Tiny5 许可证](src/tidelight/data/fonts/Tiny5-OFL.txt)

[战役设计](openspec/changes/archive/2026-12-04-tidelight-campaign/design.md)记录三章结构。[精修设计](openspec/changes/archive/2026-12-04-tidelight-polish/design.md)记录美术、导航和交互参考。[字体、过场与键位验收](openspec/changes/archive/2026-12-04-tidelight-controls-and-transitions/tasks.md#验收记录)列出新版操作和成片检查。
