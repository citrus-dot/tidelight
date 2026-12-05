# classroom-delivery Specification

## Purpose
为课堂提供可安装、可操作、可重放的演示交付物。讲者可以演示从出生点到信标的完整路线，并用自动化测试、实际窗口测试与视频分别核验程序行为、操作流程和画面。

## Requirements

### Requirement: 课堂运行说明
项目 SHALL 提供中文 README，列出运行依赖、安装和启动命令、操作、主线代表房间的演示顺序，以及执行回放和测试的方法。运行说明 SHALL 提供默认战役入口，并说明战役存档、关卡选择与辅助设置。

#### Scenario: 从工作区开启战役
- **WHEN** 使用者按照 README 安装依赖并运行 `python -m tidelight`
- **THEN** 可以进入战役标题界面并开始或继续战役

#### Scenario: 使用独立存档演示
- **WHEN** 使用者按照 README 运行 `python -m tidelight --save-file /path/to/progress.json`
- **THEN** 可以进入战役标题界面，并使用指定存档记录进度

### Requirement: 通关回放和自动化校验
项目 SHALL 提供从出生点到通关的固定输入回放，以及无需图形会话的自动化测试。关键移动行为 SHALL 以项目自己的设定和逻辑步顺序验收。

#### Scenario: 重复执行回放
- **WHEN** 从相同初始世界重复执行随项目交付的逐步输入回放
- **THEN** 每次都抵达通关状态，关键阶段的结束状态一致

#### Scenario: 无图形会话测试
- **WHEN** 执行 README 中的自动化测试命令
- **THEN** 可独立验证关键移动机制、初始化与重开、房间数据和回放通关

### Requirement: macOS 窗口实测
交付前 SHALL 在 macOS 的实际窗口验证游戏操作，并检查能否连续演示五分钟。

#### Scenario: 正常课堂演示流程
- **WHEN** 从真实窗口打开标题，开始游戏，切换调试叠加，重开，通关并返回标题
- **THEN** 界面和键位各自可用，演示过程无崩溃

### Requirement: 演示录屏
项目 SHALL 提供 1280×720、3–5 分钟的可播放演示录屏，包含可辨认的主线代表性房间与通关画面。

#### Scenario: 检查录屏成品
- **WHEN** 播放录屏并核验其媒体信息
- **THEN** 分辨率与时长符合要求，主线代表性动作和点亮信标均可见
