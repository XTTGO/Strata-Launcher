# Strata Launcher

**为已经安装 Strata 的 Windows 用户提供图形化启动、模型设置和批量 Benchmark。**

当前开发版 **v0.1.13-dev.2** 按 **Strata v0.2.32** Windows 源码安装版的参数规则更新，尚未运行验证。上一轮实机记录对应 v0.1.13-dev.1。[上一正式版 v0.1.12](https://github.com/XTTGO/Strata-Launcher/releases/tag/v0.1.12) 适配旧布局。

复制整个 `launcher` 文件夹到已安装的 Strata 根目录，双击 `launcher\Strata-Launcher.bat`。启动器复用 Strata 自带的 Python 环境，不需要另外安装依赖。选择模型后点击“切换”，启动器会重新读取该模型的配置和共享设置。各系列的参数差异见 [模型参数说明](docs/strata-v0.2.32-launcher-adaptation.md)。

> 启动器依赖已有的 Strata 安装。打包版不包含模型、Strata 引擎或 Python 环境；官方 App 和独立 Terminal 的安装方式暂不支持。

## 界面预览

### 主界面

选择模型、调整生成参数并保存设置，或从同一窗口启动 Strata。

![Strata Launcher v0.1.5 主界面：模型选择和生成参数](docs/images/launcher-main-v0.1.5.png)

<sub>v0.1.5 实际界面截图。图中的模型名称和配置路径来自截图电脑，不随启动器分发。</sub>

### 运行设置与工具

在主界面下方设置局域网访问和 NVIDIA 显卡功率，并打开 Strata 官方工具。

![Strata Launcher 运行设置与工具界面，局域网 IP 地址已遮盖](docs/images/launcher-runtime-tools-v0.1.4-redacted.png)

<sub>v0.1.4 实际界面截图；两处局域网 IP 地址已遮盖。v0.1.5 的界面以程序实际显示为准。</sub>

### 批量 Benchmark

选择模型、预设、上下文上限和测试项目；运行后可查看本机生成的对比报告。

![Strata Launcher v0.1.5 批量 Benchmark 界面：模型、测试规模和项目选择](docs/images/benchmark-v0.1.5-opaque.png)

<sub>v0.1.5 实际界面截图。截图仅展示测试设置，没有启动 Benchmark。</sub>

## 快速开始

1. 准备 Windows 10 或 11、Strata 源码安装目录和至少一个已配置的模型。
2. 在启动器开发目录执行下列打包命令，或使用已生成的开发版 ZIP。

   `.\Build-Launcher-Package.ps1 -StrataRoot "<Strata 根目录>"`

3. 解压后，将整个 `launcher` 文件夹放进 Strata 根目录，与 `START-HERE.bat` 并列。
4. 双击 `launcher\Strata-Launcher.bat`。

```text
<Strata 根目录>\
├─ START-HERE.bat
├─ terminal\
│  ├─ .venv\
│  ├─ serve\
│  ├─ engine\
│  ├─ components\
│  └─ strata-模型名.json
└─ launcher\
   └─ Strata-Launcher.bat
```

首次打开时会检查目录、Python 环境、引擎和模型配置。若使用便携配置，请始终从启动器进入，详见 [适配与验证说明](docs/strata-v0.2.32-launcher-adaptation.md)。

## 主要功能

- **模型与参数：**切换本机模型，调整生成参数、上下文、显存和视觉选项，并保留配置中未展示的字段。
- **模型列表刷新** 会检查配置引用的 GGUF、Inkling 模型、专家包和专用引擎组件。缺少文件时暂时隐藏该模型，恢复文件后可再次刷新。
- **引擎版本检查：**官方预编译引擎对照 `setup.py` 的 `MIN_ENGINE` 兼容下限；本地编译引擎还对照源码构建目标。旧引擎显示警告并可继续启动，安装信息缺失时提示先检查更新。
- **新版引擎选项：**Qwen 长提示加速、部分 NVIDIA / Radeon 显卡回答加速和 DeepSeek 加速按适用条件显示；DeepSeek 图像输入还要求模型包含视觉塔。控件在对应 0.1.52 引擎安装前保持禁用。
- **官方更新** 从源码仓库根目录检查稳定版标签并尝试 Git 快进，在运行目录检查引擎。非 Git 源码副本需手动更新。
- **引擎更新** 保留主引擎和旧版 DeepSeek 的更新入口。Inkling 等专用引擎由对应版本的 Strata 安装程序管理。
- **启动与管理：**保存设置后启动或停止本机 Strata；局域网访问和 NVIDIA 显卡功率设置均为可选操作。
- **批量 Benchmark：**按预设测试性能、缓存、Agent、长上下文召回和并发等项目；使用报告目录中的配置副本，不修改日常模型 JSON。
- **本机报告：**在 `launcher\reports` 保存 HTML 报告、原始结果和配置快照。

## 文档与验证

- [详细安装与功能说明](README.txt)
- [发布规则（怎么发一个版本）](docs/RELEASE.md)
- [版本更新记录](CHANGELOG.md)
- [v0.1.12 发布说明与 SHA-256](releases/v0.1.12/RELEASE_NOTES.md)
- [v0.1.11 发布说明与 SHA-256](releases/v0.1.11/RELEASE_NOTES.md)
- [v0.1.10 发布说明与 SHA-256](releases/v0.1.10/RELEASE_NOTES.md)
- [v0.1.9 发布说明与 SHA-256](releases/v0.1.9/RELEASE_NOTES.md)
- [v0.1.8 发布说明与 SHA-256](releases/v0.1.8/RELEASE_NOTES.md)

v0.1.13-dev.1 的本机验证使用单卡和纯文本模型。其他模型、视觉输入、多卡和跨版本在线升级未做实机验证。
