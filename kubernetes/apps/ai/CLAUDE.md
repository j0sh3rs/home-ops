# AI namespace

Fully self-hosted AI namespace: no cloud LLM providers for automated workloads. **omniroute** is the gateway (`http://omniroute.ai.svc.cluster.local:20128/v1`), fronting **llama-swap** (dGPU) and **llama-swap-apu**, plus an in-pod **cliproxyapi** sidecar (`127.0.0.1:8317`) that reuses Claude Code's and Codex CLI's own OAuth sessions. **hindsight** is the sole memory layer. Local speech serves Home Assistant Assist: Parakeet STT and Kokoro TTS on the dGPU via llama-swap and the `wyoming-openai` bridge, with faster-whisper and piper kept as the fallback. Current state only; history in `docs/ai-history/`.

## Policies (binding)

- **No cloud LLMs.** The scoped exception for **HolyClaude** interactive use and **OpenCode** inside it ended when HolyClaude was archived on 2026-11-06. It never extended to cron/webhook/automated workloads (argus included). Do not use it as precedent to relitigate the no-cloud policy or the OpenCode rejection. See `docs/ai-history/rejected-decisions.md`.
- **Anthropic (Claude) lane**: `cliproxyapi/claude-*` models, bare or via a combo, are interactive-only. As of 2026-11-06 there is no live consumer (HolyClaude was the last, now archived) — the lane rule still stands for if/when one returns. Automated consumers use the OpenAI/Codex lane (`cliproxyapi/gpt-*`) or local models. Enforcement has gaps (Accepted risks); never add a Claude leg to a combo that an automated key uses.
- **Addressing**: Omniroute models are `<provider>/<model>` (`llamaswap/coder-large`, `llamaswapapu/<alias>`, `cliproxyapi/gpt-*`) or a bare combo name (`coding-fast`, `coding-deep`, `debugging`, `advanced`). Each consumer gets its own Omniroute inference key (`sk-...`). LiteLLM SDK clients (Holmes) need an `openai/` prefix (`openai/llamaswap/coder-large`); the bare form fails (#718).
- **New Omniroute connection**: set a `maxWaitMs` override (see Accepted risks) and check the key's model access.

## Currently deployed

- **llama-swap** (dGPU, `bigboi-jms-01`, RX 9070 XT / gfx1201, 16 GiB): Vulkan `unified-vulkan-YYYY-MM-DD` image (bundles `rocm-smi`), `--flash-attn on`. **`qwen3.5-9b` (Qwen3.5-9B Q4_K_M; replaced `mistral-24b` on 2026-12-20, kept as an alias; not evaluated — Mistral won the 2026-12-04 eval: `docs/research/2026-12-04-bigboi-model-eval/`) is the sole chat model**, always resident, `ttl: 0`, single 64k slot (`--ctx-size 65536 --parallel 1`; measured 2026-12-21: ~6.8 GiB of 15.9 resident, ~74-83 tok/s decode). `--reasoning off` is set server-side because no consumer sends `chat_template_kwargs` and thinking consumed small `max_tokens` budgets (`finish_reason=length`, empty `content`). Partial tool-call eval (first 21 of 40 scenarios, live-contended): Qwen 10/21 vs Mistral 17/21 (`scripts/model-eval/`); a clean full run is still pending. Aliases `mistral`/`reasoner`/`reasoning`/`coder`/`code-large`/`coder-large`/`frontier`/`frontier-chat` all point to it. gpt-oss-20b block kept commented (GGUF deleted from PVC — restore fetch in helmrelease.yaml to re-enable). Route `llm.68cc.io` (forwardAuth). Truth: `llama-swap/app/configmap.yaml`. History: `docs/ai-history/llama-swap.md`.
- **llama-swap-apu** (`bee-jms-03` Renoir iGPU, BIOS 16 GiB VRAM): always-on, all models co-resident: `qwen3-1.7b` (`fast`/`small`/`router`) and `qwen3.5-4b` (`chat`/`small-chat`). `embed`, `vlm`, and `rerank` were disabled on 2026-09-25 with OpenViking. Cluster-internal only. Re-measure with `rocm-smi` before adding a model. `bee-jms-01`/`-02` are excluded (3 GiB VRAM). History: `docs/ai-history/llama-swap.md`.
- **omniroute** (`omniroute/`): the gateway plus the cliproxyapi sidecar. Debug UI `omniroute.68cc.io` (Authentik forwardAuth). Keys, combos, and connection overrides live in its DB, not git. History: `docs/ai-history/omniroute.md`.
- **ai-tap** (`ai-tap/`): temporary logging proxy recording the Mac Studio eval corpus. Consumers use `http://ai-tap.ai.svc.cluster.local:8080/<consumer>/v1`, where the prefix (`hindsight`, `atuin`, `ha`, `argus`) picks the upstream in `TAP_ROUTES`. Captures (personal data) stay on its PVC and are never committed. Remove after the Phase 3 cutover. Plan: `docs/superpowers/plans/2026-10-10-mac-ai-eval-corpus-capture.md`.
- **hindsight** (`hindsight/`): OCI chart and image 0.10.1. API with in-process worker, plus control plane. Routes (both `traefik-internal`): `hindsight.68cc.io` → API `:8888`, bearer keys only, no forwardAuth; `hindsight-ui.68cc.io` → `:3000`, forwardAuth. In-cluster: `hindsight-api.ai.svc.cluster.local:8888`.
  - Auth: `StaticKeysTenantExtension` ConfigMap, copied verbatim from v0.10.1 (regenerate on chart bump). `HINDSIGHT_API_TENANT_USERS` maps the laptop-claude, holyclaude, and control-plane keys to user `josh`, so all share schema `user_josh`. Routes are `/v1/default/...`.
  - DB: CNPG `postgres17` database `hindsight`; pgvector comes from a CNPG `Database` resource. `hindsight-db-creds` (ns `databases`) must match `postgres-password` in `hindsight-secret`. Rotate both together.
  - LLM: **local `mistral-24b` alias (now `qwen3.5-9b`) on `llama-swap`** (dGPU, one 64k slot), provider `openai`, per `hindsight/app/helmrelease.yaml`. It replaced the gpt-oss-20b-on-the-Mac route (PR #899, 2026-11-13), which had replaced a temporary Codex OAuth route; no Codex path remains. Evidence: `docs/research/2026-11-13-omlx-splash-model-evaluation/`, `docs/runbooks/local-inference-cutover.md`.
  - Memory Defense redacts sensitive data on every bank via `DEFAULT_BANK_TEMPLATE`. The `relation "public.banks" does not exist` log line is a known, swallowed upstream quirk.
  - Worker durability: stable `HINDSIGHT_API_WORKER_ID=hindsight-api` plus a `Recreate` strategy via `postRenderers`. Keep both, because orphaned `processing` rows wedge the queue. There is no wedged-queue alert yet.
  - Clients: plugin `@vectorize-io/hindsight-coding-agents@0.7.0`, `autoInject: "recall"` (not `reflect`, which times out), `autoUpdate: false`, bank `coding-agent::home-ops`. **Not GitOps-managed**: `~/.hindsight/coding-agent.json` lives on the laptop. Check it after plugin maintenance, because `autoUpdate` has flipped back to `true` before.
  - Quirks: `/metrics` and `/docs` are unauthenticated (LAN-only). The 4Gi memory limit is accepted. History: `docs/ai-history/hindsight.md`.
- **argus** (`argus/`): Alertmanager → HolmesGPT (`argus-holmes` subchart) → Discord triage. Incident memory in shared bank `coding-agent::home-ops` (#712). The chart comes from the fork `j0sh3rs/argus` (GitRepository `ref.tag`). Model `openai/llamaswap/coder-large` (LiteLLM prefix, #718), local only (automated). `coder-large` aliases `qwen3.5-9b` since 2026-12-20 (it was `mistral-24b` from 2026-12-04), so pin replay baselines to the concrete model key `qwen3.5-9b` and record the date; `mistral-24b` is also just an alias now. Disabled 2026-10-05 (cause never recorded), re-enabled 2026-12-18 with Holmes traces to Phoenix (OTLP :4317). The chart default `modelList.auto` is overwritten field by field, not nulled (Helm ignores null). `cilium`/`hubble`/`helm` toolsets stay off: they overflow the context, so re-check the 32k budget before adding any toolset. The standalone holmesgpt app is retired; its secret now lives at `argus/app/secret-holmesgpt.sops.yaml`. History: `docs/ai-history/argus.md`.
- **atuin-ai-server** (`atuin-ai-server/`): backend for Atuin's `[ai]` feature. It has no auth of its own, so it is LAN-only (`atuin-ai.68cc.io`, internal gateway). It uses Omniroute with its own key (`CHAT_API_KEY`). `default_model = "coder-large"` → the `coding-fast` combo (local only). History: `docs/ai-history/atuin-ai-server.md`.
- **linkwarden-mcp**: read-only MCP, `linkwarden-mcp.68cc.io/mcp` (LAN, no auth; #714/#708).
- **vikunja-mcp**: task CRUD MCP (`aimbitgmbh/vikunja-mcp`, API v2), `vikunja-mcp.68cc.io/mcp` (LAN, Traefik basic auth because it can write; #722). No image upstream: an init container runs `npm ci` against the lockfile in `app/npm/` (Renovate bumps it). Permanent deletes are off (`ENABLE_*_DELETE` unset). The token is `VIKUNJA_API_TOKEN` in `vikunja-mcp-secret`; the basic-auth password is in `vikunja-mcp-basic-auth`. In-cluster callers skip auth via `vikunja-mcp.ai.svc.cluster.local:8000/mcp`.
- **faster-whisper**: `rhasspy/wyoming-whisper:3.3.0`, `tiny-int8`, Wyoming `:10300`. HA needs Wyoming, **not** the OpenAI-HTTP `fedirz/faster-whisper-server`.
- **piper**: `rhasspy/wyoming-piper:2.2.2`, `en_US-lessac-medium`, Wyoming `:10200`. History for both: `docs/ai-history/misc.md`.
- **wyoming-openai**: `roryeckel/wyoming_openai:0.11.0` (digest-pinned), Wyoming `:10300`, bridges HA to **llama-swap** (`http://llama-swap.ai.svc.cluster.local:8080/v1`) since 2026-12-21. STT is `local-stt` (Parakeet-TDT-0.6B-v3 q8_0) and TTS is `local-tts` (Kokoro-82M q8_0), both served by `audiocpp_server` on Vulkan in llama-swap's always-on group (~2.4 GiB VRAM beside the chat model; Vulkan is documented upstream as portability grade). Voices are US English only: HA's preferred pipeline uses `af_heart`, and `TTS_VOICES` advertises `af_heart af_bella af_nicole am_adam bf_emma`. An unknown voice id returns HTTP 500 rather than falling back. The Wyoming entities are `stt.openai` and `tts.openai`. The bridge key is required but not checked by llama-swap. faster-whisper and piper stay deployed as the fallback (flip the pipeline's STT/TTS back to `stt.faster_whisper` and `tts.piper`). See `docs/runbooks/local-inference-cutover.md` section 2c.
- **omega-mcp**: commented out of the kustomization. **Planned**: a kid-safe layer, only if a concrete need arises (`docs/ai-history/misc.md`).

## Retired

- **holyclaude**: archived 2026-11-06 to `archive/holyclaude/` (interactive dev workstation, `cluster-admin` SA). PVC `holyclaude` (50Gi, `bigboi-jms-01`) was kept by Helm's keep policy and is not deleted. The Omniroute `holyclaude-interactive` key, the holyclaude key in Hindsight's tenant config, and its Cloudflare Access app and WAF exclusion are not removed by this change (`docs/ai-history/holyclaude.md`).
- **openviking**: retired 2026-09-25; Hindsight replaces it (`docs/ai-history/openviking.md`).
- **openclaw**: archived 2026-09-24. Revive only with a concrete autonomous use case, pointing its memory at Hindsight (`docs/ai-history/argus.md`, `docs/ai-history/retired-apps.md`).
- **LiteLLM/litellm-operator**: removed 2026-09-08 when Omniroute took over (`docs/ai-history/retired-apps.md`).
- **n8n, OpenCode (standalone), agent-canvas, cognee, kelos**: removed 2026-08-14. **memini**, **ollama**: archived 2026-08-16. LangFuse/AnythingLLM/Open WebUI/Goose/claude-code: 2026-07-01 (`docs/ai-history/retired-apps.md`).

## Accepted risks

Details: `docs/ai-history/omniroute.md`.

- **`/v1/messages` has no auth**: any pod that can reach Omniroute gets free Claude inference, bypassing the lane policy. Accepted for a single-user lab.
- **`blockedModels` can't be set through the API**, because PATCH strips it. The automated keys have `modelAccessMode: "all"`. Lane isolation relies only on no automated combo containing Claude.
- **`maxWaitMs` is an execution deadline**, not a queue wait; the default is 15s. The `llama-swap` connection's `120000` override (the max) lives **only in Omniroute's DB**, not git. Re-apply it after any data reset, and restart Omniroute after any change.

## Do not relitigate

Details: `docs/ai-history/rejected-decisions.md`.

- **Continue.dev / FIM-only models**: rejected; there was no real consumer.
- **AMD GPU Operator in driver-managed mode**: DKMS conflicts, and its features are Instinct-only. The driverless per-node `DeviceConfig`s for `bigboi-jms-01` and `bee-jms-03` are the approved exception; never widen them to `bee-jms-01`/`-02`.
- **ROCm DKMS**: impossible on Talos's immutable rootfs.
- **Replacing llama-swap with Ollama**: duplicate engine; we'd lose GGUF control.
- **LiteLLM as a gateway**: its features were inert here. (Omniroute as the gateway is adopted, not rejected.)
- **OmniRoute browser-scraping mode**: ToS risk. Only CLIProxyAPI CLI-session reuse is allowed.
- **Kelos, agent-canvas, cognee**: redundant or unused surfaces, stay removed. n8n was revived in `services` (#723) as a Vikunja-webhook → Omniroute-triage orchestrator and removed again 2026-12-21 (operator decision). Its Postgres database/role in CNPG and the Vikunja webhook registration were not cleaned up by that removal.
- **Khoj**: no notes habit; stalled upstream.
- **vLLM**: needs ROCm; no gain on APUs.
- **Moving whisper/piper onto llama-swap's audio tools**: they don't speak Wyoming.
