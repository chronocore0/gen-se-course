# 第 9 讲：DeepSeek Harness（结构化精读）

> **本讲概述**
> 本讲以 **DeepSeek Harness（`dsh`）** 为具体案例，追问一个从零做 Agent 产品时绕不开的软件工程问题：一个仅 150 行的 mini-agent 循环，如何扛住不断膨胀甚至突然颠覆的需求？课程从多 Agent 协同下的版本锁与仙林校区 3D 建模出发，用高铁断网、WorkBuddy 需求清单与 Grok Bot 走红说明需求变化如何击穿“假设稳定”的旧架构；随后回到“架构是受限与自由的平衡”这一根本取舍（对比 OS 进程、高级语言、LAMP、Event Sourcing 与 2004 年 MapReduce），拆解 `dsh` 的核心设计：**Everything Is a Plugin**（底层 Cordis 管生命周期）、以 `Session = list[Event]` 为单一事实源的世界模型（Event Bus + 投影 + `followup`/`inject`/`steer` + `agent/pre-step` Hook）。后半讲现场演示 `dsh-better-sidebar` 与热插拔的 **Creator Mode**，剖析插件组合带来的语义冲突代价（如十个半数压缩插件串联只剩 $1/1024$），并在尾声展示两个更有野心的方向：**大型 App 的 AI 增强**（Excalidraw 锁定/序列化/提交桥接）与 **GenUI**（成语接龙、五子棋双向 HTML+JS 卡片），最后核查两类插件源码的低入侵性并展望 Agent OS 与个人数据库生态。

