# 第 8 讲：Agent Native 开发（结构化精读）

> **本讲概述**
> 本讲系统拆解 **Agent Native 开发** 的核心工程机制：从亲手搭一个 150 行 Bash-only Agent 起步，用状态机视角把长程循环、并行开发与 CI/CD 门禁串成闭环，再对照开源标杆仓库看清真实防线是怎么立起来的。
>
> - **极简循环与 Ralph Loop**：仅靠 Bash 工具就能跑出 ReAct Agent，但需由 Harness 约束自主边界；Ralph Loop 每轮以全新会话读取变化的工作区，用“工作区即状态、Agent 即迁移”的状态机模型绕开长上下文压缩降智。
> - **AI 时代更需要硬门禁 CI/CD**：Agent 是更不可信的开发者（易堆冗长文档、过度反应）；写在 `AGENTS.md` 里的软嘱托会随规模稀释，必须靠 `hook`、Lint 与自动化 CI 在每次状态迁移时硬拦截坏改动。
> - **DeepSeek Harness 源码级工程样本**：通过 `.i18n.yaml` 双侧 hash 配对契约（配合 IDE 投影隐藏冗余文件）、渐进式文档披露、字数预算与类型一致性检查，将工程规范外部化为可机械校验的仓库状态。
> - **架构底线与试错心法**：日常清理（GC）救不了腐化的底层架构，发现方向错应果断重来；避免单一模型一路 DFS 走黑，善用多模型交叉挑刺并多读高质量开源项目积累判断力。

