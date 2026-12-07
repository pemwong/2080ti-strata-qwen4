# 2080ti-strata-qwen4

[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Status](https://img.shields.io/badge/status-%E5%AE%9E%E6%88%98%E8%AE%B0%E5%BD%95-brightgreen.svg)](#benchmarks)
[![GPU](https://img.shields.io/badge/GPU-RTX%202080%20Ti%2022GB-76b900.svg)](#hardware)
[![Model](https://img.shields.io/badge/model-Qwen4--35B--A3B--UD--IQ4__XS-orange.svg)](#software)

**[English](README.md)** | 中文

在**单张 22 GB RTX 2080 Ti** 上，用 **Strata** 引擎跑 **Qwen4-35B-A3B**（UD-IQ4_XS，256K 上下文）——每一步安装、每一个数字、每一次翻车，全部留档。

这是一份实战记录，不是推销文。它只覆盖一台具体的机器、一个具体的 Strata 版本（0.2.26，官方加入 `qwen4exp` 支持的版本），以及最花时间的几个安装坑。所有基准数字都在下文列出的软硬件上实测；凡是没测过的，一律标注「未验证」。

> **整个历程——诊断、安装、跑分、调优、直至本文——由一套 AI agent 技术栈完成：[DeepSeek Harness（DSH）](https://github.com/deepseek-ai/deepseek-harness)，运行于 [DSH Desktop Beta v2.0.24-beta.2](https://github.com/anywhere-labs/dsh-desktop)，驱动本地 Strata 引擎，推理由 Qwen4-35B-A3B 自己提供。** 本文 benchmarks 的对象，正是干活的同一个模型：它诊断了自己的安装失败（#7881、#7826、`data_dir` 陷阱），跑了 A/B 测试，写下了这份报告。DSH 调度工具；Strata 在 2080 Ti 上提供推理；Qwen4-35B 负责思考。

---

## 硬件

| 组件 | 规格 |
| --- | --- |
| GPU | NVIDIA RTX 2080 Ti，22 GiB 显存（图灵，sm_75） |
| CPU | Intel i5-12490F（6 核 12 线程） |
| 内存 | 64 GB |
| 操作系统 | Windows 11 |

## 软件

| 组件 | 版本 |
| --- | --- |
| Agent 技术栈（干活的） | [DSH Desktop Beta](https://github.com/anywhere-labs/dsh-desktop) v2.0.24-beta.2，基于 [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness) |
| Strata | 0.2.26（官方 `qwen4exp` 支持） |
| 引擎 | `strata-q4-lite` 0.1.74（CUDA 13） |
| Control | 0.1.74 |
| 模型 | Qwen4-35B-A3B —— MoE，256 专家 / top-8 |
| 量化 | UD-IQ4_XS（本卡只测过这一档） |
| 模型来源 | [unsloth/Qwen4-35B-A3B-GGUF](https://hf-mirror.com/unsloth/Qwen4-35B-A3B-GGUF)，经 [hf-mirror](https://hf-mirror.com)（HF 直连返回 502） |

权重已逐字节对照上游 SHA-256 校验（三个文件：主干分片、PLE/engram 分片、mmproj）。

---

## 快速开始

### 1. 下载

- Strata 0.2.26：[官方 releases](https://github.com/Niko1221/Strata/releases)
- Qwen4-35B-A3B UD-IQ4_XS GGUF：[hf-mirror](https://hf-mirror.com/unsloth/Qwen4-35B-A3B-GGUF)（或 [ModelScope](https://www.modelscope.cn/models/Qwen/Qwen4-35B-A3B)）

### 2. 安装模型

运行 Strata 的 setup，并指向你真实的数据目录。**务必显式传 `--data-dir`** —— 桌面端的 `settings.json` 可能还指着旧的、空的目录，导致反复重新下载（见坑 3）：

```bat
setup.bat --data-dir D:\Strata-data
```

0.2.26 上有两处必须手工修（详见[安装坑](#安装坑)）：

1. 把 UD-IQ4_XS 的第二分片硬链接成 `Q4_K_XL` 文件名（同一个文件，零额外空间）。
2. 剥掉打包 Jinja 模板里的 `{% generation %}` 标签（11373 → 11334 字节）。

### 3. 启动

本文所有数字所用的引擎配置已入库：[config/strata-qwen4-35b-a3b-ud-iq4_xs.example.json](config/strata-qwen4-35b-a3b-ud-iq4_xs.example.json)（路径已脱敏）。核心参数（2026-12-07 调优版，详见 [docs/tuning-2026-12-07.md](docs/tuning-2026-12-07.md)）：

```
--pack <data>\packs\qwen4-35b-a3b-ud-iq4_xs
--native <data>\models\qwen4-35b-a3b\trunk40-UD-IQ4_XS.gguf
--native-dense-gguf <同 --native>
--ple-gguf Qwen4-35B-A3B-UD-IQ4_XS-00002-of-00002.gguf
--expert-profile expert-profile-40x256.bin
--expert-cache auto --prefill auto --vram-reserve-mib 512
--kv int8 --vision --spec 3
--max-context 262144 --kv-resident 32768
```

512K / 1M 档只改 `--max-context`（524288 / 1048576），示例配置都在 [config/](config/)。三档共用一个 8080 端口，同一时刻只能跑一个实例。

思考默认 `low` 档；视觉走 CPU（单图 300 token）。

### 4. 验证

```bash
curl http://localhost:8080/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"qwen4-35b-a3b-ud-iq4_xs","messages":[{"role":"user","content":"hello"}]}'
```

首响 TTFT 约 0.3 秒、响应里 `n_ctx: 262144`，即整套跑通。

冷启动的终端原样：会话缓存让权重常驻内存，约 20 GB 专家先载入 RAM，再把 9,832 个专家（15.6 GiB）填进 VRAM 才放行服务；头几条请求预填 5–14.5k tok/s，边热身边干活：

![冷启动日志：缓存加载、专家缓存填 VRAM、首批预填](assets/cold-start-log.webp)

---

## 基准成绩

2026-12-05 用 Strata 自带 `tools/strata_bench.py` 实测（每项 3 轮，取中位数并给范围；完整方法与原始数据见 [docs/bench-results/](docs/bench-results/)）。这是 **12-05 配置**的成绩；12-07 调优后短问答已到 118.1 tok/s（见[调优一轮](#调优一轮2026-12-07引擎-01751)），下表请当作旧基线而非当前上限。

| 场景 | 指标 | 结果（中位数，范围） |
| --- | --- | --- |
| 短问答 | 解码 | **77.2 tok/s**（67.5–80.5，n=9） |
| 短问答 | 首 token 延迟 | 0.33 s（0.28–0.41） |
| 4K 提示（新） | 预填 | 1733 tok/s（1644–1740） |
| 16K 提示（新） | 预填 | 1774 tok/s（1773–1787） |
| 32K 提示（新） | 预填 | 1755 tok/s（1738–1758） |
| 32K 提示（新） | 首 token | 18.32 s（18.27–18.47） |
| Agent 会话 | 解码 | 74.1 tok/s（70.0–80.9，n=15） |
| Agent 会话 | KV 缓存复用 | 71.3% |

![解码与预填吞吐](assets/throughput-decode-prefill.webp)

这张卡上预填从 4K 到 32K 基本持平——这正是 256K 配置值得一试的原因。

![Agent 会话 KV 缓存复用](assets/agent-session-cache-hit.webp)

Agent 会话中 71.3% 的提示 token 由会话缓存直接供给、无需重算，解码逐轮稳定在 ~74 tok/s。

同一类会话的 Strata Monitor 实时视图：9,832 专家在缓存、上下文占用一目了然，REUSED 列把缓存命中摆得明明白白——167,366 个提示 token 里 166,789 个由缓存供给：

![Agent 会话中的 Strata Monitor：缓存专家、上下文占用、逐请求缓存复用](assets/strata-monitor-overview.webp)

## 长上下文

256K 窗口是真实可用的，不只是配置上写着：一个 **252,340 token 的单条提示完整跑通**。每行都是一条唯一（未命中缓存）的提示：

| 提示 token 数 | 预填 | 首 token | 解码 |
| ---: | ---: | ---: | ---: |
| 2,980 | 1649 tok/s | 1.81 s | 63.0 tok/s |
| 23,680 | 1837 tok/s | 12.89 s | 48.3 tok/s |
| 94,690 | 1730 tok/s | 43.32 s | 70.9 tok/s |
| 180,580 | 1572 tok/s | 59.67 s | 71.9 tok/s |
| 252,340 | 1432 tok/s | 55.8 s | 53.6 tok/s |

![首 token 延迟随上下文长度变化](assets/long-context-ttft.webp)

一条 ~167K token 请求的终端原始日志：思考预算 12288，解码深探到上下文后段仍稳住 ~110–120 tok/s，专家缓存 100% 命中：

![长上下文会话日志：167K 提示、思考、~118 tok/s 解码](assets/long-context-log.webp)

256K 下的**准确性未测**（没做 needle 测试）——这里只证明窗口塞得进、答得出。

## 调优一轮（2026-12-07，引擎 0.1.75.1）

完整单变量扫描与原始数据：[docs/tuning-2026-12-07.md](docs/tuning-2026-12-07.md)。

| 档位 | `--max-context` | 短问答 | 236K 上下文 | 420K 上下文 | 944K 上下文 | 96K 预填 | 专家槽 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **256K（默认）** | 262,144 | **118.1 tok/s** | 94.1 | — | — | 2,337 tok/s | 9,668 |
| **512K** | 524,288 | 111.6 | 93.7 | **85.0** | — | 2,201 tok/s | 9,322 |
| **1M（单次长文）** | 1,048,576 | 84.5 | — | — | **68.6** | 1,470 tok/s | 9,513 |

相对 12-05 配置，全部来自三处改动：`--vram-reserve-mib` 2048→512、`--kv-resident` 65536→32768、`--prefill` 4096→auto，短问答 104.5 → **118.1 tok/s（+13%）**。`--spec 4` 与 `--kv-resident 20480` 实测都更差；`--kv k8v4` 在本卡掉 11–29%（与 4080 社区结论相反——属分卡结论）。

![三档解码速度对比：256K / 512K / 1M](assets/tuning-2026-12-07-tiers.webp)

256K 档在真实 DSH 会话里、上下文填到 **84%（215K token）时仍有 97–106 tok/s**：

![Strata Monitor：256K 档、215K/256K 上下文、100.5 tok/s、9,901 专家常驻](assets/monitor-256k-200k.png)

1M 档完整跑完 944,523 token 的提示（预填 11 分钟、解码 68.6 tok/s）——定位是单次长文档档，不是日常 agent 档：

![Strata Monitor：1M 档读入 944K token 提示](assets/monitor-1m-reading.png)

![Strata Monitor：1M 档跑完后 68.6 tok/s、648.7 秒](assets/monitor-1m-idle.png)

---

## 安装坑

最花时间的就这三个问题，在所列版本上均可复现。

| # | 现象 | 原因 | 解法 |
| --- | --- | --- | --- |
| 1 | UD-IQ4_XS 分片明明已在盘上，安装器仍要求下载 `Q4_K_XL` 第二分片 | [Strata #7881](https://github.com/Niko1221/Strata/issues/7881)：第二分片被三种量化共用，代码只认 `Q4_K_XL` 文件名 | 把 UD-IQ4_XS 第二分片硬链接成 `Q4_K_XL` 名（同 inode，零额外空间） |
| 2 | 服务在 warm-up 阶段静默退出，日志停在 "loading…" | [Strata #7826](https://github.com/Niko1221/Strata/issues/7826)：打包时把 `{% generation %}` 标签抄进了 Jinja 模板，编译抛错又被吞掉 | 剥掉模板里的该标签（11373 → 11334 字节），原文件留 `.jinja.orig` |
| 3 | 文件明明都在，每次安装仍联网重新下载模型 | 桌面端 `settings.json` 的 `data_dir` 指着旧的、空的目录 | 一律显式传 `--data-dir <真实目录>` |

> **更新（2026-12-05）**：上游已在 Control 0.1.74.x 与 v0.2.27（2026-12-04 发布）修复 #7881——UD-IQ4_XS 目录不再索要 Q4_K_XL 第二分片，自有分片名的目录可干净安装。上表的硬链接法在 0.2.26 及更早版本仍是正解；0.2.27+ 此坑已不存在。

第四个坑不算 bug 但谁都躲不开：图灵卡在 CUDA 13 下 [#5266](https://github.com/Niko1221/Strata/issues/5266) 报过 `strata-vision.exe` 访问违例——**在 0.1.74 上未复现**，本机视觉正常（CPU 路径）。

---

## 配置说明

- `--expert-profile expert-profile-40x256.bin` —— 256 专家模型的专家布局；跟模型走，不跟卡走。
- `--expert-cache auto` —— 按启动时**当前空闲显存**（而非总显存）决定专家缓存大小，详见下文。
- `--kv int8` —— KV 缓存量化，A/B 结果见下文。
- `--spec 3` —— MTP 校验窗口。0.1.75.x 引擎上 MTP 真实加载也真实加速：草稿层占 928 MiB 显存，短问答 +20%、重复文本 +51%（见下文 A/B）。
- `--vision` —— CPU 侧视觉编码器，单图 300 token。

### KV 缓存：int8 vs q4_0

同一台机器、同一份 9,795 专家缓存、唯一提示：

| 指标 | int8（最终保留） | q4_0 |
| --- | ---: | ---: |
| 预填 17.4K | 1730 tok/s | 1221 tok/s |
| 预填 68.7K | 1783 tok/s | 1299 tok/s |
| 首 token 68.7K | 38.6 s | 53.0 s |
| 解码 17.4K | 80.6 tok/s | 88.2 tok/s |
| 解码 68.7K | 72.3 tok/s | 80.0 tok/s |

q4_0 省 1.17 GiB、解码 +9%，但预填 −29%、首 token 多等 14 秒。**裁定：留 int8。**

![KV int8 vs q4_0](assets/kv-int8-vs-q4_0.webp)

> 12-07 的扫描还在 512K 档做了 int8 vs `--kv k8v4`（INT8 K + Q4 V 混合）的对照：本卡上 k8v4 **慢 11–29%**（预填 2,201 → 1,554 tok/s）。这是分卡结果，与 4080 上的社区报告相反——请在自己卡上 A/B。细节：[docs/tuning-2026-12-07.md](docs/tuning-2026-12-07.md)。

### MTP：确实在工作（与去掉 `--mtp` 的对照）

0.1.75.1 引擎在 `serve` 模式下草稿层会加载，而且真的赚。同配置、只去掉 `--mtp`（连同 `qwen4_mtp*` 字段）：

| 场景 | MTP 开 | MTP 关 | 增益 |
| --- | ---: | ---: | ---: |
| 短问答 decode | 118.1 tok/s | 98.4 | **+20.0%** |
| 数 1–300 | 149.5 | 99.2 | **+50.7%** |
| 236K 上下文 decode | 94.1 | 87.1 | **+8.0%** |
| 专家槽位 | 9,668 | 10,240（满） | −572 槽 |

草稿接受率：重复文本 90%、236K 上下文 72%、944K 仅 43%。底下还有 prompt lookup（后缀）草稿在兜底（`suffix drafts: 22 windows, 18 of 44 accepted`）。草稿层占的 928 MiB 显存，换来的是它挤掉的 572 个槽位的好几倍。12-05 那条"MTP 从未加载"是 0.1.74 的行为，#7893/#7882 在 0.1.75.x 已修。

![MTP 开 vs 关：短问答 +20%、重复文本 +51%、236K +8%](assets/tuning-2026-12-07-mtp.webp)

### 专家缓存跨启动不可复现

`--expert-cache auto` 按启动时空闲显存算大小。**同一份配置**启动两次：

| 启动 | 缓存专家数 | 显存 | 解码 |
| --- | ---: | ---: | ---: |
| A（桌面较忙） | 6,579 | 10.44 GiB | 90.7 tok/s |
| B（桌面安静） | 9,795 | 15.54 GiB | 92.8 tok/s |

**任何吞吐数字，只有连同启动时的桌面负载一起记录，才具备可比性。**

![两次启动的专家缓存大小](assets/expert-cache-variance.webp)

---

## 已知局限

- **单卡单机。** 没有在其他 GPU 或其他操作系统上复现过。
- **只测了一档量化。** 仅 UD-IQ4_XS。
- **MTP 在 0.1.75.x 上可用**（草稿层加载，解码 +20–51%）；0.1.74 及更早从不加载。
- **专家缓存大小随桌面负载波动** —— 解码吞吐跨会话不稳定。
- **长上下文只验证了「塞得进、答得出」**，未做准确性（needle）测试；1M 档的 944K 跑通也只证明窗口与稳定。
- **仅 Windows 11。** 无 Linux 数据。
- 未验证项：`--expert-cache-per-layer`、`--mtp-q4`、`--prefill auto:16384`、`--lookup-sizes`、`--adapt-async 1`、512K/1M 档 30 轮长稳、effort low vs high 的质量差、engram-Q8_0 PLE 表（RMSE 0.0758→0.0053，代价 +10 GB 内存）。
- **仅 Windows 11。** 无 Linux 数据。
- 未验证项：`--prefill 4096` vs auto/8192、`--kv-resident 4096` 对长提示的影响、effort low vs high 的质量差、engram-Q8_0 PLE 表（RMSE 0.0758→0.0053，代价 +10 GB 内存）。

---

## 致谢

- **[DeepSeek Harness（DSH）](https://github.com/deepseek-ai/deepseek-harness) × Strata × Qwen4-35B** —— 产出整份记录 agent 技术栈：DSH 调度全程，Strata 在 2080 Ti 上提供推理，Qwen4-35B-A3B（本仓 benchmarks 的对象）负责思考——包括诊断它自己的安装问题。全程承载它的桌面端是 [DSH Desktop Beta v2.0.24-beta.2](https://github.com/anywhere-labs/dsh-desktop)。
- [Strata](https://github.com/Niko1221/Strata) —— 引擎本体及其官方 `qwen4exp` 支持。
- [Qwen4-35B-A3B（ModelScope）](https://www.modelscope.cn/models/Qwen/Qwen4-35B-A3B) / [unsloth GGUF 量化版](https://hf-mirror.com/unsloth/Qwen4-35B-A3B-GGUF) —— 模型。
- [hf-mirror](https://hf-mirror.com) —— 下载镜像（HF 直连不可用）。
- [Qwen4-35B-A3B-Benchmarks](https://github.com/lifeidle/Qwen4-35B-A3B-Benchmarks) —— 用于交叉对照的社区基准仓。

## 许可

本记录与图表/脚本采用 **MIT**（见 [LICENSE](LICENSE)）。Strata 与 Qwen4 模型各自携带其上游许可——不在本许可覆盖范围内。