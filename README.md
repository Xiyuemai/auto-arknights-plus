# Auto Arknights Plus

用一句话让 Codex 配合 [MAA](https://maa.plus/) 处理《明日方舟》活动。复刻先试旧代理，失误再按练度换作业。新活动从已解锁的关卡开始，按任务清单推进。

**Windows · 简中官服 / B 服 · 非官方 Agent Skill，现已支持codex与dsh。**

[下载 ZIP](https://github.com/Xiyuemai/auto-arknights-plus/archive/refs/heads/main.zip) · [安装](#安装) · [使用示例](#使用示例) · [首次配置](skills/auto-arknights-plus/references/setup.md) · [执行与恢复](skills/auto-arknights-plus/references/operations.md)

> **先确认 MAA 已能通过 ADB 连接你的模拟器，并正常执行任务。** 请用你平时玩游戏的配置试一次。安装 Skill 不会启动战斗，也不会替你登录游戏。

## 使用示例

在 Codex 对话框里输入以下任意一句，按需替换活动名或关卡号。

| 想做什么 | 可以这样说 |
| --- | --- |
| 先试用 | `$auto-arknights-plus 检查本机 MAA 配置，只报告检查结果，不操作游戏。` |
| 找作业 | `$auto-arknights-plus 帮我找 UR-EX-8 突袭的三份作业，列出我缺的干员和需要核实的技能，先别打。` |
| 打复刻 | `$auto-arknights-plus 按本期复刻任务清单打通关项。代理失误就换作业，这次不用药，最后领奖。` |
| 开荒新活动 | `$auto-arknights-plus 从第一关开始，保留剧情，先试一关，打完告诉我结果。` |
| 隔天续打 | `$auto-arknights-plus 继续上次的活动，重新检查连接和任务页，只打剩下的关卡。` |

例如，复刻任务要求三星，旧代理只打出了二星。这一关会进入找作业的队列。如果任务只要求通关，二星已经满足条件，就不再消耗理智重打。普通和突袭分别核对。

## 安装

1. 准备本机 Codex、PowerShell 和 Python 3.10 或更高版本。用 `python --version` 检查版本。控制 MAA 窗口需要桌面工具。有 ADB 和读图工具时可运行旧代理，若本机 MAA 包含 Python 接口还可直接执行单关作业。
2. [下载仓库](https://github.com/Xiyuemai/auto-arknights-plus/archive/refs/heads/main.zip)并解压。打开能看到 `README.md`、`skills` 和 `tests` 的那层文件夹。建议先查看 [Skill 指令](skills/auto-arknights-plus/SKILL.md)和[脚本](skills/auto-arknights-plus/scripts)。
3. 在该文件夹打开 PowerShell，复制并执行下面的代码。它只复制 Skill 到[当前用户的技能目录](https://developers.openai.com/codex/skills/)，遇到同名目录会停止。

```powershell
& {
    $ErrorActionPreference = 'Stop'
    $source = Join-Path (Get-Location) 'skills\auto-arknights-plus'
    $target = Join-Path $HOME '.agents\skills\auto-arknights-plus'
    if (!(Test-Path -LiteralPath (Join-Path $source 'SKILL.md'))) { throw '请先进入解压后的仓库根目录' }
    if (Test-Path -LiteralPath $target) { throw '已有同名 Skill，请先对比版本' }
    New-Item -ItemType Directory -Path (Split-Path $target) -Force | Out-Null
    Copy-Item -LiteralPath $source -Destination $target -Recurse
    Test-Path -LiteralPath (Join-Path $target 'SKILL.md')
}
```

看到 `True` 后打开 Codex 新会话，输入上面的「先试用」示例。如果找不到 Skill，重启 Codex 后再试。更新时先备份旧版到技能目录之外，再复制新版。偏好独立保存在本机。

## 用其他 AI 助手

把完整的 [auto-arknights-plus](skills/auto-arknights-plus) 文件夹放入对应的本机技能目录，确保目录下直接包含 `SKILL.md`。标有 `$` 的示例使用 Codex 语法，其他客户端按各自方式调用。

| 本机客户端 | 个人技能目录 | 调用方式 |
| --- | --- | --- |
| [Codex](https://developers.openai.com/codex/skills/) | `~/.agents/skills/` | `$auto-arknights-plus` |
| [Claude Code](https://code.claude.com/docs/en/skills) | `~/.claude/skills/` | `/auto-arknights-plus` |
| [Gemini CLI](https://geminicli.com/docs/cli/skills/) | `~/.gemini/skills/` 或 `~/.agents/skills/` | 在对话中要求使用 auto-arknights-plus |

WorkBuddy 用户的一次测试使用了 `~/.workbuddy/skills/auto-arknights-plus/SKILL.md`，在对话中直接说「用 auto-arknights-plus 只检查环境」。这是该测试环境的路径，实际以客户端设置为准。

### 让助手自己选路线

只有操作游戏时才需要选路线。助手根据当前客户端提供的工具自行判断。只查作业、检查环境或整理清单可直接执行。无法辨认画面或缺少控制通道时，助手会说明原因并停止游戏操作。

| 实际可用工具 | 可以执行 | 边界 |
| --- | --- | --- |
| A　能看图并操作 Windows 上的 MAA 和模拟器 | 任务核对、干员识别、代理、MAA 作业和领奖 | 需核实账号、任务和授权 |
| B　ADB 触控和客户端读图，例如一次 WorkBuddy + DeepSeek 测试 | [导航、核对任务、使用已有代理](skills/auto-arknights-plus/references/navigation.md)、查作业、执行单关、核实结算 | [MaaCore 单关作业](skills/auto-arknights-plus/references/copilot.md)需要本机核心及随附的 Python 接口，缺失时保留候选编号 |

以上为目录和调用方式的兼容性说明。尚未在 Claude Code、Gemini CLI 中实测全流程。只读规划需要本机文件和 Python，查作业还需要 MAA 资源和网络。实际操作需使用目标 Windows 主机的相应工具。仅能在远端沙箱执行命令的助手无法直接控制本机模拟器。

## 第一次使用

> 如较长时间未识别干员，则建议重新进行干员识别，以适配更多作业。
>
> 现在要我用 MAA 识别干员吗？这些默认偏好需要修改吗？

只读测试无需回答或保存偏好。首次实际执行时，可以回复 **「识别，沿用默认」** 或 **「暂不识别，改成不用药，其他默认」**。

- **识别干员**　登录目标账号，停在游戏主页，保持 MAA 空闲。具备桌面控制能力且经你同意，助手会使用 MAA「小工具 → 干员识别」，再检查名单和同步时间。识别只授权本次。跳过时可以用已经核实的旧名单，或只看作业要求。
- **确认偏好**　默认复刻先试旧代理，优先第四队，只做通关、星级和指定难度任务，不补刷累计次数。按需使用理智药，结束时领取已达成的活动任务奖励。批量执行时通常每 10～15 分钟或批次结束检查一次，发现异常提前处理。
- **资源限制**　未确认前不会自动用药或领奖。**不用源石恢复理智**，不自动兑换商店物品、不擅自培养干员。覆盖已有编队前先确认。「这次不用药」只影响当次。

## 换活动时如何节约 token

1. 助手从本期任务页整理一份本机清单，每批更新结算。隔天续打先核对当前页面，再跳过已完成项。不同账号、首开和复刻分开记录。
2. [批量筛选](skills/auto-arknights-plus/scripts/batch.py)默认只列下一批 4 项。作业轮按练度初筛，每关最多 2 个候选，排除已记录的失败编号。助手优先用 `--brief` 省略长动作列表，疑难关再展开。
3. [日志监控](skills/auto-arknights-plus/scripts/watch.py)在本机等待 MAA 队列，默认最多 12 分钟。到时、异常或队列结束只回一行摘要。助手再核对实际结算，避免反复读取完整截图和日志。
4. 新活动的领奖页可[按原图标定](skills/auto-arknights-plus/references/layout.md)，由助手记录页面标题、待领提示和领取按钮三个文字区域。布局不匹配时停止自动点击。

清单和监控脚本不负责导航或启动战斗。实际可批量执行的范围取决于地图分区、关卡解锁条件、MAA 队列和助手的控制能力。

## 能力和限制

| 功能 | 工作方式 | 需要注意 |
| --- | --- | --- |
| 活动清单 | Codex 对照任务页整理[清单](skills/auto-arknights-plus/references/tasks.csv)，脚本区分已完成、待解锁、代理和作业 | 单独运行计划脚本不会开战。复刻进度以本期任务页为准 |
| 找作业 | 查询 [PRTS Plus](https://prts.plus/)，在本机比对精英阶段、等级、三技能解锁条件和替代组 | 专精、模组、助战和作者说明仍需核对。匹配成功不保证通关 |
| 抄作业 | A 在 MAA 窗口导入，B 经 ADB 进入可编辑编队页后调用 MaaCore。核对难度、编队和实际结算 | 需要当期地图资源。没有合适方案、可用理智不足或画面不明时停止 |
| 继续任务 | 重查 MAA、模拟器、前台游戏、账号和清单，先确认有没有正在执行的队列 | [启动辅助](skills/auto-arknights-plus/references/setup.md#启动与检查)支持能按本机端口唯一匹配的 MuMu 12，默认只检查，其他配置请沿用原启动方式 |
| 领取奖励 | 按授权核对任务页及领取结果。其他活动由有读图和操作能力的助手按现场确认 | 内置「未许之地」1600×900 布局。其他活动需单独标定，点击一次后由助手复核结果，自选奖励暂停 |

实际活动流程在 MuMu 12、B 服、1600×900 上走通过。公开版的内置及自定义领奖布局已用模拟画面和模拟设备测试，尚未在真实待领取页面验证。简中官服、新活动及其他模拟器组合仍需实机验证。首次实战只试尚未达成的关卡，验证后再扩大批次。

新增启动辅助在本机做过只读检查，实际启动、触控检查和路线选择使用模拟测试。WorkBuddy 第三轮实测已覆盖 B 路线的单关作业和结算，未测试从 MAA 桌面窗口导入。清活动时无通关缺项即停止。明确要求单独试抄时另行核对目标和消耗。未见领奖横幅也不能推断通关。

## 试抄一份作业

- **只预检**　「给 UR-1 找份作业，用 MaaCore 预检，不开战。」预检会联网获取作业、检查动作和版本、加载本机核心并生成一次性预检码。不会连接游戏。
- **实际试抄**　「用我当前的队伍给指定关卡抄一次作业，允许重打，不用药，不改阵容。」助手核对目标、难度和理智，关掉旧代理，进入可编辑编队页，再按[单关流程](skills/auto-arknights-plus/references/copilot.md)执行。阵容不符时先停下。
- B 路线通过 [MaaCore 的 Copilot 任务](https://docs.maa.plus/zh-cn/protocol/integration.html)执行，不依赖 `maa://` 链接注册，也不会改写 MAA 界面队列。脚本一次只发起一局，默认沿用当前队伍。预检码用于防止作业变化或重复执行，不能代替画面核对。
- 预检显示的队伍选项和作业要求不代表已核对游戏编队。助手需看图确认当前队伍、技能、难度与消耗。出现保存代理阵容的询问时默认不保存，只有明确授权才更新代理。

### 实机验证记录

2026-12-20，WorkBuddy 中的 DeepSeek 通过 ADB 和客户端读图，在 MuMu 12、简中 B 服、MaaCore v6.23.5 上完成了 UR-1 单关试抄。使用作业 `maa://76912`，沿用当前队伍，由 MaaCore 部署逻各斯一技能，实测反馈记录了三星结算。这次验证不覆盖自动编队、突袭或其他模拟器。

本次游戏通关后，旧脚本仍返回了错误码 1。日志显示前置探测报错后，同一任务链继续执行并完成。已用该局回调离线复现并修正误报。新版保留子任务警告，任务链完成时返回 0。**退出码只反映脚本与任务链状态，通关和星级仍看游戏结算。** 不因退出码异常自动再打一局。

## 常见问题

**MAA 能用，为什么连接检查失败？**

直连脚本读取 Windows 版 MAA 当前配置，要求本机 `127.0.0.1:端口` 和匹配的 `adb.exe`。多个实例、路径不同或游戏不在前台时，请按[配置说明](skills/auto-arknights-plus/references/setup.md)核对。不要为排查问题公开完整配置。

**没有干员记录或 OCR 依赖，能用吗？**

可以先整理清单或只查作业要求。没有干员记录时可让具备桌面控制能力的助手启动首次识别。领奖脚本和局部文字识别需要额外的[图像依赖](skills/auto-arknights-plus/scripts/requirements.txt)和 MAA 中文模型，详见[安装步骤](skills/auto-arknights-plus/references/setup.md#可选的图像识别)。

**哪些数据会传到外部？**

找作业脚本向作业站发送关卡标识、查询参数或作业编号，在本机比对干员库。偏好保存在 `%LOCALAPPDATA%\auto-arknights-plus\preferences.json`。MaaCore 预检记录和运行日志保存在偏好目录下的 `runs/copilot` 中，可能带有设备或画面信息。截图辅助脚本默认只用内存。使用 `screen.py --save` 留下的 PNG 在偏好目录下的 `runs` 中，不会自动清理。客户端可能保存副本，所选工具可能把画面或命令输出传给模型。不要在聊天或公开 Issue 中提供账号凭据、验证码、完整日志、干员库或未打码截图。

## 本地测试与反馈

在仓库根目录运行 `python -B -m unittest discover -s tests -v`。测试不会操作游戏。完整 OCR 测试还需安装上述图像依赖和 Pillow，并设置 `ARK_MAA_DIR` 为 MAA 安装目录、`ARK_TEST_FONT` 为中文字体文件路径。未设置时 OCR 测试会跳过。

[反馈问题](https://github.com/Xiyuemai/auto-arknights-plus/issues)时请提供 MAA 版本、模拟器版本、区服、分辨率、复现步骤和脱敏后的错误摘要。

本项目与《明日方舟》运营方、MAA 官方无隶属关系。仓库不包含游戏资源、MAA 程序或作业站的作业数据。
