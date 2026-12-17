# Strata v0.2.32 源码安装版适配记录

## v0.1.13-dev.2 模型参数说明（尚未运行验证）

以下是按官方源码实现的配置规则。思考与直答两栏依次列出 Temperature、Top-p、Top-k。留给引擎的字段在选择预设时不写入。用户手动设定的采样值、聊天共享设置和客户端请求可以覆盖模型卡。

| 系列 | 思考 | 直答 | 上下文参数及菜单上限 |
| --- | --- | --- | --- |
| Flash-Next 系列 | 1 / 0.95 / 20 | 0.7 / 0.8 / 20 | `--max-context`，超过 256K 使用 YaRN |
| Qwen3.6、Ornith | 1 / 0.95 / 20 | 0.7 / 0.8 / 20 | `--max-context`，256K |
| Qwen4 | 1 / 0.95 / 20 | 0.7 / 0.8 / 20 | `--max-ctx`、`--max-context` 或 `--ctx`，按模型和引擎取值 |
| Inkling-2-Mini | 1 / 引擎 / 引擎 | 同左 | `--max-context`，1M |
| Hy4 原生 | 0.9 / 1 / 引擎 | 同左 | `--max-context`，128K |
| Hy4 GGUF | 由引擎决定 | 同左 | `--context`，128K，同时写入 HY4_FLASH_DIRECT_CONTEXT |
| Ling-3.2-Air | 0.6 / 0.95 / 20 | 同左 | `--ctx`，256K |

Qwen 直答档和 Qwen3.6 / Ornith 的思考档附带 1.5 的 presence penalty。Qwen3.6 系列开启 MTP 且没有采样覆盖时，服务端可能使用贪心解码。可选长度不保证在当前显卡上能分配相应的显存。

主要依据为 `terminal/serve/server_parts/http_api.py`、`terminal/serve/server.py`、`terminal/strata_control/user_args.py`、`terminal/strata_control/models.py` 和各系列的 family、fit、kind 模块。Qwen4 的可选项通过当前安装的模块读取。没有足够能力信息时会限制编辑。专用引擎的视觉模型、草稿文件和专家分配沿用官方安装设置。

## v0.1.13-dev.1 实机记录

验证日期为 2026-12-16。启动器版本为 `0.1.13-dev.1`，对应 [Strata v0.2.32](https://github.com/Niko1221/Strata/releases/tag/v0.2.32) 源码提交 `5b5df5c206da229f3b68069034b8f85d7eff482b`。Windows 主引擎和 Inkling 组件均为 CUDA 13 版 `0.1.81`。

## 安装布局

启动器开发目录独立维护。部署时将整个 `launcher` 放在含有 `START-HERE.bat` 的仓库根目录。启动器通过 `terminal\setup.py` 识别新版布局。旧安装仍从根目录读取运行文件。

| 路径 | 用途 |
| --- | --- |
| `terminal\.venv` | 由 Python 3.11.9 创建，依赖安装在此环境 |
| `terminal\engine` | 已安装的主引擎。根目录的同名目录存放 CMake 源码 |
| `terminal\components` | 便携安装的专用引擎，通过官方组件解析器定位 |
| `terminal\portable\Strata` | 便携安装的设置与下载源 |
| `terminal\strata-*.json` | 官方生成的模型配置 |
| `Strata-data` | 本次安装的模型和分词器 |
| `launcher\reports` | 本机生成的测试报告，不随 ZIP 分发 |

从 `launcher\Strata-Launcher.bat` 进入。检测到便携目录中的 `Strata\settings.json` 后，启动器会在本进程及子进程内指定 AppData 和组件目录，并禁用 Python 用户包。普通安装仍沿用已有设置。直接双击仓库根目录的官方入口会跳过这一步。

## 模型与网络

本次从 [ModelScope](https://modelscope.cn/models/strata-engine/Inkling-2-Mini-Strata) 直连下载 Inkling-2-Mini SQ-10 和分词器。模型为 10,471,526,400 字节，SHA-256 为 `ac4d452ad03e4930abd9d46f9c5eec22b2f75a1da45a1e49bd24ccd58b065934`。按 Strata 内置清单校验文件，使用本地目录完成配置。纯文本，草稿关闭，模型上下文 32K，仅监听本机。

官方安装器可能在下载源失败时尝试备用源。严格限定模型来源时应先备齐模型、分词器与已验证的引擎，在禁止外网访问的环境使用本地导入。本次仅对境外下载指定临时代理。启动器和分享包未写入代理地址。

## 开发和复验

在启动器开发目录的 PowerShell 中执行以下命令，先将 `$root` 换成实际安装路径。同步脚本只替换清单中的启动器文件，保留本机模型和报告。

```powershell
$root = 'D:\Strata'
$python = Join-Path $root 'terminal\.venv\Scripts\python.exe'
& $python .\Run-Launcher-Tests.py --strata-root $root
.\Sync-Strata-Launcher.ps1 -StrataRoot $root
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$root\launcher\Strata-Launcher.ps1" -CheckOnly
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$root\launcher\Strata-Launcher-Update.ps1" -VerifyOnly
.\Build-Launcher-Package.ps1 -StrataRoot $root
```

- 通过 WinForms 的“保存并启动”启动服务。确认 `/health` 返回 `loaded: true`，向 `/v1/chat/completions` 发送 17 加 25，得到 42。验证结束后已停服。
- RTX 3090 上的基础性能短测使用 32K 配置副本和 1K 输入，实际 1,025 token，单个样本解码 74.70 token/s。测试前后原始配置 SHA-256 一致。此数据仅用于验证运行链路。
- 本机未覆盖双卡界面、视觉、其他模型的真实推理和跨版本在线升级。更新器的验证模式只核对本地版本，不执行升级。
