# Community benchmark on NVIDIA GeForce RTX 2080 Ti

Measured on 2026-12-05 with `tools/strata_bench.py` (suite 1, 3 runs per test, medians with ranges). Speeds are the engine's own timings; first-token times are measured by the client over HTTP. Speed only: no correctness check was run.

## Hardware and software

- GPU and VRAM: NVIDIA GeForce RTX 2080 Ti, 22 GiB VRAM
- CPU: 12th Gen Intel(R) Core(TM) i5-12490F (6 cores, 12 threads); installed RAM: 63.8 GiB; storage: GeIL P4L 2TB SSD/NVMe; WDC WD20EZRZ-00Z5HB0 HDD/SATA; Fanxiang S790C 2TB SSD/NVMe
- OS: Windows 11 (10.0.26300); GPU driver: 621.47; CUDA (driver supports up to): 13.5
- Strata: project 0.1.74, commit not a git checkout; engine 0.1.74
- GPU detail (after the run, near idle): power_limit_w=250.00, power_draw_w=202.45, pcie=gen3 x16, pstate=P0, temp_c=63.00
- Background workloads: not recorded (GPU power limit/draw read above)

## Model and configuration

- Model and quantization: qwen4-35b-a3b-ud-iq4_xs
- Context: 131072 tokens; parallel slots: 1
- Settings: the install's own configuration, unchanged; thinking off for the suite; temperature 0

## Method

Run by `python tools/strata_bench.py --long` against the HTTP API of a Strata server (already running); model loading is not timed. One warm-up chat and a 1K prompt are discarded first. Every prompt starts with a unique tag, so the conversation cache cannot help the fresh-prompt tests.

- short chat: the three questions of `tools/ab_engine.py`, up to 100 new tokens, 3 runs
- 4K / 16K prompts: generated word lists sized by a calibration request, 24 new tokens, 3 fresh prompts each
- agent session: system prompt and four tools, then 5 turns that each add about 1500 words of a project file and continue from the model's own earlier answers (the way agent clients resend a conversation), 64 new tokens per turn, 3 sessions; the cache numbers come from the answer's usage (`cached_tokens`) and timings (`prompt_n`)
- concurrency (when run): N requests sent at the same moment, total tokens over the wall time of the burst, latency over all requests

## Results

| Configuration | Actual prompt tokens | Reused tokens | Generated tokens | Runs | Prompt tok/s median and range | Decode tok/s median and range | TTFT seconds median and range |
| --- | ---: | ---: | ---: | ---: | --- | --- | --- |
| short chat | 57 (54-62) | 0 | 100 (100-100) | 9 | not measured | 77.2 (67.5-80.5) | 0.33 (0.28-0.41) |
| 4K prompt, fresh | 4020 (4020-4020) | 0 (0-0) | 24 cap | 3 | 1733.0 (1643.9-1740.2) | not measured | 2.35 (2.34-2.49) |
| 16K prompt, fresh | 16058 (16058-16058) | 0 (0-0) | 24 cap | 3 | 1773.9 (1773.0-1786.6) | not measured | 9.09 (9.02-9.10) |
| 32K prompt, fresh | 32049 (32049-32049) | 0 (0-0) | 24 cap | 3 | 1754.9 (1738.3-1757.7) | not measured | 18.32 (18.27-18.47) |
| agent session, follow-up turns | 15604 (15596-15630) at the last turn | see below | up to 64 | 3 | see below | 74.1 (70.0-80.9) | 1.86 (1.09-3.30) |

Ranges are the lowest and highest of the runs; `Runs` counts requests that returned a token.

### Agent session (conversation cache)

Cache hit over the follow-up turns: 71.3 % (71.3-71.4); earlier-turn tokens read again per session: 5 (5-5) (earlier turns that the cache did not hold; the 14819 (14819-14819) new tokens of the files are read once); first turn (nothing cached) first token: 0.94 s (0.75-0.99). Corpus: `repo_docs` (bd4a903bb128) [README.md, docs/HOW_IT_WORKS.md, docs/DETAILS.md, docs/INSTALL.md, docs/MODELS.md].

| Turn (run 1) | Prompt tokens | Reused | Read | Prompt tok/s | First token (s) | Decode tok/s |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 546 | 0 | 546 | 742.3 | 0.753 | 70.6 |
| 1 | 5718 | 589 | 5129 | 1575.0 | 3.29 | 70.5 |
| 2 | 7251 | 5781 | 1470 | 1359.6 | 1.102 | 70.0 |
| 3 | 10537 | 7306 | 3231 | 1575.5 | 2.074 | 75.2 |
| 4 | 12659 | 10591 | 2068 | 1501.1 | 1.419 | 75.8 |
| 5 | 15630 | 12704 | 2926 | 1599.1 | 1.857 | 72.0 |

Per-request data: `results.json`. Engine log lines from the start: `engine-log-excerpt.txt` (when this run started the server).

## Correctness and limitations

Not measured: this is a speed suite. The conversation uses the model's own replies, so token counts differ a little between runs. Machine details come from the server, `nvidia-smi`/`rocm-smi` and the OS; background load is not recorded. Total time of the suite: 158 s.