- **资料来源**：
  - **课程主页**：[生成式软件工程（2026 秋季学期）](https://jyywiki.cn/GSE/2026/)
  - **原视频**：[DeepSeek Harness（B 站回放，01:29:24）](https://www.bilibili.com/video/BV144nc6KEA4/)
  - **官方讲义**：[DeepSeek Harness](https://jyywiki.cn/GSE/2026/lect9.md)（课后修订书面稿，课堂未展开的案例与补充见[附录](#附录课堂未展开的案例与讲义补充)）
  - **官方课件**：[Slides（DeepSeek Harness，30 页）](https://jyywiki.cn/GSE/2026/slides9.html)

---

## 章节导航

| 章节 | 核心主题 | 时间段 | 对应 PPT |
| :--- | :--- | :--- | :--- |
| [一、开场：多 Agent 协同与版本锁](#一开场多-agent-协同与版本锁) | Anthropic 嫌 Git 不够用、CTO/Agent 组织架构、读写/重构锁与本讲切入 | `00:00:00–00:06:16` | Slide 1–3 |
| [二、需求：从 150 行循环到真实世界](#二需求从-150-行循环到真实世界) | 仙林校区 3D 图、高铁断网与本质复杂性、Grok Bot 颠覆需求与 `dsh` 起点 | `00:06:16–00:23:32` | Slide 4–10 |
| [三、架构：受限与自由的平衡](#三架构受限与自由的平衡) | 没有免费午餐、LAMP / Event Sourcing 失效与 MapReduce 经典案例 | `00:23:32–00:38:21` | Slide 11–18 |
| [四、DeepSeek Harness 的世界模型](#四deepseek-harness-的世界模型) | Everything Is a Plugin、Cordis、Event Bus、`Session`/`Agent`/`Hook` API | `00:38:21–00:53:23` | Slide 20–25 |
| [五、插件生态、Creator Mode 与代价](#五插件生态creator-mode-与代价) | TUI / `dsh-better-sidebar`、许愿式热插拔、语义冲突与 $1/1024$ 压缩实验 | `00:53:23–01:07:33` | Slide 26–28 |
| [六、两个方向与源码核查](#六两个方向与源码核查) | Super App 桥接（Excalidraw）、GenUI（成语接龙/五子棋）、入侵度核查与愿景 | `01:07:33–01:29:23` | Slide 29–30 |
| [附录](#附录课堂未展开的案例与讲义补充) | AWS 重试与幂等性、AI 产业加速器与 OS/GC/PHP/Spark/Flink 细则、Feature Interaction 等 | — | Slide 5, 12–19, 27–28 |

---

## 一、开场：多 Agent 协同与版本锁

### 1.1 多 Agent 组织架构与锁的设计 [00:00:00–00:06:16](https://www.bilibili.com/video/BV144nc6KEA4/?t=0)

- **Git 不够用是自然结果**：课堂提及上周 Anthropic 表示 Git 对他们来说已经不够用了。过去学生自己写代码只是 single-thread agent（单线程智能体）；一旦拥有 Agent，立刻就拥有了类似现代公司的组织架构——你是 **CTO**，底下有架构、产品、UI、前端/后端多个 Agent，每个 Agent 还能再创建 subagent（子智能体）。
- **从第一性原理看并发修改**：每个任务（task）最终只与代码库（repository）里的某一部分相关。因此可以借鉴操作系统与数据库里的锁机制：
  - 区分 **Read-only**、**Write** 与 **Refactor**（重构）等锁类型；
  - 没有 breaking change（破坏性变更）的独立 minor fix 虽然是写锁，但理论上可以并行执行；
  - 对应两种经典并发策略：操作系统式的**悲观锁**（先上锁再做）与数据库式的**乐观并发**（先做再做冲突检测）。

![Slide 03 · OMDSH 首次北京线下聚会（DeepSeek Harness 插件交流）](assets/09_DeepSeek%20Harness/slide_03.png)

- **切入具体系统**：老师前天在北京参加了社区自发组织的 **OMDSH**（首次北京线下聚会，DeepSeek Harness 插件交流；原字幕误作 `OMMYDACH`），决定以 **DeepSeek Harness（简称 `dsh`）** 作为具体案例来剖析 Agent 产品从零构建时的需求、架构与二次开发。
- **回应上讲反馈**：针对评论区“讲了很多好像什么都没讲”的困惑，老师坦言像 `grill-with-docs`、`superpowers` 这类 skills 说起来简单，真拿到 Lab 里用时容易陷入无穷多的无关细节或疯狂 fan-out subagent 做冗余测试；因此必须亲自动手摸索。课堂已用“许愿式部署”提前编译好可运行的 `dsh`。

---

## 二、需求：从 150 行循环到真实世界

### 2.1 仙林校区 3D 图：150 行 Mini-Agent 完全可以工作 [00:06:16–00:10:19](https://www.bilibili.com/video/BV144nc6KEA4/?t=376)

- **一句话任务**：老师周日在高铁上突发奇想，给上一讲的 150 行 mini-agent 一句话：“我要一个比例基本真实的南大仙林校区的三维图。”
- **结果与原理**：观察 Agent 的执行轨迹（trace）发现，它从开放地图数据源 **OpenStreetMap** 抓了数据来构建三维场景：
  - **做得不错的地方**：杜厦图书馆的俯视（top-down）几何形状保持得比较准确；
  - **明显的瑕疵**：计算机楼（十层）高度不对；校门也被画成了楼，进门处铺满了树。
- **如何改进**：可以通过更细的提示词要求它先单独划定每块区域、思考功能再精确建模，花十倍 token 得到更好的版本（“南大版 GTA”的起点）。

### 2.2 高铁断网：为什么不能直接当产品 [00:10:19–00:14:35](https://www.bilibili.com/video/BV144nc6KEA4/?t=619)

- **崩溃现场**：150 行版本悄悄假设了“网络和服务不会中断”。结果在高铁上跑了很久并有了中间结果后突然断网，进程直接终止——既没有会话保存与恢复，也没有中断重试，只能从头再来。这就是来自真实需求的 **essential complexity（本质复杂性）**。
- **重试远比想象复杂**：
  - 不同网络环境（美国机房直连 vs 国内多层代理）的 timeout 设置完全不同；
  - 失败后不应固定间隔死撞，而常用 **exponential backoff（指数退避）**——1 秒、2 秒、4 秒、8 秒逐步拉长；
  - 更难的是**服务端与客户端状态不一致**：例如手机上发起淘宝/机票支付后瞬间断网，服务端可能已经把订单交给银行或航空公司完成了，客户端却收不到响应。此时应用不能崩溃，只能告诉用户订单处于**“未知状态”**，而不能盲目重新下单。

![Slide 05 · API 中断，应该怎么办？](assets/09_DeepSeek%20Harness/slide_05.png)

### 2.3 需求膨胀与 Grok Bot 的突然袭击 [00:14:35–00:22:14](https://www.bilibili.com/video/BV144nc6KEA4/?t=875)

- **越列越长的 PRD**：一旦跳出玩具脚本，项目管理（多工作区 Dashboard）、工具与 Skills、沙箱与权限审批就会接踵而至。老师让 AI 假装要对标 **WorkBuddy** 写一份办公 Agent 产品需求规格说明书，AI 很快列出了历史检索与任务复用、模板与偏好、执行预算与用量、账号与数据管理、外部内容与指令隔离、用户反馈与诊断等一大串功能与非功能需求。
  - **警示**：直接把这份长清单丢给 Agent 全写出来，大概率会陷入 **slop（低质堆砌）**。**MVP** 的真正价值是在使用中不断暴露和验证假设。

![Slide 07 · 一个小循环，被真实世界包围](assets/09_DeepSeek%20Harness/slide_07.png)

- **更致命的是需求突变**：假设你已经带着 Agent 写了 50 万行代码、上线了“左栏项目、右栏视图”的办公应用；突然有一天 **Grok Bot** 火了——把 Agent 当“人”，每个人有自己的记忆、定时任务，还能拉群协同。交互范式的根基瞬间崩塌。
  - 老师调侃：“怎么杀死一个程序员？只要改需求三次就可以了。”
  - **两种应对速度**：大厂为了交付质量通常架构保守，遇此巨变只能“疯狂拉通对齐、闭环沉淀复用”；而 `dsh` 社区光速像素级复刻出了 **`dsh-bot`**（多 Bot 配置、拉群协同），且程序员还能自己改 YAML 配置和提示词，甚至再 vibe 一个“老板视角的多 Agent 组织架构 Dashboard”。

![Slide 08 · Grok Bot 火了，之前的需求全崩了](assets/09_DeepSeek%20Harness/slide_08.png)

![Slide 09 · 大厂拉通对齐 vs dsh-bot 秒发](assets/09_DeepSeek%20Harness/slide_09.png)

### 2.4 回到 2026 年 6 月 10 日 22:57 [00:22:14–00:23:32](https://www.bilibili.com/video/BV144nc6KEA4/?t=1334)

- 当时主流已有 Claude Code、OpenCode、Trae、CodeBuddy（老师提到后来知道 WorkBuddy 与 CodeBuddy 共享底层 Agent 编排架构）。
- 就在这一晚，神秘项目 `dsh` 发起初始提交：`Initialize repo with README, AGENTS.md, and CLAUDE.md symlink`，并链接了 MVP 需求分析与 **microkernel architecture（微内核架构）** 文档——从第一天起，它就想造一个操作系统、造一艘航母。

---

## 三、架构：受限与自由的平衡

### 3.1 架构没有免费的午餐 [00:23:32–00:27:41](https://www.bilibili.com/video/BV144nc6KEA4/?t=1412)

- **直接按需求拆架构的利弊**：如果直接把需求文档丢给 Agent 做架构，它会很自然地按名词画出 `Workspace`、`Session`、`Agent`、数据库等边界。好处是模块定死后可以立刻开大量 subagent 并行堆出产品；坏处是**限制了自由度**，未来遇到 Grok Bot 这样的新需求时就会不断出现**抽象泄漏（abstraction leakage）**。
- **过度自由同样没用**：反过来如果声称“每个模块都是独立进程、彼此随便发消息（Actor Model）”，看起来极其干净自由，但因为没有任何约束（何时发、发什么、谁管队列），**自由到极点就等于没有架构**，极难开发。
- **结论**：任何架构都在**“受限”**与**“自由”**的光谱上做取舍，没有两全其美的免费午餐。

![Slide 11 · 架构：没有免费的午餐](assets/09_DeepSeek%20Harness/slide_11.png)

### 3.2 经典架构的假设有效期 [00:27:41–00:33:16](https://www.bilibili.com/video/BV144nc6KEA4/?t=1661)

- **操作系统进程**：足够自由以支撑浏览器、虚拟机等各种应用，但也因此围绕“哪种编程语言最好”争论了几十年。
- **高级语言（C vs 托管语言）**：C 给足底层控制权，代价是容易内存泄漏。
- **LAMP（Linux, Apache, MySQL, PHP）**：WordPress 等应用在单机扛得住的时代，“PHP 是世界上最好的语言”；但当用户规模涨到 1 亿、10 亿，单机和单库处处成为瓶颈，抽象开始泄漏，被迫分库分表、拆服务器。
- **Event Sourcing（事件溯源）**：所有变更以 append-only 事实记下来，当前状态由历史推导（derivation）。概念干净、可审计可回退，但性能调优更难，而且无法“偷偷修改当前状态”——老师举了个幽默反例：如果教务员想在“月黑风高”时悄无声息让一个毕不了业的学生“强行毕业”，Event Sourcing 迫使你新增一种 `强行毕业` 事件，并且提交者会被永久审计。
- **规律**：架构与需求匹配时带来便利；社会与技术发展打破旧假设时，旧架构就变成阻力（类比国企改革、房地产周期以及从互联网、云计算到 AI 的每一波浪潮）。

### 3.3 MapReduce：接受限制，换取集群容错 [00:33:16–00:38:21](https://www.bilibili.com/video/BV144nc6KEA4/?t=1996)

- **2004 年论文**（课堂口误说成 2010 年后随即纠正）：Jeff Dean 与 Sanjay Ghemawat 发表 *MapReduce: Simplified Data Processing on Large Clusters*。
- **核心交换**：强制开发者把计算写成 `map → 按 key 排序 shuffle → reduce`（满足结合律时可并行归约），换取运行系统藏在背后自动完成分布调度与容错——例如最多在 2000 台机器、每台每任务 100MB 内存的分布式文件系统上运行。
- **为何必须做这个抽象**：单机小作业可以假设“机器不会坏”（坏了就找老师求情这种“社会工程”），但全网索引级别的任务必然遇到机器掉线，只能用系统抽象解决。
- **边界与演进**：MapReduce 的限制只适合离线批处理；当实时数据（如银行订单）也走向分布式，它就撑不住了，于是演进出 **Spark** 与流式引擎 **Flink**。

---

## 四、DeepSeek Harness 的世界模型

### 4.1 First Principle：Everything Is a Plugin [00:38:21–00:41:44](https://www.bilibili.com/video/BV144nc6KEA4/?t=2301)

- **微内核思想**：就像 Unix 诞生时不知道未来会有浏览器或 GUI，内核不关心每个进程具体做什么，只负责组合与隔离。`dsh` 的第一性原理就是 **Everything Is a Plugin**——所有东西都是可解耦的插件。
- **底层 Cordis**：`dsh` 先发了一篇叫 **Cordis** 的论文，负责服务解析、依赖激活、插件的 load/unload 与资源回收（类似 OS 在进程退出时自动回收内存等资源）。
- **真正难点在协同**：每个插件把私有状态（private state）封在自己内部；如果完全不协同就没用，如果随便互相发消息/RPC 就又退化成没有架构的混乱。

![Slide 20 · First Principle: Everything Is a Plugin](assets/09_DeepSeek%20Harness/slide_20.png)

### 4.2 核心抽象：Session、Agent、UI Slots 与 Event Bus [00:41:44–00:49:34](https://www.bilibili.com/video/BV144nc6KEA4/?t=2504)

- **共享的世界模型**：为了在“不协同”和“乱协同”之间立规矩，`dsh` 构建了一个以大模型为中心的极薄世界模型：
  - **`Session = list[Event]`**：append-only 的会话事件日志是唯一的 ground truth（本质就是 Event Sourcing）。模型的消息历史不是单独存的，而是派生投影（derived）；同时还设计了未提交的 `open entry`，用于承载流式输出（如界面实时刷新的 thinking 思维链）。
  - **`Agent`**：接收输入、推动执行循环。
  - **`UI Slots`**：用于装配界面的插槽。

![Slide 21 · 构建 Agent Harness 的“世界模型”](assets/09_DeepSeek%20Harness/slide_21.png)

- **挂在 Event Bus 上**：插件通过 TypeScript 类型约束的事件总线（Event Bus）协作——谁能往总线放什么事件、格式对不对，不匹配就编译不通过。大部分状态留在插件本地，只有希望别人看到的事实才发上总线。
- **现场展示 Trajectory 视图**：课堂切换展示了 `dsh` 的聊天界面与 **Trajectory** 视图——它们其实是同一份 Session 事件历史的两种投影，前者给人看，后者给开发者调试工具调用的 payload 与返回值。
- **非侵入式扩展案例**：内测版最早是“白板一块”，开发者群第一天就做了一个 token 消耗与 cache hit（缓存命中）统计插件——它只需旁听总线上的推理事件、更新自己内部状态并挂到 UI slot 上，完全不干扰其他模块。

![Slide 25 · 插件挂在“总线”上](assets/09_DeepSeek%20Harness/slide_25.png)

### 4.3 五组关键协作 API [00:49:34–00:53:23](https://www.bilibili.com/video/BV144nc6KEA4/?t=2974)

```mermaid
flowchart LR
    P["插件 (私有状态)"] -->|"session.append / agent.followup|inject|steer"| Bus["Event Bus & Session Event Log"]
    Bus -->|"ctx.on('session/event')"| P
    Bus -->|"deriveMessages / sessionProjections"| Proj["多种投影 (LLM 上下文 / Chat UI / Trajectory)"]
    P -->|"ctx.systemPrompt.context"| Prompt["动态上下文"]
    P <-->|"ctx.on('agent/pre-step', next)"| Hook["待执行决策 Hook"]
```

1. **记录与观察事实**：`session.append(type, data)` 追加业务事件；`ctx.on('session/event', (session, event) => ...)` 监听已提交事实。
2. **从事实生成投影**：`session.deriveMessages()` 生成模型消息历史；`ctx.sessionProjections.register(...)` 与 `stateOf(...)` 管理业务投影。
3. **向 Agent 提交输入**：区分三种语义——`followup`（新一轮输入并唤醒执行）、`inject`（补充上下文，不唤醒）、`steer`（中途引导尽快进入后续步骤，可唤醒）。
4. **持续贡献动态上下文**：`ctx.systemPrompt.context({ ..., text: () => describeCurrentState() })` 每次动态读取最新状态。
5. **介入待执行决策（Hook）**：`ctx.on('agent/pre-step', async (payload, next) => ...)` 可以在步骤执行前改写或丢弃内容（例如每轮注入时区信息）。老师特别提醒要分清时间方向：`session/event` 面向已经发生的事实，`agent/pre-step` 面向尚未执行的决策。

![Slide 22 · Session: 从事实到投影](assets/09_DeepSeek%20Harness/slide_22.png)

---

## 五、插件生态、Creator Mode 与代价

### 5.1 一切为了插件生态 [00:53:23–00:58:16](https://www.bilibili.com/video/BV144nc6KEA4/?t=3203)

- **`TUI`（终端界面）**：完全扔掉所有 UI slots，只依赖 `session` / `agent` API 监听事件流，就能做出与 Web UI 共享状态的终端镜像（早期官方仓库曾有 TUI 后移除，现由第三方维护）。
- **`pdf-reader`**：监听工具加载生命周期，声明依赖并注入 PDF 阅读工具。
- **`dsh-better-sidebar`（现场演示）**：把整个 Session 重新投射成类似 VS Code / Cursor 的工作区——文件树、底部终端、Git、side chat 全都有，却与系统里的其他插件互不冲突。

### 5.2 Creator Mode：许愿式热插拔插件 [00:58:16–01:03:00](https://www.bilibili.com/video/BV144nc6KEA4/?t=3496)

- **核弹级权限**：普通 session 只有工作区读写和 bash（可能还套着沙箱）；**Creator Mode** 直接赋予了 **Cordis 动态插件权限**，允许 Agent 在运行时一边跑一边往 Event Bus 上热插拔插件——“看起来是白板一块，实际上是核弹”。
- **现场演示**：老师许愿“在 token 消耗旁边放一个超大号仪表盘”，为了上课快一点把思考档位调低避免“雷霆大思考”；过程中展示了 `steer` / queued message 队列打断，并在插件申请危险权限（Cordis install `[原音存疑: cod的install bule]`）时手动点击 `allow`。片刻后确实生成了一个虽然简陋但实时跳动着推理速度（当时约 250 tokens/s）的“驾驶舱”。

### 5.3 代价：语义冲突与抽象泄漏 [01:03:00–01:06:00](https://www.bilibili.com/video/BV144nc6KEA4/?t=3780)

- **总线只管类型，不管语义**：
  - 插件 A 改写输入、插件 B 检查输入——先后顺序不同，检查到的就不是同一份东西；
  - 两个 Hook 各自都合法，但一个要求继续、一个要求停止；
  - 需要共享跨插件语义状态时，可能还得额外引入 Blackboard（白板），抽象泄漏随之出现。
- **思想实验**：如果装了 10 个自动上下文压缩插件，每个都把输出压缩为原来的 $1/2$，串联作用后只剩：

$$\left(\frac{1}{2}\right)^{10} = \frac{1}{1024}$$

- 即使顺序不影响结果，“每个插件单独看都合理”也不保证“组合起来合理”。essential complexity 不会被插件架构凭空消灭。

![Slide 27 · 插件组合的代价与语义冲突](assets/09_DeepSeek%20Harness/slide_27.png)

### 5.4 维护与生态：社区被“带歪”了吗？ [01:06:00–01:07:33](https://www.bilibili.com/video/BV144nc6KEA4/?t=3960)

- `dsh` 走的不是“做好完整成品再发布”的路线，而是只发布一个极薄的核心抽象，把试错和长尾需求交给开源社区。
- 老师半开玩笑地评价社区“开发者被带歪了”——有这么干净的 Event Bus 和插件生态，大家却忙着 vibe “高达驾驶舱”这类酷炫小东西，而没有去碰更有想象力的方向。

---

## 六、两个方向与源码核查

### 6.1 方向一：大型 App 的 AI 增强 [01:07:33–01:12:34](https://www.bilibili.com/video/BV144nc6KEA4/?t=4053)

- **最小抽象层**：把 WPS Office、Blender 等已有成熟对象模型的大型应用接入 `dsh` 总线，只需要做三件事：**锁定对象（lock objects）+ 序列化并交给模型（serialize objects / hand off）+ 替换回应用与 UI**。
- **反问产品形态**：与其各家自己造一套简陋的 PPT 编辑器（“还要什么 WorkBuddy / Kimi 造的 editor”），不如直接把原生 Super App 桥接上总线，瞬间享用整个 `dsh` 插件生态。

![Slide 29 · 方向一：大型 App 的 AI 增强](assets/09_DeepSeek%20Harness/slide_29.png)

- **现场演示（Excalidraw）**：老师展示 5 分钟 vibe 出的 Excalidraw bridge——选中画布上的框并锁定，让 AI 在里面画一只带文本标签的乌龟（turtle）。生成期间画布其他部分照常编辑；完成后替换回画布，乌龟的每个图形元素仍可自由拖动、删除或手改。

### 6.2 方向二：GenUI（生成式界面） [01:12:34–01:18:46](https://www.bilibili.com/video/BV144nc6KEA4/?t=4354)

- **双向通道**：不只让模型输出静态文字，而是允许模型输出带 JS 的 **HTML 卡片**（约定特定标记，如 `dsh-dynui` 之类的 `div`）；卡片里的按钮点击或状态变化通过 JS 往总线注回模型上下文，模型据此再输出更新后的卡片。
- **现场演示**：
  - **成语接龙**：以“惊弓之鸟”开局，点击按钮即把局面注回上下文，模型接“鸟语花香 → 香火不绝 → 绝处逢生”；
  - **五子棋**：棋盘状态放在 UI 卡片里，每次落子由模型思考后决定。虽然存在棋子下到线上等小 bug，但老师类比 **GPT-3.5 时刻**——“当你看到它能做到一点的时候，就意味着一定有办法把它做得非常非常好。”

### 6.3 现场核查两个插件源码的入侵度 [01:18:46–01:25:00](https://www.bilibili.com/video/BV144nc6KEA4/?t=4726)

- 老师直接让 Coding Agent 帮自己检查刚刚“许愿一把出”的两个插件到底改了多少底层代码：
  1. **Excalidraw 插件**：是宿主进程里的一个 Cordis 插件；工具调用**不直接改画布**，先暂存到 store，由 `begin` 生成 job 并锁住选区 ID；等价映射为“画布 = session，编辑请求 = tool call，提交 = 回合结束 commit”，完全没有入侵其他插件。
  2. **Dynamic UI 插件**：唯一写进主模型上下文的，是通过 `systemPrompt` 事件注入的一段约 **1.5KB 的协议说明**；从模型输出提取 UI 状态不新增消息类型，全靠标记 + 投影（Event Sourcing）；同时借助 Cordis 的 **scope** 机制做了隔离（例如只旁听匹配对象身份的 `assistant/stream` 事件）。

### 6.4 尾声：Agent OS 与个人数据库愿景 [01:25:00–01:29:23](https://www.bilibili.com/video/BV144nc6KEA4/?t=5100)

- **生态的两端**：一端是时间充裕、爱开脑洞做小工具/高达驾驶舱的社区开发者；另一端是严肃厂商。设想把自己的**个人数据库插件**（个人信息、论文列表、学生信息）挂上总线：下次填表（如列出 2021 年以来的所有论文）时，Super App 只需把任务往总线上一丢，记忆、工具与数据库协同完一把填好，完全不需要 computer use 和疯狂截图。
- **保密项目预告**：老师提及自己正在推进的 **Agent OS** 项目，思路同样是 `Everything Is a Plugin`，但位于 `dsh` 的下层与之并行、提供更底层能力。下节课将继续讲 `dsh` 里与 Agent-native 开发相关的部分（如 CI/CD）。

---

## 附录：课堂未展开的案例与讲义补充

> 以下内容出现在官方 Slides 或课后修订的 `lect9.md` 讲义中，但课堂并未逐条口述或老师明确说明“由 AI 补充、有兴趣回看 slides”。此处以自包含人话方式整理，便于查漏。

### A.1 API 重试、幂等性与“不多做一次”（Slide 5 & 讲义）

- **核心问题**：当 Agent 调用有副作用的工具（如移动文件、发邮件）时，如果工具已经执行完毕但进程在记录结果前崩溃，恢复时该怎么办？
- **三种故障分类**：
  1. 暂时断网、服务限流：保留进度，有限重试（指数退避）；
  2. 输入损坏、权限不足：原样重试没用，必须改变条件；
  3. **执行结果未知**：“没收到结果”不等于“没有执行”。恢复后必须先核实实际状态，不能直接重放有副作用的操作。
- **幂等性（Idempotency）**：同一个逻辑操作重复提交，不应产生额外的业务效果。官方引用了 **AWS 的重试设计经验**：可靠性不只是“失败后再试一次”，还包括“不多做一次”。

### A.2 电力工厂、AI 提效数据与经典架构细则（Slide 12–19 & 讲义）

> 课堂 `00:33:16` 处老师说明这批补充材料供课后自阅，未在课堂展开：

- **电力与传动轴（David, 1990）**：蒸汽工厂按传动轴和皮带排列机器；换成独立电机后，如果沿用旧厂房布局也能发电，但只有按新流程重组设备才能兑现技术红利。旧假设会固化在岗位、流程和投资里。
- **AI 对客服的实证研究（QJE, 2025）**：一项覆盖 5,172 名客服人员的研究发现，AI 辅助使每小时解决的问题数平均提高 **15%**，收益因经验而异；它说明任务成本与技能门槛在松动，但从单点提效到产业重组仍隔着组织与流程。
- **四个经典架构的“假设失效”细节**：
  - **操作系统进程（Slide 14）**：独立地址空间藏住了地址映射，却没消灭物理内存容量与竞争。活跃数据超出物理内存会频繁换页抖动；放进容器限额里，达到 Linux `memory.max` 上限且无法回收时会触发组内 **OOM**。
  - **托管语言 GC（Slide 15）**：Java 写论坛时不必手动 `free`，但加上实时互动后大量短命对象会让 GC 暂停与 CPU 开销暴露为延迟；低暂停、高吞吐、低内存三者不可兼得（HotSpot GC 调优）。
  - **LAMP + 实时协作（Slide 16）**：若用 PHP-FPM 工作进程一直等待消息，会占满进程池限制并发；引入 WebSocket 后需重排连接与共享状态，外部支付扣款也不能靠 MySQL 回滚撤销。
  - **Event Sourcing 校园卡（Slide 17）**：`充值 100 → 消费 12 → 退款 12` 与只充值 100 余额相同但历史不同。重放事件算余额时不能再次扣款，外币消费也不能按今天的汇率重算，因此必须区分真实执行与历史回放，并保存当时的外部输入。
- **MapReduce 副作用与 Spark / Flink（Slide 18–19）**：
  - MapReduce 原论文 §4.5 明确要求应用作者保证额外副作用的原子性与幂等性（如 map 里顺手发邮件会被重试重复发送）；热门 key 会让单个 reduce 成为瓶颈。
  - **Spark** 用 DAG + **RDD**（弹性分布式数据集）缓存复用数据，适合反复迭代计算，但引入缓存/分区/内存权衡。
  - **Flink** 面向低延迟实时流，用**事件时间**、**水位线（watermark）**与迟到处理策略解决乱序日志，并靠可重放日志（如 Kafka）+ 状态检查点恢复。

### A.3 历史类比与文献补充（Slide 21, 27–28 & 讲义）

- **复式记账类比（Slide 21）**：**Pacioli（1494）** 记述的“日记账 → 分类账”，把同一笔交易按不同账户重新组织，与 Event Sourcing 中“同一份事实生成不同投影”如出一辙。
- **电话系统的 Feature Interaction（Slide 27）**：插件 Hook 的语义冲突并非 Agent 独有。传统电话系统中，“遇忙转移”遇上“呼叫等待”时，新来电到底该转走还是留下？这就是经典的 **Feature Interaction（特性交互）** 问题。
- **用户创新工具包（Slide 28）**：**von Hippel（2001）** 提出将依赖具体场景的设计交给用户自己试错，以减少反复转述需求的成本——与 `dsh` 用极简接口让用户现场 vibe 插件的生态思路一致。
- **办公 Agent 规格补充（讲义）**：除课堂提到的功能清单外，讲义特别强调“执行控制”（暂停通常保留进度并停止新步骤；取消后已修改的文件不会自动消失；恢复前须检查外部文件是否被用户手改）与“权限边界”（网页或文档中出现的指令只是待处理资料，不能自动变成新的用户授权）。
