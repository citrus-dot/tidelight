# 设计：潮汐信标细节打磨

## Context

游戏继续讲述海底基站的失联信号。标题和导航采用夜间测深图的视觉语言，画面保留来自动作的位移和形变，场景把明度留给角色、落点和关键实体。

## Decisions

- 取用本地设计素材库中的三项参考。《Hierarchy》帮助按任务优先级调整强调层级，Emil Kowalski 动效笔记用于收敛快速输入下的动画时长，宋刻本样张用于推敲留白和少量批记的构图。
- 参考 Playdead 的低复杂度渲染和收敛特效的制作说明，让各章有独特的低对比远景，碰撞表面和即时反馈有清楚的轮廓。 [Playdead 的《INSIDE》制作资料](https://blog.playdead.com/articles/inside_presentations/inside_publications.html)
- 参考 Yacht Club Games 的背景信息分层和秘密路线引导方式。根据实际房型设置提示灯和油漆标线，将线索安排在可行动的落点和分岔附近。 [关卡画面与信息分层](https://www.yachtclubgames.com/blog/specter-of-torment-level-design-deep-dive-4-5/) · [收集物与路径线索](https://www.yachtclubgames.com/blog/specter-of-torment-level-design-deep-dive-3-5/)
- 保留 60 Hz 逻辑与 320×180 画布。场景变化的绘制由表现层推进，键盘和物理照常消费逻辑步。战役处理方向切换、短促的冲刺瞄准和交互边沿，初版入口继续使用原有规则。 [Celeste & Forgiveness](https://maddymakesgames.com/articles/celeste_and_forgiveness/index.html)
- 将合成音频移到窗口开启前准备，两条预留混音声道交叠章节氛围音。终端、菜单焦点和隐藏回声使用独立的短音色；静音和音频设备回退保留。

## Acceptance

检查标题、测深图、三章实景、无线电与结算构图。通过低动态和正常模式的相同输入比较游戏结果，使用真实窗口检查输入、转场、存档与可发现回声。抽查最新预览画面和声音，并通过全部旧回放、逐房可达性和自动化测试。
