# 首次使用和恢复

## 已有 MAA 环境

用户应已能通过 MAA 连接模拟器并正常执行任务。无需为了本技能重装软件、固定 MuMu 实例或重新配置 ADB。Windows 本地助手需要终端和 Python 3.10 以上，建议 3.12。操作游戏与 MAA 界面还需要桌面操作能力。用脚本只是整理任务时无需开启模拟器。

1. 在技能根目录运行 `python -B scripts/doctor.py`。优先用已指定的路径，否则从唯一运行中的 MAA 读取当前配置及 ADB 路径。核对目标客户端、设备和已有干员库。使用可信的本机安装。遇到多个实例，不要猜选首个。
2. 真正操作前运行 `python -B scripts/doctor.py --live`。它读取前台包名和截图，不点游戏。助手确认实际账号并确保没有其他任务执行。若用户的 MAA 正常、脚本直连失败，先核对连接模式。MAA 能用的设备不一定符合本脚本的直连条件。
3. 对于未启动、多个安装目录或自定义 ADB，仅在需要时由助手根据已核实的路径设置当前会话的 `ARK_MAA_DIR` 和 `ARK_ADB`。前者指向 MAA.exe 所在目录，后者须与当前配置的 adb.exe 一致。没有可靠依据时才询问用户。

## 用户同意识别后

1. 记下本次开始时间和 `data/OperBoxData.json` 里的原 syncTime。无文件时记为 `none`。不要用文件修改时间代替。
2. 由助手进入正确账号的游戏主页、关闭普通公告、确认 MAA 空闲。使用桌面操作工具打开 MAA「小工具 → 干员识别 → 开始识别」。不要点击「一键长草」或切换到其他账号，不要通过第三方同步服务上传干员表。
3. 等待本次翻页和 MAA 完成提示，或确认本次日志有 `Completed Task Chain: OperBox`。再运行 `python -B scripts/doctor.py --verify-after "<原同步时间>"`。核对本地来源、done、非空名单以及时间更新。若无旧文件，使用 `--verify-after none`，同时确认本次完成记录。无法校验时报告未确认，不能把旧库算作新识别。
4. 正常情况下用户只需回答是否识别。登录过期、验证码、目标账号不明确或桌面不可操作时，说明需要用户处理的具体步骤。换号、练度变化或同步时间可疑时可再次建议识别，不擅自开扫。
5. 跳过时仍能整理任务和搜作业。无可靠名单时用 `--no-roster`，不声称阵容可用。识别结果不提供完整专精和模组数据。

## 本机偏好

首次展示 `preferences.py` 的实际输出。用户选定后由助手写入，玩家不用自己运行命令。以后的 save 只改指定项。例如「不用药，其余默认」对应 `python -B scripts/preferences.py save --medicine never`。只说「这次不用药」则不要永久修改。

| 参数 | 默认 | 可调整为 |
|---|---|---|
| --medicine | allow，理智不足时按需用药 | never 不用，ask 先问 |
| --claim | auto，自动领取已达成活动任务 | leave 留给用户，ask 先问 |
| --proxy | first，复刻先用代理 | skip 直接找作业 |
| --squad | 4，优先第四队 | 1、2、3 或 ask |
| --scope | clear，只做通关与指定星级或难度，不补次数 | ask 先核对范围 |
| --monitor | batch，每 10～15 分钟或批次结束检查，异常提前处理 | stage 逐关检查 |

设置保存在当前 Windows 用户的 `%LOCALAPPDATA%\auto-arknights-plus\preferences.json`。只存上表的选项，不存账号、凭据或识别授权。换号时重新核对偏好是否适用。计划脚本会读取代理偏好，其他选项由助手执行，不会改 MAA 全局开关。未确认设置不能作为授权。需要具体药剂数量上限等额外条件时按用户本次要求执行。

## 可选的图像识别

直接 ADB 检查和领奖支持配置了本机回环端口的简中官服与 B 服。内置领奖布局要求 1600×900，其他布局需按原图标定。其他分辨率不影响 MAA 自带的识别和查作业。仅领奖脚本需要图像依赖和 MAA 自带中文模型；其检查失败不阻塞其他可用功能。

仅在需要且经允许时安装。用用户指定的独立环境，避免覆盖其他项目已有的 OpenCV。

```powershell
$venv = Read-Host '虚拟环境目录'
python -m venv "$venv"
$py = Join-Path $venv 'Scripts\python.exe'
& $py -m pip install -r scripts/requirements.txt
& $py -B scripts/doctor.py --live
```

检查命令的退出码 1 表示至少有一项需处理，应按分项判断。没有现成干员库不能阻止第一次扫描。战斗前参考 [MAA 连接设置](https://docs.maa.plus/zh-cn/manual/connection.html) 与 [自动战斗手册](https://docs.maa.plus/zh-cn/manual/introduction/copilot.html) 检查触控和帧率。
