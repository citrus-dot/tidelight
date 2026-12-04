## MODIFIED Requirements

### Requirement: 课堂运行说明
项目 SHALL 提供中文 README，列出运行依赖、安装和启动命令、操作、课堂演示的三个挑战顺序，以及执行回放和测试的方法。运行说明 SHALL 分别提供默认战役和 `--demo` 课堂演示入口，并说明战役存档、关卡选择与辅助设置。

#### Scenario: 从工作区开启战役
- **WHEN** 使用者按照 README 安装依赖并运行 `python -m tidelight`
- **THEN** 可以进入战役标题界面并开始或继续战役

#### Scenario: 从工作区开启演示
- **WHEN** 使用者按照 README 运行 `python -m tidelight --demo`
- **THEN** 可以进入原课堂标题界面、读取控制提示并开始演示房间
