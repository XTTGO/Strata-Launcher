# DeepSeek 历史支持矩阵（启动器 v0.1.12）

本文记录 Strata v0.2.7.1 的部署。v0.2.32 的官方安装程序已不提供下文的 DeepSeek 安装流程。

本机 Strata 同时存在两个引擎，启动器按当前模型配置识别，互不干扰：

| 引擎 | 可执行文件 | 配置识别 |
|---|---|---|
| Qwen / Flash-Next | `engine\strata.exe` | 默认分支；`arch` 为 `qwen` / `qwen35moe` 等 |
| DeepSeek-V4.1-Flash | `engine-dsv41\<版本>\strata-dsv41.exe` | `arch == deepseek41`，或 `exe` 含 `engine-dsv41` / `strata-dsv41` |

新增模型必须走官方 `START-HERE.bat --setup`；启动器只读写官方写出的配置，不改官方文件。

## 功能对照

| 启动器功能 | DeepSeek 状态 | 说明 |
|---|---|---|
| 环境检查 / 就绪 | ✅ 支持 | Qwen 或 DeepSeek 任一引擎可用即视为就绪；`-CheckOnly` 增加 `deepseek_engine_version` |
| 主界面版本行 | ✅ 支持 | 选中 DeepSeek 时显示 `DeepSeek 引擎 <版本>`，选中 Qwen 时显示 Qwen 引擎版本 |
| 模型标签 | ✅ 支持 | 显示 `DeepSeek-V4.1-Flash`；多套时自动加配置名后缀区分 |
| 本地模型导入预检 | ✅ 支持 | 识别 `deepseek41` 多文件族；按官方固定大小核对分片；官方 0.2.4.2 起 pack 会忽略 Qwen 的 mmproj |
| 上下文长度 | ✅ 支持 | 8K（官方默认）/16K/32K/64K 原生/128K–1M（YaRN ×2–×16，未验证） |
| 显存预留 | ✅ 支持 | `--reserve-mib`（Qwen 的 `--vram-reserve-mib` 不适用） |
| CPU 线程数 | ✅ 支持 | `--cpu-threads`（Qwen 的 `--pool-workers` 不适用） |
| DSpark 草稿 | ✅ 支持 | `--dspark auto/on/off`、`--dspark-conf` 0–1；官方没写时不补默认值 |
| SSD 专家缓存 | ✅ 支持 | `--ssd-cache`；留空 = 引擎自动（其内部上限 48 GB），也可填 GB（≤1024） |
| 专家缓存淘汰 | ✅ 支持 | `--ssd-policy lru/lfu/lfu→lru`；留空 = 引擎默认（lru） |
| 专家读盘方式 | ✅ 支持 | `--mmap-experts auto/on/off`；`off` 把放不下的专家整块拷进内存，启动器同时把 `--ssd-cache` 置 0（两条路线都占内存，互斥） |
| 显存专家份额 | ✅ 支持 | `--vram-experts` 0–1，0 = 引擎用满；留余量给长上下文和桌面 |
| 预填充分块 | ✅ 支持 | `--prefill-chunk`；0 = 引擎自动 |
| DSpark 草稿块 | ✅ 支持 | `--dspark-block` 0–8；0 = 包内默认 |
| 性能预设 | ✅ 新增 | 自动（均衡）/ 尽可能快（min(可用内存−12 GB, 物理内存×0.6) + LFU，保存时重算）/ 省内存（关缓存、全就地读盘）；可用内存不足 8 GB 时不提供「尽可能快」；手改任一项显示「自定义」 |
| 张量并行 | ✅ 支持 | `--tp`：自动（引擎默认，2 卡及以上为 2）/ 1 / 2 |
| 多卡选择 | ✅ 支持 | 勾选参与推理的显卡 → 配置 `gpu`；服务器据此设置 `CUDA_VISIBLE_DEVICES`；不写 Qwen 的 `gpu_roles` / `layer_split` |
| 模型切换 | ✅ 支持 | 每个配置独立加载；切换后重新识别引擎 |
| 采样 / 思考强度 / 预设 | ✅ 支持 | 服务端参数，与引擎无关 |
| 局域网 / 端口 / API key / 防火墙 | ✅ 支持 | 与模型无关 |
| 停止服务 | ✅ 支持 | 进程树同时识别 `engine\strata.exe` 与 `engine-dsv41\<版本>\strata-dsv41.exe` |
| 官方更新 | ✅ 支持 | 跟随最新稳定 Release 及同系列补丁标签；不依赖本机分支的 upstream |
| Monitor 悬浮窗 | ⚠️ 待实测 | 读官方遥测接口，代码与模型无关 |
| GPU 功率 | ✅ 支持 | 系统级，与模型无关 |
| 性能校准 | ✅ 官方调优 | 原按钮变为「官方调优」，运行 `tools/dsv41/tune.py --config <配置> --mode quick`（等同 `strata launch --tune quick`） |
| 规划预测 | ✅ 新增 | 运行 `strata launch --model <规格> --family deepseek41 --data-dir <数据> --plan`，只读 |
| 批量 Benchmark | ⛔ 禁用并说明 | Benchmark 的上下文档位、Needle、并发假设是 Qwen 口径；DeepSeek 模型不出现在列表里 |
| 图像输入 | ⚠️ 条件支持 | DeepSeek 引擎 0.1.52+ 且模型包含视觉塔时保存 `--vision on/off`；纯文本包保持禁用 |
| 并行请求 | ⛔ 禁用 | DeepSeek 不使用 Qwen 的 `--parallel` 参数 |
| 新版加速 | ⚠️ 条件支持 | DeepSeek 引擎 0.1.52+ 可切换；默认开启，关闭时写入官方 `DS4_DEFAULTS=026` 等环境变量 |
| 使用 KG / MTP / DFlash2 | ⛔ 不适用 | dsv41 没有这些概念 |

## 多卡规则（官方依据）

- `docs/DEEPSEEK41.md`：引擎自行决定每张卡的专家数量，放不下的在 CPU 上算；`--tp` 在两张及以上卡时默认 2。
- `strata_control/dsv41_fit.py`：`tp_for()` 对 4 张及以上 **AMD** 卡给 1（纯层切分实测更快），2–3 卡保持 2。
- `serve/server.py`：`gpu_list(cfg)` 取配置的 `gpu`（或 `gpu_roles`），据此设置 `CUDA_VISIBLE_DEVICES`。
- 启动器对 DeepSeek 只写：参与推理的卡（`gpu`）+ 可选 `--tp`，并删除残留的 `gpu_roles`、`gpu_order`、`gpu_cards`、`layer_split`。

## 仍待办

1. Monitor 悬浮窗在 dsv41 上的实测。
2. DeepSeek 的完整加载 / 长对话 / 停止验收（快速冒烟测试已通过）。
3. 官方标准基准协议（`strata bench run`）目前只有 Qwen profile；DeepSeek 若要可对比的跑分需等官方新增 profile。
