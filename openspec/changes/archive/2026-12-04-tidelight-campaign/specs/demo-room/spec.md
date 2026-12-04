## MODIFIED Requirements

### Requirement: 原创单房间演示
项目 SHALL 通过 `python -m tidelight --demo` 保留原课堂海底基站房间。其 ASCII 数据为 40 列×22 行，每格 8 像素。房间 SHALL 表示出生点、碰撞表面、危险区和通关信标。主路线依次呈现冲刺越隙、蹬墙跳和攀爬。

#### Scenario: 从出生点点亮信标
- **WHEN** 玩家打开 `--demo` 并从初始出生点依次冲刺越隙、蹬墙跳和抓墙攀爬至信标
- **THEN** 游戏进入演示通关界面，并提供重玩操作

#### Scenario: 原课堂回放兼容性
- **WHEN** 执行项目随附的课堂房间固定输入回放
- **THEN** 仍以 254 个逻辑步、零失败抵达信标
