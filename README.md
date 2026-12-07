# 2080ti-strata-qwen4

English | **[中文](README.zh-CN.md)**

[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Status](https://img.shields.io/badge/status-field%20record-brightgreen.svg)](#benchmarks)
[![GPU](https://img.shields.io/badge/GPU-RTX%202080%20Ti%2022GB-76b900.svg)](#hardware)
[![Model](https://img.shields.io/badge/model-Qwen4--35B--A3B--UD--IQ4__XS-orange.svg)](#software)

Running **Qwen4-35B-A3B** (UD-IQ4_XS, 256K context) on a single **22 GB RTX 2080 Ti** with the **Strata** engine — every install step, every number, and every failure documented.

This repo is a field record, not a pitch. It covers one specific machine, one specific build of Strata (0.2.26, which added official `qwen4exp` support), and the installation problems that cost the most time. All benchmark figures were measured on the hardware and software listed below; anything not measured is marked as unverified.

> **The whole journey — diagnosis, installation, benchmarking, tuning, and this write-up — was carried out by an AI agent stack: [DeepSeek Harness (DSH)](https://github.com/deepseek-ai/deepseek-harness), running on [DSH Desktop Beta v2.0.24-beta.2](https://github.com/anywhere-labs/dsh-desktop), driving the local Strata engine, served by Qwen4-35B-A3B itself.** The model that this document benchmarks is the same model that did the work: it diagnosed its own install failures (#7881, #7826, the `data_dir` trap), ran the A/B tests, and wrote the report. DSH orchestrated the tools; Strata served inference on the 2080 Ti; Qwen4-35B thought.

---

## Hardware

| Component | Spec |
| --- | --- |
| GPU | NVIDIA RTX 2080 Ti, 22 GiB VRAM (Turing, sm_75) |
| CPU | Intel i5-12490F (6C/12T) |
| RAM | 64 GB |
| OS | Windows 11 |

## Software

| Component | Version |
| --- | --- |
| Agent stack (who did the work) | [DSH Desktop Beta](https://github.com/anywhere-labs/dsh-desktop) v2.0.24-beta.2 on [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness) |
| Strata | 0.2.26 (official `qwen4exp` support) |
| Engine | `strata-q4-lite` 0.1.74 (CUDA 13) |
| Control | 0.1.74 |
| Model | Qwen4-35B-A3B — MoE, 256 experts / top-8 |
| Quantization | UD-IQ4_XS (the only level tested on this card) |
| Model source | [unsloth/Qwen4-35B-A3B-GGUF](https://hf-mirror.com/unsloth/Qwen4-35B-A3B-GGUF) via [hf-mirror](https://hf-mirror.com) (direct HF returned 502) |

Weights were verified byte-for-byte against upstream SHA-256 pins (three files: trunk shard, PLE/engram shard, mmproj).

---

## Quick start

### 1. Download

- Strata 0.2.26 from the [official releases](https://github.com/Niko1221/Strata/releases)
- Qwen4-35B-A3B UD-IQ4_XS GGUF from [hf-mirror](https://hf-mirror.com/unsloth/Qwen4-35B-A3B-GGUF) (or [ModelScope](https://www.modelscope.cn/models/Qwen/Qwen4-35B-A3B))

### 2. Install the model

Run Strata's setup and point it at your real data directory. **Pass `--data-dir` explicitly** — the desktop app's `settings.json` may still point at an old, empty directory and trigger a re-download (see pitfall 3):

```bat
setup.bat --data-dir D:\Strata-data
```

Two manual fixes are needed on 0.2.26 (details in [Installation pitfalls](#installation-pitfalls)):

1. Hard-link the UD-IQ4_XS second shard under the `Q4_K_XL` filename (same file, zero extra space).
2. Strip the `{% generation %}` tag from the packed Jinja template (11373 → 11334 bytes).

### 3. Launch

The engine config used for every number below is checked in as [config/strata-qwen4-35b-a3b-ud-iq4_xs.example.json](config/strata-qwen4-35b-a3b-ud-iq4_xs.example.json) (paths sanitized). Core flags (tuned 2026-12-07 — see [docs/tuning-2026-12-07.md](docs/tuning-2026-12-07.md)):

```
--pack <data>\packs\qwen4-35b-a3b-ud-iq4_xs
--native <data>\models\qwen4-35b-a3b\trunk40-UD-IQ4_XS.gguf
--native-dense-gguf <same as --native>
--ple-gguf Qwen4-35B-A3B-UD-IQ4_XS-00002-of-00002.gguf
--expert-profile expert-profile-40x256.bin
--expert-cache auto --prefill auto --vram-reserve-mib 512
--kv int8 --vision --spec 3
--max-context 262144 --kv-resident 32768
```

512K and 1M tiers only change `--max-context` (524288 / 1048576); both example configs are in
[config/](config/). One instance at a time — all three tiers share port 8080.

Thinking defaults to `low` effort; vision runs on CPU (300 tokens per image).

### 4. Verify

```bash
curl http://localhost:8080/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"qwen4-35b-a3b-ud-iq4_xs","messages":[{"role":"user","content":"hello"}]}'
```

A first response with TTFT around 0.3 s and `n_ctx: 262144` in the response means the stack is up.

A cold start, verbatim from the terminal: the conversation cache keeps the weights resident, ~20 GB of experts load into RAM, then 9,832 experts (15.6 GiB) are packed into VRAM before the server goes live; the first requests prefill at 5–14.5k tok/s while everything warms:

![Cold-start log: cache load, expert-cache fill into VRAM, first prefills](assets/cold-start-log.webp)

---

## Benchmarks

Measured 2026-12-05 with Strata's `tools/strata_bench.py` (3 runs per test, medians with ranges; full methodology and raw data in [docs/bench-results/](docs/bench-results/)). These are the **12-05 configuration** numbers; the 12-07 retune (see [Tuning pass](#tuning-pass-2026-12-07-engine-01751)) lifts short Q&A to 118.1 tok/s, so treat the table below as the older baseline, not the current ceiling.

| Workload | Metric | Result (median, range) |
| --- | --- | --- |
| Short Q&A | Decode | **77.2 tok/s** (67.5–80.5, n=9) |
| Short Q&A | Time to first token | 0.33 s (0.28–0.41) |
| 4K prompt, fresh | Prefill | 1733 tok/s (1644–1740) |
| 16K prompt, fresh | Prefill | 1774 tok/s (1773–1787) |
| 32K prompt, fresh | Prefill | 1755 tok/s (1738–1758) |
| 32K prompt, fresh | TTFT | 18.32 s (18.27–18.47) |
| Agent session | Decode | 74.1 tok/s (70.0–80.9, n=15) |
| Agent session | KV cache reuse | 71.3% |

![Decode and prefill throughput](assets/throughput-decode-prefill.webp)

Prefill stays essentially flat from 4K to 32K on this card — which is why the 256K configuration is worth attempting at all.

![KV cache reuse across an agent session](assets/agent-session-cache-hit.webp)

In an agent session, 71.3% of prompt tokens are served from the conversation cache instead of being reprocessed, and decode holds at ~74 tok/s across turns.

The live Strata Monitor shows the same kind of session: 9,832 experts cached, context fill visible at a glance, and the REUSED column making the cache hits concrete — 166,789 of 167,366 prompt tokens served from cache:

![Strata Monitor during an agent session: cached experts, context fill, per-request cache reuse](assets/strata-monitor-overview.webp)

## Long context

The 256K window is real, not just configured: a **252,340-token single prompt completed end-to-end**. Each row is one unique (uncached) prompt, effort off:

| Prompt tokens | Prefill | TTFT | Decode |
| ---: | ---: | ---: | ---: |
| 2,980 | 1649 tok/s | 1.81 s | 63.0 tok/s |
| 23,680 | 1837 tok/s | 12.89 s | 48.3 tok/s |
| 94,690 | 1730 tok/s | 43.32 s | 70.9 tok/s |
| 180,580 | 1572 tok/s | 59.67 s | 71.9 tok/s |
| 252,340 | 1432 tok/s | 55.8 s | 53.6 tok/s |

![Time to first token vs context length](assets/long-context-ttft.webp)

Raw terminal log of a ~167K-token run: thinking budget 12288, decode holding at ~110–120 tok/s deep into the context, expert cache 100% hit:

![Long-context session log: 167K prompt, thinking, ~118 tok/s decode](assets/long-context-log.webp)

Accuracy at 256K was **not** tested (no needle-in-haystack runs); this only proves the window fits and answers.

## Tuning pass (2026-12-07, engine 0.1.75.1)

Full single-variable sweep and raw data: [docs/tuning-2026-12-07.md](docs/tuning-2026-12-07.md).

| Tier | `--max-context` | Short Q&A | 236K ctx | 420K ctx | 944K ctx | 96K prefill | Expert slots |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **256K (default)** | 262,144 | **118.1 tok/s** | 94.1 | — | — | 2,337 tok/s | 9,668 |
| **512K** | 524,288 | 111.6 | 93.7 | **85.0** | — | 2,201 tok/s | 9,322 |
| **1M (single-shot)** | 1,048,576 | 84.5 | — | — | **68.6** | 1,470 tok/s | 9,513 |

Everything comes from three changes over the 12-05 config — `--vram-reserve-mib` 2048→512,
`--kv-resident` 65536→32768, `--prefill` 4096→auto. Short Q&A 104.5 → **118.1 tok/s (+13%)**.
`--spec 4` and `--kv-resident 20480` both measured *worse*; `--kv k8v4` loses 11–29% on this card
(opposite of 4080 reports — per-card result).

![Decode by context tier: 256K vs 512K vs 1M](assets/tuning-2026-12-07-tiers.webp)

The 256K tier holds **97–106 tok/s at 84% context fill (215K tokens)** in a real DSH session:

![Strata Monitor: 256K tier, 215K/256K context, 100.5 tok/s, 9,901 experts cached](assets/monitor-256k-200k.png)

The 1M tier completes a 944,523-token prompt end-to-end (11 min prefill, 68.6 tok/s decode) — a
single-shot long-document tier, not a daily agent tier:

![Strata Monitor: 1M tier reading a 944K-token prompt](assets/monitor-1m-reading.png)

![Strata Monitor: 1M tier after the run, 68.6 tok/s, 648.7 s](assets/monitor-1m-idle.png)

---

## Installation pitfalls

Three issues account for most of the setup time. Each is reproducible on the listed versions.

| # | Symptom | Cause | Fix |
| --- | --- | --- | --- |
| 1 | Installer demands a `Q4_K_XL` shard-2 download although the UD-IQ4_XS shard is already on disk | [Strata #7881](https://github.com/Niko1221/Strata/issues/7881): shard 2 is shared by three quantizations; the code only recognizes the `Q4_K_XL` filename | Hard-link the UD-IQ4_XS shard 2 under the `Q4_K_XL` name (same inode, zero extra space) |
| 2 | Server exits silently during warm-up; log stops at "loading…" | [Strata #7826](https://github.com/Niko1221/Strata/issues/7826): the pack copies a `{% generation %}` tag into the Jinja template; compilation throws and the error is swallowed | Strip the tag from the template (11373 → 11334 bytes); keep the original as `.jinja.orig` |
| 3 | Model re-downloads from the network on every install despite files being present | Desktop `settings.json` `data_dir` points at an old, empty directory | Always pass `--data-dir <real dir>` explicitly |

> **Update (2026-12-05):** upstream fixed #7881 in Control 0.1.74.x and v0.2.27 (released 2026-12-04) — the UD-IQ4_XS folder no longer asks for the Q4_K_XL second shard, and folders with their own shard names install cleanly. The hard-link workaround above remains the fix on 0.2.26 and earlier; on 0.2.27+ the pitfall is gone.

A fourth trap is not a bug but bites everyone: on Turing, [#5266](https://github.com/Niko1221/Strata/issues/5266) reported `strata-vision.exe` access violations under CUDA 13 — **not reproducible on 0.1.74**, vision works here (CPU path).

---

## Configuration notes

- `--expert-profile expert-profile-40x256.bin` — expert layout for the 256-expert model; tied to the model, not the card.
- `--expert-cache auto` — sizes the expert cache from *currently free* VRAM at startup, **not** total VRAM. See below.
- `--kv int8` — KV cache quantization; A/B result below.
- `--spec 3` — MTP verify window. On the 0.1.75.x engine MTP really loads and really pays:
  a 928 MiB draft layer, +20% short-Q&A decode, +51% on repetitive text (A/B below).
- `--vision` — CPU-side vision encoder, 300 tokens per image.

### KV cache: int8 vs q4_0

Same machine, same 9,795-expert cache, unique prompts:

| Metric | int8 (kept) | q4_0 |
| --- | ---: | ---: |
| Prefill 17.4K | 1730 tok/s | 1221 tok/s |
| Prefill 68.7K | 1783 tok/s | 1299 tok/s |
| TTFT 68.7K | 38.6 s | 53.0 s |
| Decode 17.4K | 80.6 tok/s | 88.2 tok/s |
| Decode 68.7K | 72.3 tok/s | 80.0 tok/s |

q4_0 saves 1.17 GiB and buys +9% decode, but costs −29% prefill and +14 s TTFT. **Verdict: keep int8.**

![KV int8 vs q4_0](assets/kv-int8-vs-q4_0.webp)

> The 12-07 sweep also A/B'd int8 against `--kv k8v4` (hybrid INT8 K + Q4 V) at the 512K tier:
> k8v4 was **11–29% slower** here (prefill 2,201 → 1,554 tok/s). That is a per-card result and
> contradicts 4080 reports — A/B it yourself. Details: [docs/tuning-2026-12-07.md](docs/tuning-2026-12-07.md).

### MTP does work (A/B against a `--mtp`-less build)

On engine 0.1.75.1 the draft layer loads in `serve` mode and pays off. Same config, only `--mtp`
(and the `qwen4_mtp*` fields) removed:

| Scenario | MTP on | MTP off | Gain |
| --- | ---: | ---: | ---: |
| Short Q&A decode | 118.1 tok/s | 98.4 | **+20.0%** |
| Counting 1–300 | 149.5 | 99.2 | **+50.7%** |
| 236K-context decode | 94.1 | 87.1 | **+8.0%** |
| Expert slots | 9,668 | 10,240 (full) | −572 slots |

Draft acceptance: 90% on repetitive text, 72% at 236K, 43% at 944K. The prompt-lookup (suffix)
drafter still runs underneath (`suffix drafts: 22 windows, 18 of 44 accepted`). The 928 MiB the
draft layer costs is worth several times its 572 slots. (The 12-05 note that MTP never loaded was
engine 0.1.74 behaviour; #7893/#7882 were fixed in 0.1.75.x.)

![MTP on vs off: +20% short Q&A, +51% repetitive, +8% at 236K](assets/tuning-2026-12-07-mtp.webp)

### Expert cache is not reproducible across runs

`--expert-cache auto` computes its size from free VRAM at launch. Two launches of the *same config*:

| Launch | Cached experts | VRAM | Decode |
| --- | ---: | ---: | ---: |
| A (busier desktop) | 6,579 | 10.44 GiB | 90.7 tok/s |
| B (quiet desktop) | 9,795 | 15.54 GiB | 92.8 tok/s |

**Any throughput number is only comparable if the desktop load at launch is recorded alongside it.**

![Expert cache size across two launches](assets/expert-cache-variance.webp)

---

## Known limitations

- **Single card, single machine.** Nothing replicated on another GPU or OS.
- **One quantization.** UD-IQ4_XS only.
- **MTP works on 0.1.75.x** (draft layer loads, +20–51% decode); 0.1.74 and earlier never loaded it.
- **Expert cache size varies with desktop load** — decode throughput is not stable across sessions.
- **Long-context evidence is fit-and-answer only**, no accuracy (needle) testing. The 1M tier's
  944K run proves the window fits and answers, nothing more.
- **Windows 11 only.** No Linux numbers.
- Not yet measured: `--expert-cache-per-layer`, `--mtp-q4`, `--prefill auto:16384`, `--lookup-sizes`
  tuning, `--adapt-async 1`, 30-turn stability at 512K/1M, effort low vs high quality, engram-Q8_0
  PLE table (+10 GB RAM, RMSE 0.0758 → 0.0053).

---

## Acknowledgements

- **[DeepSeek Harness (DSH)](https://github.com/deepseek-ai/deepseek-harness) × Strata × Qwen4-35B** — the agent stack that produced this entire record: DSH orchestrated the work, Strata served inference on the 2080 Ti, and Qwen4-35B-A3B (this repo's benchmark subject) did the thinking, including diagnosing its own installation. The desktop app hosting DSH throughout is [DSH Desktop Beta v2.0.24-beta.2](https://github.com/anywhere-labs/dsh-desktop).
- [Strata](https://github.com/Niko1221/Strata) — the engine and its official `qwen4exp` support.
- [Qwen4-35B-A3B on ModelScope](https://www.modelscope.cn/models/Qwen/Qwen4-35B-A3B) / [unsloth GGUF quantizations](https://hf-mirror.com/unsloth/Qwen4-35B-A3B-GGUF) — the model.
- [hf-mirror](https://hf-mirror.com) — download mirror (direct HF was unreachable).
- [Qwen4-35B-A3B-Benchmarks](https://github.com/lifeidle/Qwen4-35B-A3B-Benchmarks) — community benchmark repo used for cross-checking.

## License

This write-up and the charts/scripts here are **MIT** (see [LICENSE](LICENSE)). Strata and the Qwen4 model carry their own upstream licenses — they are not covered by this one.