- **资料来源**：
  - **课程主页**：[生成式软件工程（2026 秋季学期）](https://jyywiki.cn/GSE/2026/)
  - **原视频**：[Agent-native 开发（B 站回放，01:37:10）](https://www.bilibili.com/video/BV11LWw6VEHW/)
  - **官方讲义**：[Agent Native 开发](https://jyywiki.cn/GSE/2026/lect8.md)（课后修订书面稿，未展开细节见[附录](#附录课堂未展开案例与讲义增量补充)）
  - **官方课件**：[Slides（Agent Native 开发，24 页）](https://jyywiki.cn/GSE/2026/slides8.html)

---

## 章节导航

| 章节 | 核心主题 | 时间段 | 对应 PPT |
| :--- | :--- | :--- | :--- |
| [一、开场：实验二与设计空间搜索](#一开场实验二与设计空间搜索) | 额度重置跑长任务、实验二框架、DFS vs BFS、多模型互评 | `00:00:00–00:05:54` | — |
| [二、从原型开始：Intent、Spec 与并行试错](#二从原型开始intentspec-与并行试错) | 本讲承前启后、Let it fail、tmux 四窗格并行监工 | `00:05:54–00:11:15` | Slide 1–2 |
| [三、Agent Loop 与极简现场演示](#三agent-loop-与极简现场演示) | Devin 与模型自主化、Bash 工具思想实验、150 行 Python Agent 实操 | `00:11:15–00:22:00` | Slide 3 |
| [四、Ralph Loop 与状态机视角](#四ralph-loop-与状态机视角) | Ralph Wiggum Loop、工作区=状态/Agent=迁移、现场对比演示 | `00:22:00–00:40:57` | Slide 4–6 |
| [五、每次迁移都检查：重新发现 CI/CD](#五每次迁移都检查重新发现-cicd) | 开发者不可信、Hook-Based CI/CD、Lint、Agentic AI 时代含金量 | `00:40:57–01:00:05` | Slide 7–9, 12 |
| [六、Agent Native 工程实践：Codex 与自建工作流](#六agent-native-工程实践codex-与自建工作流) | OpenAI Harness engineering、Codex CI 批判、Architecture/Logbook 看板 | `01:00:05–01:06:55` | Slide 14–15, 17 |
| [七、DeepSeek Harness 源码级精读](#七deepseek-harness-源码级精读) | 双语 `.i18n.yaml` 配对契约、IDE 投影、风格与术语规范、门禁与演进史 | `01:06:55–01:28:31` | Slide 19 |
| [八、重构边界、试错门槛与尾声](#八重构边界试错门槛与尾声) | GC 的局限、Friendster 教训、token 与「斩杀线」、开源社区的意义 | `01:28:31–01:37:09` | Slide 20–21, 23–24 |
| [附录](#附录课堂未展开案例与讲义增量补充) | 课堂未讲案例（Stripe Minions、StrongDM、Webvan/Quibi 等）与讲义补充 | — | Slide 2, 10–11, 16–18, 21–22 |

---

## 一、开场：实验二与设计空间搜索

### 1.1 额度重置与日常 Agent 工作流 [00:00:00–00:02:04](https://www.bilibili.com/video/BV11LWw6VEHW/?t=0)

- **长任务耗额度技巧**：课程已推进到一半左右。老师提到当天平台宣布额度重置（`[原音存疑: TEO]`），提醒大家在离开办公室或重置前可以把非常消耗 token 的复杂任务（例如自己不知道如何证明的数学证明）设成一个 goal（长期目标），让 Agent 跑完剩余周额度。
- **个人 Agent 日常作业**：配合实验二（Lab 2）发布，老师分享了自己将日常任务迁移到个人 Agent 产品（`[原音存疑: Grog Bot]`）上的例子：
  - 每天为小朋友生成一期播客（podcast），开车时听，底层调用的是 Claude Code（`[原音存疑: Opus 5.5，原音或转写有偏差]`）；
  - 每天定时推送 **morning paper**（按自己调过的 prompt 总结论文，而非直接让 AI 裸总结）以及 GitHub Trending 项目。
- **实验二的目标**：在实验一的个人 Agent 基础上，拿一个小部分（如消化邮件、查数据库答疑）把「算力换智力」向前推进一步。

### 1.2 像博士生一样的 DFS 陷阱与多模型互评 [00:02:04–00:05:54](https://www.bilibili.com/video/BV11LWw6VEHW/?t=124)

- **问题**：Agent 虽然具备长程任务完成能力，但解决问题的直觉偏弱，很像不少博士生——想到一个有合理性的 idea 后，就一路 **DFS（深度优先搜索）** 扎下去做原型、优化、改实验，却忽略了在浅层设计空间（design space）里还有很多其他分叉，不同早期选择对最终结果影响巨大。
- **成因与平衡**：大模型强化学习的奖励集中在「完成任务」（类似巴甫洛夫的条件反射），所以容易沿着第一条看似可行的路往前冲。在有限算力下，需要综合 **BFS（广度优先搜索）** 与 **DFS**：
  - 实验二鼓励自己实现一个 Agent Loop；
  - 参考某个多 Agent 协同项目社区（`[原音存疑: Humanize]`）烧掉大量 token 后得出的经验：**最有效的多 Agent 协作方式是让不同模型（如 GPT 和 Claude）互相 review、互相挑刺**——不同模型带有不同偏见，能避免单一模型迅速陷入共识、一条路走到黑。
- **知识库扩展**：如果要做更深入的 research，除了实验一里的个人简历、奖学金申请等数据库外，还可以把研究论文、博客、GitHub 项目和书摘放进知识库。观察真实的 **Agent trajectory（执行轨迹）** 才会积累一手体感。

---

## 二、从原型开始：Intent、Spec 与并行试错

### 2.1 本讲承前启后：`Intent → Spec → Implementation` [00:05:54–00:08:46](https://www.bilibili.com/video/BV11LWw6VEHW/?t=354)

![Slide 01 · Review & Comments：Intent、Spec 与 Implementation](assets/08_Agent%20Native%20开发/slide_01.png)

- **搜索空间视角**：人类脑容量有限，从 `Intent` 到 `Spec` 再到 `Implementation` 是一对多的映射。需求和架构阶段的各种方法（访谈、checklist、与有经验的架构师讨论数据库选型——如是否采用 event sourcing 或其他持久化方案）以及建模工具（如 UML）、版本管理工具（如 `git worktree`、`jj`），本质上都是通过多轮迭代与约束收敛到更好的实现，避免一条线走到黑导致可维护性和可观测性天差地别。
- **每天花几分钟积累品位**：如果 Agent 每天推送一个 GitHub Trending 项目，花几分钟进去追问它用了什么技术栈、有什么好设计，就能逐步提升自己的技术积累与品位。

### 2.2 Let it fail：随时构建原型与并行监工 [00:08:46–00:11:15](https://www.bilibili.com/video/BV11LWw6VEHW/?t=526)

- **AI 带来的最大能力**：随时随地都能开始，不必在纸面上过度空想。在任何阶段都可以让 AI「先搓一个版本」并构建典型 use case 去评审——很多未曾想到的模块交互和架构缺陷，只有真正实现出来才会暴露。
- **并行探索**：如果需求能拆成两个相对独立的子系统，就可以开多个并行 Agent。老师分享了自己实际开发时的做法：在 `tmux` 里切 **4 个窗格**跑 4 个并行 Agent——再多自己的大脑就跟不上 AI 的输出速度了。

> **注**：Slide 02 上提到的「1901 年莱特兄弟滑翔机升力不足与自建风洞」案例未在课堂口头展开，详见[附录 A.1](#a1-莱特兄弟-1901-滑翔机原型与风洞slide-02)。

---

## 三、Agent Loop 与极简现场演示

### 3.1 从 ChatGPT 到自主 Agent [00:11:15–00:15:13](https://www.bilibili.com/video/BV11LWw6VEHW/?t=675)

![Slide 03 · Agent Loop：AI 越来越自主](assets/08_Agent%20Native%20开发/slide_03.png)

- **演化节点**：从 2023 年大家初识 ChatGPT 与模型幻觉，到最早一批 Coding Agent 代表 **Devin**，再到引入思维链的模型（如 o1、DeepSeek）。
- **ReAct 型 Agent 的行为特征**：在 RL 训练中「尽快完成任务」会获得奖励，因此模型往往在思维链里短暂自问（例如 DeepSeek 常出现「等一等 / 也许不一样」），一旦找到认为合适的路线就会继续推进；遇到过难的任务有时甚至会直接放弃停下。
- **思想实验**：理论上如果一个模型足够强（比如完全蒸馏了顶尖工程师的能力），只给它一个 **Bash 工具**（类似早期 UNIX 大师在纯 Shell 里工作），它就能做任何事情——造芯片、证明黎曼猜想。现实是模型还没万能到这个程度，因此需要外层 **Agent Loop**。

### 3.2 现场演示：150 行、只有 Bash 工具的极简 Agent [00:15:13–00:22:00](https://www.bilibili.com/video/BV11LWw6VEHW/?t=913)

- **为什么自己手搓最小版本**：老师强调在 AI 时代，任何想法都可以先自己搓一个极简核心，再和成熟产品对比——「增量」部分会让你直观体会一个软件从玩具膨胀为真实产品的过程。
- **安全插曲**：演示前老师确认没有泄露 API Key，并提醒大家在宿舍离开电脑不锁屏时，终端里的凭证很容易被他人拍照盗走。
- **核心结构（约 150 行 Python）**：
  - 定义一个合法的 JSON 工具 schema：`type: function`、`name: bash`、参数 `command`；
  - `run_bash` 执行命令时**硬编码了 timeout**——这就立刻暴露了玩具原型与真实产品的差距：当模型对本地网络环境缺乏感知（如在国内教育网访问 GitHub 的速度远慢于模型预期），硬编码超时会导致命令被杀，而真实工程需要更合理的超时/重试机制；
  - 主循环就是一个 `while` 循环：读取用户输入 → 调用 DeepSeek `chat/completions` 接口 → 若返回里没有 `tool_call` 就直接输出文本；若有 `tool_call` 且工具为 `bash`，就取出参数执行命令，把输出作为 `role: tool`（带对应 `tool_call_id`）塞回消息列表继续循环。

```python
# 课堂口述的极简 ReAct Agent 核心循环（示意）
while True:
    user_input = read_user_input()
    messages.append({"role": "user", "content": user_input})
    reply = call_chat_completions(messages, tools=[bash_tool])
    if not reply.tool_calls:
        print(reply.content)
        continue
    for tc in reply.tool_calls:
        if tc.name == "bash":
            output = run_bash(tc.args["command"])
            messages.append({
                "role": "tool",
                "tool_call_id": tc.id,
                "content": output,
            })
```

- **实操观察**：老师让这个只有 Bash 工具的白板 Agent「生成一个生成式软件工程的简介 HTML 卡片并在浏览器打开」。它不仅自己探测环境、写文件，还主动打开了两个浏览器并截图验证，然后反过来问老师是否满意。
- **引出 Harness**：这种自主行为有时并非用户想要的（用户可能希望它继续推进任务而非中途提问）。**Harness** 的作用，就是把模型可以做的事情约束在人认为合适的范围里。

---

## 四、Ralph Loop 与状态机视角

### 4.1 什么是 Ralph Wiggum Loop [00:22:00–00:27:25](https://www.bilibili.com/video/BV11LWw6VEHW/?t=1320)

![Slide 05 · Ralph Loop：同一个提示词，不断变化的世界](assets/08_Agent%20Native%20开发/slide_05.png)

- **命名由来**：Geoffrey Huntley 借用《辛普森一家》里 Ralph Wiggum 的名字——有点笨、有点可爱，但从不放弃。
- **三行骨架**：

```bash
while true; do
    cat PROMPT.md | claude -p
done
```

- **核心洞见**：*"The prompt stays the same, but the world changes."* 每轮开启全新会话，避免长上下文污染与压缩（compact）后的「降智」（即使上下文涨到 500K，长任务仍会反复触发压缩）。
- **现实模型的「舔狗」倾向**：如果上下文里加载了已有的低质量代码（AI slop），模型出于「遵循用户指令、不随意破坏现有行为」的倾向，往往会努力把这堆烂代码扶起来，而不是像人类导师痛批学生「这是零分代码，推倒重来」那样果断重构。用外层循环切小步、隔绝旧上下文污染，是当前阶段非常实用的补偿手段。
- **派生子 Agent**：老师顺带提及 Claude Code 等工具支持异步生成 sub-agent（如生成脚本在循环中调用子 Agent 并等待结果）。

### 4.2 Everything Is a State Machine [00:27:25–00:33:24](https://www.bilibili.com/video/BV11LWw6VEHW/?t=1645)

![Slide 06 · Everything Is a State Machine](assets/08_Agent%20Native%20开发/slide_06.png)

- **核心抽象**：把整个工作区（`workspace`，包含 `SPEC.md`、部分实现、测试、日志、TODO）看作**状态（State）**，把每一轮 Agent 执行看作**状态迁移（Transition）**。
- **非确定性选择与并行**：在同一个状态上，我们可以执行不同的动作——比如让 GPT 做一轮实现、让 Claude 做一次 review、让 DeepSeek 干活，或者定期派一个严格的「重构 Agent」删掉 AI slop 并重新按好架构实现。借助 `git worktree` 等工具，甚至可以让两个子任务（A 模块重构、B 模块重构）从同一状态分叉并行，再合并提交。

```mermaid
flowchart LR
    S0["State 0: 工作区<br/>(Spec / 代码 / 测试 / 日志)"] --> A["Agent 迁移<br/>(单轮全新会话)"]
    A --> G{"检查门禁<br/>(Lint / 测试 / Review)"}
    G -- "通过" --> S1["State 1: Git Commit<br/>(进入下一轮)"]
    G -- "失败" --> A
    S1 -. "分叉并行 (worktree)" .-> B1["模块 A"]
    S1 -. "分叉并行 (worktree)" .-> B2["模块 B"]
```

- **外层套循环的复利**：模型厂商不断提升单次会话能完成的任务上限，我们再在外面套一层 Loop，就「左脚踩右脚」能完成越来越长的 **long-horizon task（长程任务）**。老师直言，如果方向明确，精心调教过 Loop 和 prompt 的 Agent 在产出论文/项目方面已经能替代部分研究生的执行工作。

### 4.3 现场演示：5 行 Ralph Loop 与名片卡片对比 [00:33:24–00:40:57](https://www.bilibili.com/video/BV11LWw6VEHW/?t=2004)

- **演示设计**：老师写了一个极简 Loop 脚本，prompt 核心要求：**每轮先检查当前状态、只推进一个明确步骤、未完成时把下一步写进文件，只有确认全部完成才输出 `RALPH_DONE` 终止标记**。
  - **调研任务**：用这个 150 行 Agent + 5 行脚本去调研「什么是世界上最好的编程语言」，中间试图访问 Google 出现超时，但每轮会总结状态落盘并继续推进，最终正常输出 `RALPH_DONE` 并给出报告（结论：不存在绝对最好的语言）。
  - **名片卡片对比**（one-shot 直出 vs Ralph Loop）：
    - **One-shot 直出**：界面非常花哨（带玻璃动效、macOS 终端装饰，明显受已有上下文污染），但**邮箱和院系信息都是错的**；
    - **Ralph Loop 产出**：界面朴素很多，但**职称、邮箱和 GitHub 地址全对**。
- **经验提醒**：网上有很多现成的 prompt 和 skill，但长期磨合后最懂你的往往还是自己写的；而且每次新模型发布时，建议把旧的系统提示词和 skill 全部拿掉做一次背靠背对比——有时去掉旧拐杖，新模型表现反而更好。

---

## 五、每次迁移都检查：重新发现 CI/CD

### 5.1 开发者是不可信的 [00:40:57–00:47:25](https://www.bilibili.com/video/BV11LWw6VEHW/?t=2457)

![Slide 08 · 祝贺你，发明了 CI/CD](assets/08_Agent%20Native%20开发/slide_08.png)

- **回归第一性原理**：计算机系统基础课上的两条公理——「机器永远是对的」和「未测代码永远是错的」。开发者天生带着投机心理（「我只改了一句话/把循环从 1 改成 0，应该没事吧」「样例过了直接交 OJ」），因此**开发者是不可信的**。
- **重新发明 CI/CD**：既然不想信任任何人（包括实习生和 Agent），就把检查写进自动化脚本，并且**不要指望开发者自己去跑**，而是在每次状态迁移时自动拦下来检查。检查全部通过就自动构建、集成、甚至自动发布上线——这就是持续集成（CI）、持续交付与持续部署（CD）。
- **为什么以前学生觉得 CI/CD 难**：传统 `.github/` 下的 YAML 配置像一门复杂的 DSL，还要涉及容器环境等企业级基础设施，手写非常劝退；而在 LLM 时代，只要你自己有清晰的「何时做什么检查」的概念，具体配置完全可以让 Agent 去写。

### 5.2 Hook-Based CI/CD 与 Lint 守门员 [00:47:25–00:52:44](https://www.bilibili.com/video/BV11LWw6VEHW/?t=2845)

![Slide 09 · Hook-Based CI/CD](assets/08_Agent%20Native%20开发/slide_09.png)

- **事件挂钩子**：提交（commit）、推送（push）、发起 PR、合并到受保护分支等都是状态迁移事件。既可以在本地挂 `pre-commit` 做快速反馈，也可以在云端配置 GitHub Actions 等远程门控。
- **提示音插曲**：老师展示之前让 Agent 在需要用户输入时「叮」一声播放声音的 hook 现在已经修好生效。
- **Lint 的地位**：Lint（不运行程序、只做静态分析的代码检查，包括缩进、空格、格式等）是软件工程最基础一级的守门员——连最基本的可读性规范都做不好，就不要谈后续的软件工程。
- **免费算力羊毛**：南京大学校内平台（如 `git.nju.edu.cn`）与 GitHub Actions（每月约 2000 分钟免费额度）都提供容器算力，甚至可以在 GitHub Actions 里用 push 事件拉起云端 Claude Code。

### 5.3 为何在 Agentic AI 时代 CI 含金量更高 [00:52:44–01:00:05](https://www.bilibili.com/video/BV11LWw6VEHW/?t=3164)

![Slide 12 · CI 在 Agentic AI 时代的含金量](assets/08_Agent%20Native%20开发/slide_12.png)

- **Agent 是「更不可信的开发者」**：人类很难干出的一些事，Agent 却会毫不犹豫地做：
  - 一写就是 **20 KB 文档**，把自解释代码和调试心路历程全塞进去，导致文档与代码（如 `doc.md` 与 `impl.py`）产生隐式耦合；下一轮上下文压缩后忘了同步，项目就迅速滑向 AI slop 崩溃边缘；
  - **过度反应**，在无关紧要的细枝末节上疯狂消耗上下文（例如前端验证时不断用 Chrome DevTools 截图塞满主上下文，而非只返回简短 summary）；
  - 自信地写出**人类无法阅读的代码**。
- **硬规则胜过软嘱托**：写在 `AGENTS.md` 里的「文档禁止膨胀」会随着项目规模膨胀（如十万行级）与注意力涣散逐渐失效；但如果把规则变成 **可判定的 CI 硬检查**（例如「文档不能超过 1000 字」，超了直接 fail 不准合入主干），只要项目还需要人类共同维护，就必须用这种强约束把坏改动挡在外面。

> **注**：Slide 10–11（CI/CD 琐碎业务规则与 Spec 化清单）及 Slide 12 上的丰田 Jidoka 类比未在课堂逐条展开，详见[附录 A.2](#a2-cicd-琐碎业务规则与-spec-化slide-1011)与[A.3](#a3-丰田-jidoka自働化类比slide-12)。

---

## 六、Agent Native 工程实践：Codex 与自建工作流

### 6.1 OpenAI《Harness engineering》与「ClosedAI」吐槽 [01:00:05–01:03:53](https://www.bilibili.com/video/BV11LWw6VEHW/?t=3605)

![Slide 14 · Agent Native 开发：Harness engineering](assets/08_Agent%20Native%20开发/slide_14.png)

- **空仓库起步**：OpenAI 发布《*Harness engineering: leveraging Codex in an agent-first world*》，称从空 Git 仓库起步、人不再手写代码，但人仍须定义**环境、约束、反馈和验证机制**（例如推送前必须保证没有泄露明文或 API Key——老师顺带提到某竞品此前逆向泄露 `source.map` 正是缺少相应门控）。
- **课堂现场查看 Codex 公开 CI**：可以看到 `cargo` 格式化/lint、大文件策略、依赖检查、main 全量测试与发布打标签等三层拆分。
- **为何吐槽「ClosedAI」**：博文中写着 *"What we're still learning"*，但对最核心的内部防 slop 门控（如博客里提到过的每周定期 Agent review 等机制）几乎没有公开配置细节。老师判断，只靠公开的那点基础 lint 门禁不可能写出一个「有人感」的大型项目，OpenAI 内部一定跑着一套庞大得多的私有门控体系。

### 6.2 多 Agent 协作痛点与老师自建的 `ARCHITECTURE.md` 看板 [01:03:53–01:06:55](https://www.bilibili.com/video/BV11LWw6VEHW/?t=3833)

- **Anthropic 16-Agent 案例引出调度问题**：课堂简要提及 Anthropic 的实验——16 个 Agent 并行编译 Linux 时卡住了，大家撞上同一个 bug 重复修复、互相覆盖（*关于其用 GCC 二分缩小子集的验证技巧未在课堂展开，见[附录 A.5](#a5-anthropic-16-agent-编译-linux-的-gcc-二分验证slide-17)*）。这说明光有并行还不够，还需要编排调度（orchestration）。
- **老师自建的 Agent Native 工作流**：老师分享了自己内部项目的做法：
  - 维护一份 `ARCHITECTURE.md`，可自动生成可视化架构图；
  - 维护一个 `logbook` 记录任务（已完成 / 进行中）；
  - 通过 GitLab CI 自动把正在进行的任务推送到 **Agent Dashboard**，直接叠在架构图上显示「哪个模块有几个 Agent 在干活、估计进度百分比」。作为总架构师，只需看这张图就能掌控多位同学各自驱动的多个 Agent 的整体进展。

---

## 七、DeepSeek Harness 源码级精读

![Slide 19 · DeepSeek Harness 封面](assets/08_Agent%20Native%20开发/slide_19.png)

### 7.1 为什么说它是开源标杆：双语文档的 `.i18n.yaml` 配对契约 [01:06:55–01:14:27](https://www.bilibili.com/video/BV11LWw6VEHW/?t=4015)

- **核心矛盾**：中国开发者的 System 1（直觉快速阅读）读中文比读英文快一倍，但项目要走向世界又必须同时维护中文与英文文档——通常这会导致灾难性的文档不一致。
- **DeepSeek Harness 的解法**（「三件套 + 一个门禁」）：
  - 每篇受管文档在同目录下放三个兄弟文件：英文 `.md`、中文 `.md` 以及一个 `.i18n.yaml`；
  - `.i18n.yaml` 记录中英文两侧各自的 **hash**；两侧互为权威，**谁先改谁就是这次变更的源**，结合 Git 历史永远能判定谁新谁旧（与仓库历史 hash 相同的是旧版，新出现的 hash 是新版）；
  - 一旦不匹配，AI 只做 **patch-based（最小补丁级）翻译**——只同步改动部分，不全文重翻；
  - 由自动化门禁 `pnpm run verify:translation-parity` 强行校验一致性。
- **牺牲目录整洁换一致性，再用 IDE 投影解决体验**：三个兄弟文件并排会让目录变乱，但每个开发者可以在 VS Code 配置里按需隐藏 `.i18n.yaml` 以及自己不看的另一种语言——中文母语者只看到中文文档，英文母语者只看到英文文档，开发体验完全一致，底层却是 Agent Native 的关系结构。

```mermaid
flowchart LR
    ZH["doc.zh.md"] --- YAML[".i18n.yaml<br/>(记录双侧 hash)"]
    EN["doc.en.md"] --- YAML
    YAML --> GIT["Git 历史判定新旧<br/>(旧 hash vs 新 hash)"]
    GIT --> PATCH["Agent 仅做<br/>最小补丁翻译"]
    PATCH --> CI["pnpm run verify:<br/>translation-parity"]
```

### 7.2 「人感」规范、渐进式披露与术语表 [01:14:27–01:17:28](https://www.bilibili.com/video/BV11LWw6VEHW/?t=4467)

- **按需加载的风格样本**：`style-samples.md` 把「什么是好的人感文档」校准成可参考的规范，且不全部塞进顶层 `AGENTS.md`（否则再大的上下文也会被撑爆），而是采用**渐进式披露**——只有在写文档或翻译时才加载。
- **Terminology（术语表）**：约定中英文术语的统一译法，并可借助门禁在段落/章节级做粗粒度词频对齐检查（例如检查 `AI` 与 `人工智能` 出现次数是否在允许误差范围内），防止 Agent 在翻译中随意漂移。

### 7.3 演进历史与更多硬核门禁 [01:17:28–01:28:31](https://www.bilibili.com/video/BV11LWw6VEHW/?t=4648)

- **完整 Git 历史还原**：DeepSeek Harness 保留了从 2026 年 6 月 10 日起步的完整开发历史（课堂提到主要涉及 `turtle`、张子雅、崔天翼三位开发者，`[原音存疑: 人名转写]`）：
  - **6 月 25 日**：Terminology（术语表）先行——说明团队一开始就有极强的文档工程意识；
  - **7 月初（如 7 月 3 日）**：引入对等权威的配对契约与自动化流水线门禁（老师类比 pre-LLM 时代的 Python docstring / Javadoc / Doxygen，如今扩展到了多语言与自然语言文档）。
- **其他值得学习的 Agent Native 机制**：
  - **分层 `AGENTS.md`**（各子目录按需放置）；
  - **`verify-doc-budgets`**：硬性限制文档字数（例如根目录文档不超过约 1960 字、`architecture` 不超过约 2400 字），防止 AI slop 无限堆积；
  - **`agent-notes` 状态流转**：区分 `implemented` / `proposed` / `rejected` / `archived`，与老师自建的 `logbook` 异曲同工；
  - **代码与文档交叉验证**（如 `verify-type-equivalence`）：检查文档里粘贴的接口/代码块必须逐字与源码一致，绝不允许代码改了接口而文档没跟上；老师提到自己项目还进一步扩展了 Markdown fenced code block 的语义来自动校验；
  - **大量机械门禁与评审流程**：本地自证 → CI 门禁 → 人工评审，加上各种 `doc sync`、`static`、`coverage`、`snapshot` 检查。虽然提交前门禁多，但人主要在 `plan mode` 做监工与规划（只改 logbook 时无需触发代码 CI），大量琐碎验证全部交给机器与 Agent。

---

## 八、重构边界、试错门槛与尾声

### 8.1 垃圾回收解决不了架构腐化 [01:28:31–01:30:37](https://www.bilibili.com/video/BV11LWw6VEHW/?t=5311)

- **经验来自真实踩坑**：这些精巧的门禁很难坐在教室里当「语言律师」凭空想出来，一定源于真实开发中的失败与修正。
- **及时重构**：日常清理技术债就像垃圾回收（garbage collection），但它**无法解决底层架构已经烂掉的问题**。老师提到自己指导学生时，一旦发现整体架构失效，会要求直接另开空白版本，把旧功能按好架构一点点迁入。
- **历史失败一瞥**：课堂简要提及早期社交网络先驱 **Friendster**——吸引大量用户后架构崩溃掉队（*主库副本复制延迟与 Flickr 分片复盘细节见[附录 A.7](#a7-friendster-架构瓶颈与分片复盘slide-21)*）。

### 8.2 试错的机会、「斩杀线」与开源社区 [01:30:37–01:37:09](https://www.bilibili.com/video/BV11LWw6VEHW/?t=5437)

![Slide 23 · 推论：尝试的机会与学习能力](assets/08_Agent%20Native%20开发/slide_23.png)

- **好的想法也会 slop 化**：即使你在 `Intent` 层面有世界级的想法，如果没有经验和工程纪律，草台班子用 AI 快速堆出的往往只是一堆 slop，好想法很快就会被别人抄走。
- **社会性威胁——「斩杀线」**：不做很多次、不失败很多次，就很难建立真正的工程判断力。老师坦言：没有足够的 token，就没有同等规模的试错机会。当用人单位面对一个需要培养四五年才赶上 Agent 的新人 vs 一个手持无限 token 的 senior 时，经济账会让「斩杀线」不断上移（老师提到自己 20 美元的订阅已经非常强，本科生刚毕业很难达到同等产出）。
- **对高校与开源社区的判断**：
  - 传统高校本身也面临科研经费/KPI 导向与组织惯性问题，老师甚至开玩笑抛出「暴论」：未来像学而思那样靠重金打造样板课、资本化敏捷运营的机构反而可能颠覆传统教学形态；
  - 正因为前沿厂商往往把最核心的 harness 藏在内部不开源，**开源社区**（如 DeepSeek Harness 以及一切皆插件化的 Pi Agent 等项目）才显得尤为珍贵——老师呼吁大家多去读互联网上真正优秀的开源项目源码，从中吸收一手工程经验。

---

## 附录：课堂未展开案例与讲义增量补充

> 本附录汇总了官方 Slides 与官方讲义 `lect8.md` 中**课堂未口头展开或仅一笔带过**的案例、机制与规范说明，确保正文严格忠于课堂实录，同时为未看过原课件的读者提供自包含的完整背景。

### A.1 莱特兄弟 1901 滑翔机原型与风洞（Slide 02）

- **背景问题**：原型不仅检验「实现有没有符合 Spec」，也在检验 **Spec 本身隐含的物理或业务假设是否成立**。
- **例子**：1901 年莱特兄弟造出的滑翔机，实测升力只有预测值的 1/3。这次失败让他们没有盲目修补外形，而是自建风洞重新测量翼型的升阻力数据，最终修正了设计依据。
- **结论**：*Let it fail* 的价值在于让隐含假设变成可观察的失败信号。

### A.2 CI/CD 琐碎业务规则与 Spec 化（Slide 10–11）

- **背景问题**：CI/CD 机制本身非常简单（事件 → 执行动作），真正让人劝退的是现实业务里的大量边界规则。在 LLM 时代，Agent 能代写 YAML 配置，但**例外与失败处理规则**仍须作为需求写清楚：
  1. **两个 PR 单独都绿、合起来却坏了**：合并前必须验证与最新主干的组合；忙碌主干可引入 **merge queue**（合并队列）。
  2. **测试偶发失败（flaky test）**：需约定谁负责修、允许自动重跑几次、何时隔离。
  3. **生产紧急修复（override）**：谁有权例外放行，放行后如何留痕并补检查。
  4. **部署并发控制**：新版本先部署完、旧任务后结束时，如何防止旧产物覆盖新版本。
- **Spec 化与失败路径验收**：以课程网站为例，可把流程写成明确条款——PR 有新提交即重跑 Lint/测试并设分支保护；`main` 更新后全绿才部署本次产物，失败则保留上一版。验收时必须**故意制造一次 Lint 错误和测试失败**，确认「门真的关得住」。

### A.3 丰田 Jidoka（自働化）类比（Slide 12）

- 课件与讲义把「CI 阻止、Agent 修正」类比为丰田生产方式中的 **jidoka（自働化）**：一旦发现异常就自动停线，把质量检查内嵌进生产过程，而不是等次品流出后再返工。
- 同时补充了一条关键边界：**负责修改代码的 Agent，不能为了通过检查而单方面降低过关标准**（例如删掉失败的断言得到的绿色，与修好程序得到的绿色含义完全不同）。

### A.4 Stripe Minions：固定工序写进工作流（Slide 16）

![附录 · Slide 16 · Stripe Minions（课堂未讲 · 源自官方 Slides）](assets/08_Agent%20Native%20开发/slide_16.png)

- **背景问题**：在一个 Agent 参与的自动化开发流水线里，并不是每一步都值得调用大模型。
- **机制**：Stripe 的 **Minions Blueprint** 把工作流拆成两类节点：
  - **Agent 节点**：需要判断与创造的步骤（实现任务、修复 CI 失败）；
  - **确定性代码节点**：每次必做且做法固定的工序（运行 linter、推送分支）。
- **重试上限**：完整 CI **最多跑两轮**（本地修 lint → 推送跑 CI → 失败交 Agent 再修一次 → 第二次 CI 后交回人类审查），避免无限重试导致收益递减与算力浪费。

### A.5 Anthropic 16-Agent 编译 Linux 的 GCC 二分验证（Slide 17）

- **课堂提及**：课堂仅提到 16 个 Agent 并行编译 Linux 时撞上同一个 bug、重复修复互相覆盖。
- **课件补充的核心技巧**：团队没有盲目增加调度复杂度，而是用 **GCC 作为可信参照物**——大部分内核文件用 GCC 编译，只把**不同子集**交给新编译器；一旦失败，就把部分文件换回 GCC，逐步缩小导致失败的文件集合。这样就把「整个内核编译失败」拆成了多个互不干扰的可验证子任务。
- **边界**：仍需检查文件组合，因为有些文件各自单独过关、放在一起仍可能失败。

### A.6 StrongDM：独立场景验收与 Digital Twin Universe（Slide 18）

![附录 · Slide 18 · StrongDM（课堂未讲 · 源自官方 Slides）](assets/08_Agent%20Native%20开发/slide_18.png)

- **背景问题**：如果把测试和验收环境都交给 Agent 且标准过窄，Agent 可能会「改卷子」——用 `return true` 硬编码应付测试，或者干脆修改测试去迁就自己的错误实现。
- **两大做法**：
  - **留出式端到端 Scenarios**：把用户故事写成独立场景，常放在代码库之外作为「留出的考题」；对于含 Agent 的软件，统计多条执行轨迹中有多少比例满足用户意图，而非只看单次全绿。
  - **Digital Twin Universe（数字孪生宇宙）**：为 Slack、Okta 等外部依赖构建行为替身，先与真实服务对照修正差异，再高频重放边界与故障场景（讲义以选课系统为例：模拟「最后一个名额刚被抢走」「提交成功但响应丢失」）。

### A.7 Friendster 架构瓶颈与分片复盘（Slide 21）

- **背景**：社交网络先驱 Friendster 在用户爆发后延迟、宕机频发，最终在竞争中掉队。
- **技术复盘**（亲历工程师 Dathan Pattishall，2006）：原架构采用**单主库 + 多个完整副本**，每次写入都要在所有副本上重放，I/O 压力导致严重复制延迟——单纯增加读副本或整理局部代码无法解除瓶颈。
- **组织教训**：工程师其实提出了**按用户分片（sharding）**的方案，但受限于内部环境无法推进；这套设计后来在 **Flickr** 成功落地。说明及时重构既需要看清架构方向，也需要组织有能力真正执行变更。

### A.8 Webvan 与 Quibi：互联网时代的需求与扩张教训（Slide 22）

- **Webvan（生鲜电商，2001 年破产）**：2000 年年报披露其配送中心业务量不足设计容量的 40%，尚无一座设施实现现金流盈利。在订单密度未验证前重资产扩张，会让每一轮试错都变得极贵。
- **Quibi（精品短视频，2020 年关停）**：管理层在告别信中反思，可能是构想本身不足以支撑独立流媒体服务，或是推出时机不对。说明有技术、有内容不等于用户愿意为独立产品形态买单——在 AI 让功能生成变极便宜的今天，这一点依然成立。
- **官方讲义 `lect8.md` 增量补充**：讲义还强调了交接文档的粒度——「选课功能已完成」是含糊交接，而「普通选课已通过，两个请求竞争最后一个名额的测试失败，失败记录位于某份日志」才是可让下一轮 Agent 直接恢复判断的有效状态。
