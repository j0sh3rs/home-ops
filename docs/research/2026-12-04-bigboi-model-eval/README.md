# Bigboi (RX 9070 XT 16GB) local LLM model + engine evaluation

Date: 2026-12-04. Node: `bigboi-jms-01` (Talos 1.14.7, ROCm GPU via AMD device plugin).
Goal: pick a single lean model + inference engine for the in-cluster llama-swap serving
`llm.68cc.io`, replacing gpt-oss-20b Q4_K_M.

## Gated criteria

| Criterion | Gate |
|---|---|
| Tool-call correctness (40-scenario HA + Argus suite) | >= 90% target |
| Context | >= 32k minimum, 128k preferred |
| Decode throughput | >= 40 tok/s target, 20 tok/s floor |
| VRAM | <= 16GB |

Capability first, latency second; one model, no routing.

## WhichLLM candidates (9070 XT 16GB, see whichllm-probe.log)

| Rank | Model / quant | Size | tok/s (est) | Ctx | Score |
|---|---|---|---|---|---|
| 1 | Qwen3.8-27B Q3_K_M | 14.6GB | 36.6 | 12k | 86.1 |
| 2 | gemma-4-26B-A4B-it Q3_K_M (MoE, 3.8B active) | 13.1GB | 132.3 | 97k | — |
| 3 | gpt-oss-20b Q5_K_M (current baseline class) | 14.9GB | 100.9 | 14k | — |
| 5 | Mistral-Small-3.2-24B Q3_K_M | 12.6GB | 41.7 | 20k | — |
| 19 | GLM-4.7-Flash Q3_K_M (MoE, 12B active) | 15GB | 41.9 | 6k | — |

## Engine research

- ROCm 7.2 supports RDNA4 (gfx1201) natively. Measured on this card: llama.cpp
  **Vulkan 137.1 tok/s** decode vs ROCm 101.3; prefill tied ~5k tok/s. Vulkan is the
  llama.cpp path we ship (unified-vulkan image).
- vLLM RDNA4 is under active development; gpt-oss MXFP4 kernels for gfx1201 are still
  open upstream (PR #71103) — time-boxed attempt in this eval, expected to fail.
- Image: `ghcr.io/mostlygeek/llama-swap:unified-vulkan-2026-11-17`; prod args
  `--ctx-size 163840 --parallel 5 --flash-attn on --cache-type-k q8_0`.
- Talos extensions verified on bigboi: amdgpu 20261019-v1.14.7, amd-ucode, nfsrahead,
  glibc, nvme-cli (matches `talos/schematic-dgpu.yaml`).

## Bench setup

- Pod `model-eval` in `ai` ns on bigboi, GPU + 50Gi `llama-swap` PVC,
  `llama-bench -p 512 -n 128` then `llama-server -c 32768 --flash-attn on
  --cache-type-k q8_0 --jinja --parallel 1`, suite over port-forward, temperature 0.
- Suite: `scripts/model-eval/suite/` — 40 scenarios across HA (state/services/
  disambig/no-tool) and Argus (incidents/deployments/logs/metrics/discord/runbooks);
  grades tool name + required args (nested `data` for HA; `~regex` for free-form).
- Live llama-swap HR was suspended and the deployment scaled to 0 during bench
  windows, restored afterwards.

## Results

### Tool-call suite (40 scenarios, temperature 0, Vulkan, ctx 32768)

| Model | Quant | File | Full | Name | pp512 tok/s | tg128 tok/s | Ctx verified | Notes |
|---|---|---|---|---|---|---|---|---|
| Mistral-Small-3.2-24B | Q3_K_M | 10.68 GiB | 24/40 (60.0%) | 29/40 (72.5%) | 1050.42 | 49.14 | 131072 | winner; ~0.4-1s per scenario, one 10s outlier |
| gpt-oss-20b | Q4_K_M (MXFP4) | 12.9 GiB | 19/40 (47.5%) | 27/40 (67.5%) | — | — | 163840 (prod) | current baseline; not re-benched, not a leader |
| Qwen3.8-27B | UD-Q3_K_XL | 12.23 GiB | 14/40 (35.0%) | 16/40 (40.0%) | 1093.75 | 38.15 | 32768 | below baseline on capability and speed |
| gemma-4-26B-A4B-it | Q3_K_M | 12.36 GiB | 12/40 (30.0%) | 13/40 (32.5%) | 3060.80 | 138.64 | 32768 | fastest (MoE, 3.8B active), weakest capability |

Methodology note: the first bench pass ran `llama-bench` while the previous
`llama-server` was still resident in VRAM, producing garbage decode numbers
(e.g. 2.96 tok/s for Qwen). All numbers above are from clean benches —
server killed and verified gone (`pgrep`) before each `llama-bench`. The
`latency_ms` fields in `results/qwen3-27b.json` and `results/gemma-26b.json`
are from that same contaminated window — treat them as upper bounds; the
gpt-oss-20b and mistral-24b latency data are clean.

Gate scorecard:

- Tool correctness >= 90%: **the gate was unreachable as written.** 7 of 40
  scenario expectations are unsatisfiable against `tools.json`: #21 expects
  status `open` (enum is `firing`/`resolved`), #22 `since_hours`, #24 `name`,
  #25/#31/#32 `id` — keys that do not exist in the schemas (models answering
  `incident_id`/`title` per schema were marked down), #31 `acknowledged`.
  Maximum achievable: 33/40 = 82.5%. All models were graded on this same
  yardstick, so the ranking stands; absolute scores are floors (models were
  often answering correctly per the actual schema).
- Context >= 32k / 128k preferred: Mistral verified serving at **131072**
  ctx (q8_0 KV, flash-attn, parallel 1, fits 16GB).
- Decode >= 40 tok/s: Mistral 49.14 **pass**; Qwen 38.15 near-miss; gemma 138.64.
- VRAM <= 16GB: all pass (largest file 12.9 GiB).

## Recommendation

**Mistral-Small-3.2-24B Q3_K_M on llama.cpp Vulkan**
(`ghcr.io/mostlygeek/llama-swap:unified-vulkan-2026-11-17`), served at
`--ctx-size 131072 --flash-attn on --cache-type-k q8_0 --jinja --parallel 1`.

- Best capability (60% full / 72.5% name-correct) and only model clearing the
  40 tok/s decode gate at 128k context.
- Smallest file (10.68 GiB) leaves headroom; KV at 128k fits 16GB only at
  `--parallel 1`, so drop prod's `--parallel 5` (gpt-oss's KV layout allowed
  it; Mistral's 40-layer GQA would need ~50GB at parallel 5 / 128k).
- Keep `--parallel 1` (single-operator home-lab); if concurrent sessions are
  needed, trade down to `--ctx-size 65536 --parallel 2`.
- gemma-4-26B-A4B is 3x faster but loses 30 points on tool correctness —
  capability-first per the eval brief.
