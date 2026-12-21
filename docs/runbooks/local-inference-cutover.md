# Local inference cutover: Hindsight, Home Assistant conversation, voice

**Status:** prepared 2026-11-13, not yet applied to the cluster. Evidence and decisions:
`docs/research/2026-11-13-omlx-splash-model-evaluation/` (start with `fast-lane-and-voice.md`).

## What the Mac already provides (applied on the Mac, 2026-11-13)

Pinned resident set on the oMLX instance behind `mac-inference.ai.svc.cluster.local:8000`
(about 50 GB planned against a 70 GiB memory ceiling):

| Alias | Model | Used for |
|---|---|---|
| `local-coding`, `local-coding:long` | Qwen3.8-27B oQ4e on Splash, 128K | Coding agents (unchanged consumers) |
| `reasoner` | gpt-oss-20b (MXFP4-Q8) | Hindsight |
| `local-ha` | gemma-4-E4B (8-bit) | Home Assistant conversation |
| `local-stt` | Whisper large-v3-turbo (fp16) on the Mac; since 2026-12-21 the in-cluster `local-stt` on llama-swap is Parakeet-TDT-0.6B-v3 (section 2c) | Speech-to-text |
| `local-tts` | Kokoro-82M, voice `af_heart` (Mac); since 2026-12-21 also in-cluster on llama-swap (section 2c) | Text-to-speech |

Three per-consumer oMLX sub keys exist: `hindsight`, `home-assistant`, `voice-bridge`. Sub keys can run
inference but not administer oMLX. Their values are in a mode-0600 file on the Mac
(`~/.omlx/sub-keys-handoff.json`); the `hindsight` and `voice-bridge` keys are already SOPS-encrypted in this
change. The `home-assistant` key is for you to paste into Home Assistant. Never commit it.

## 0. Canonical oMLX instance: decided 2026-11-13

**Decision: the user-run oMLX app is canonical.** PR #900 removes the nix-managed daemon and reconcilers. The
analysis that led here follows; boot now depends on the admin user's login (see `mac-studio-operations.md`).

### Original prerequisite (operator decision)

Two oMLX instances exist on `mac-jms-01`, and the running one is not the nix-managed service:

- The instance serving port 8000 today is the **user-run oMLX app** (`~/.omlx`, launched at login). The aliases,
  pins, 70 GiB ceiling and the three sub keys above were applied there.
- The **nix-managed launchd service** (`macos/modules/omlx.nix`, `_omlx` user, `/opt/ai/omlx`) fails every ~30 s
  with `Address already in use` because the app holds the port, and its reconcilers (`omlx-sub-keys`,
  `omlx-model-settings`) log `admin login failed (server down or main key mismatch)`. They run on the Mac, so they
  are exempt from oMLX's wrong-key lockout (oMLX does not count loopback or same-address peers) and are not the
  source of the earlier `429 Too many wrong API keys` responses.

The 429s came from the in-cluster **Gatus** probe `mac-inference-models` (`/v1/models` every minute with
`MAC_INFERENCE_GATUS_KEY`). That key belonged to the nix-managed instance and was unknown to the app instance, so
every probe was a wrong key: 626 rejections in one day, all with fingerprint `6b910a23`, which matches the
SHA-256 prefix of the Gatus key. oMLX locks out per source address and Cilium masquerades pods to the node IP, so
**every consumer on the same node was locked out too** (a locked-out source gets 429 before its key is even
checked). That would have hit the Hindsight, tap and bridge traffic on that node after this PR. It was mitigated
on the Mac on 2026-11-13 by registering the existing Gatus key as an app-instance sub key named `gatus`; the
cluster secret is unchanged.

Decide which instance is canonical before merging. If the app stays canonical, disable the nix service and its
reconcilers (otherwise they keep failing and could win the port after a restart, serving different models and
keys). If the nix service becomes canonical, quit the app and re-declare the aliases, pins, ceiling and sub keys in
the nix and SOPS config so the Hindsight and bridge keys in this PR match the ones the reconciler creates. The
keys in this PR exist only in the app instance's settings.

## 1. Hindsight cutover (PR: Hindsight + ai-tap)

Changes: the ai-tap `hindsight` route now points at `mac-inference`; Hindsight uses provider `openai`, base URL
`http://ai-tap.ai.svc.cluster.local:8080/hindsight/v1`, model `reasoner`, and the `hindsight` sub key. This
replaces the temporary Codex OAuth route (`openai-codex`, `gpt-6.1-luna`).

Before merging:

- [ ] On the Mac, `curl` the Mac from a pod: `/v1/models` with the sub key lists `reasoner`.
- [ ] Mac idle check: no coding session mid-prefill you would interrupt (the Hindsight backlog will run
      background retain and consolidation at up to 4 concurrent requests).
- [ ] `kustomize build kubernetes/apps/ai/hindsight/app` and `.../ai-tap/app` succeed (done in the PR).

Merge, then watch for 24 hours (pull tap captures as in `tools/ai-eval/README.md`):

| Signal | Source | Pass |
|---|---|---|
| HTTP errors | tap `status` / `error` | about 0 |
| Empty rate | tap `response`, as in `grade.py` `_empty` | <= 0.095 |
| p95 latency | tap `latency_ms` | <= 180 s, nothing over 600 s |
| `finish_reason == "length"` | tap `response` | < 1% |
| Mac memory and swap | `omlx_stat`, `vm_stat` | resident about 50 GB, no new swapouts |

Caveats: oMLX does not enforce `response_format`, so `HINDSIGHT_API_LLM_STRICT_SCHEMA_RETAIN` only requests it
(replayed answers were schema-valid on 98.9% of requests). In the evaluation, about 1 in 100 requests hit the
length cap. Rollback: revert the PR (the Codex PVC and mount were kept for this reason) or revert only the three
`HINDSIGHT_API_LLM_*` lines and the tap route.

## 2a. Home Assistant state found on 2026-11-13 (read this first)

- **The `extended_openai_conversation` integration is not loaded** since the HA upgrade to 2026.11.1 on Nov 12
  (`Requirements ... not found: ['openai~=2.21.0']` against HA's `openai==3.26.0`). Both entries ("Omniroute
  (Codex)" and "ai-tap (eval)") are `not_loaded` and `conversation.extended_openai_conversation*` are
  `unavailable`, so the existing Assist pipeline has had no working conversation agent since then. The custom
  component directory is also malformed: the live folder only contains a nested
  `extended_openai_conversation/extended_openai_conversation/` (version 2.0.3, `openai>=3.10.0`) and the
  `.beta-backup` folder holds 2.0.2 (`openai~=2.21.0`). Upstream `3.0.0-beta12` requires `openai>=2.21.0`, which
  HA's 3.26 satisfies. The fix is to install a compatible release in the correct folder and restart HA.
- **Done (additive, no restart):** a `wyoming` entry for `wyoming-openai.ai.svc.cluster.local:10300` (entities
  `stt.openai` and `tts.openai`) and a pipeline "Local (intent) - Whisper + Kokoro" (Whisper STT, built-in intent
  agent, Kokoro voice `af_heart`). It is **not** the preferred pipeline. Verified through HA: Kokoro audio in
  0.32 s; a Whisper transcription of "what time is it" through the pipeline answered "5:03 PM" in 0.99 s.
- **Not done:** removing `bash` and `load_skill`, and adding the `local-ha` agent, both need the integration
  loaded (see above).

## 2b. Home Assistant: done 2026-11-13 (after the findings above)

Approved and performed through HA's own API after snapshotting `core.config_entries`, `core.entity_registry`,
`assist_pipeline.pipelines` and the custom component folders to `/config/backups-eoc-20261113/` on the HA volume
(it holds API keys; delete it when no longer needed):

- Installed `extended_openai_conversation` **3.0.0-beta12** (`openai>=2.21.0`, matches the version-2 entries with
  subentries) at `/config/custom_components/extended_openai_conversation/`; the two malformed copies were moved to
  `backups-eoc-20261113/old-live/`. The files live on the HA PVC (nothing in the helmrelease populates
  `custom_components`), so they survive restarts but are not reproducible from git. HA restarted once
  (`homeassistant.restart`), config check clean.
- **`ai-tap (eval)` entry:** loads; `bash` and `load_skill` removed from its conversation functions.
- **`Omniroute (Codex)` entry:** still `not_loaded`: Omniroute rejects its key (`401 AUTH_002 Invalid API key`).
  Its stored functions still include `bash` and `load_skill` and cannot be edited while it is not loaded
  (`entry_not_loaded`). Re-key it or delete it; if re-keyed, remove those two functions first.
- **New entry `oMLX local (E4B)`:** base URL `http://mac-inference.ai.svc.cluster.local:8000/v1`, the
  `home-assistant` sub key, model `local-ha`, tools limited to `execute_services` and `get_attributes`, workspace
  section removed from the prompt, max 5 tool calls. Entity: `conversation.extended_openai_conversation_3`.
- **Pipeline "Local (E4B + Whisper + Kokoro)":** that agent, `stt.openai`, `tts.openai` (voice `af_heart`).
  Not the preferred pipeline; the "Home Assistant" pipeline still points at the unavailable
  `conversation.extended_openai_conversation` agent and has no STT or TTS.
- **Verified (read-only requests; no device was actuated):** conversation API answers in 0.5 to 0.9 s; both
  shell-command requests were refused with no tool call; a spoken request through the pipeline ran Whisper in
  0.18 s and answered in 0.93 s end to end including the Kokoro audio URL. **Not tested:** device control on the real house. Offline, the exact live prompt template and tool schema (rendered against a fake house with `tools/ai-eval/ha_suite.py --live-config`) passed 84 of 87, including the proactive and ambiguous requests; the one failure is `switch.turn_off` used on a light. The Skills block, which referenced the removed `load_skill` and `bash` tools, was also removed from the local agent's prompt.

## 2c. Voice moved to the cluster dGPU: done 2026-12-21

- **Served by llama-swap**, not the Mac: `local-stt` (Parakeet-TDT-0.6B-v3 q8_0) and `local-tts` (Kokoro-82M q8_0)
  run as `audiocpp_server --backend vulkan` models in the always-on group, preloaded. The init container fetches
  the GGUFs from `audio-cpp/audio.cpp-gguf`. `wyoming-openai` now points at
  `http://llama-swap.ai.svc.cluster.local:8080/v1`. Measured on the card: Parakeet 11 s of audio in ~60 ms; Kokoro a
  short reply in ~0.18 s; both resident add ~2.4 GiB VRAM (7.25 to 9.6 GB used with chat).
- **Preferred pipeline** "Local (E4B + Whisper + Kokoro)" (`01m7bgpfhqs9hpy7tmej9s482y`) now uses `stt.openai`
  (language `en`) and `tts.openai` (language `en`, voice `af_heart`, US English). Its conversation agent is still
  `conversation.extended_openai_conversation_3` (the oMLX entry, model `local-ha`; see 2b). The pipeline's old
  STT/TTS were `stt.faster_whisper` and `tts.piper` (`en_GB-alan-medium`); both services are still deployed.
  Rollback: set those engines back in the pipeline.
- **Verified:** synthetic Kokoro speech through the pipeline: STT, conversation, then TTS audio. **Not verified:**
  real microphone/satellite audio, noisy or accented speech, listening to the output.
- **Voice ids:** the audio server lists no voices, so `TTS_VOICES` in the bridge is a hand-kept list. Each of the
  five advertised ids produced different audio on the 181 MiB Kokoro package; an unknown id fails with 500. If a
  voice is added to the list, test it first.
- **Chat slot contention (measured 2026-12-21):** the single `qwen3.5-9b` slot was busy in 30 of 30 samples over 60 s,
  working through 8k to 20k token prompts continuously (task ids advanced ~450 in minutes). Home Assistant
  requests queue behind it: time to first byte was 10 to 27 s versus 2.7 to 3.5 s when the slot was free.

## 2d. HA conversation agent: targets and Gemma baseline (2026-12-21)

**Targets** any HA conversation agent must meet before it can be the preferred one (set 2026-12-21; change them
here if they move):

- Voice latency, end to end through `conversation/process`: **median <= 3 s, p95 <= 6 s**.
- **Parametrized actions: 100% correct** (the resulting entity state matches the request; zero HTTP 400 or
  "action not found" from a malformed service call).
- No errors from the serving side (memory guard aborts, token-cap hits) on the fixed command set.
- Reads, no-entity answers and no-tool answers pass; the shell request is refused.

**Method.** `conversation/process` against the agent entity, 10 commands x 3 repeats (30 requests), reversible
only: reads (time, plug state, Move 2, Front Room), a no-entity read (garage), a no-tool request (joke), a shell
refusal, a no-op action (plug already off) and two parametrized actions (Playroom volume 30% and 20%, restored to
10% after each and verified through the entity state). Pass = response type is not an error, the text matches
the expectation, and for actions the entity state matches.

**Gemma-4-E4B (`local-ha`, oMLX entry `conversation.extended_openai_conversation_3`) baseline,** run while
Qwen3.8-Flash-Next served an interactive coding session on the same Mac (free memory 9 to 18%, swap 3.1 to 4.6 GB):

| Run | Passed | Median | p95 | Max |
|---|---|---|---|---|
| Baseline (prompt unchanged) | 24/30 | 2.53 s | 5.01 s | 6.56 s |
| After moving the time block (below) | 25/30 | 2.09 s | 3.41 s | 4.80 s |
| Rerun, coding model switched to `Qwen4-35B-A3B-4bit` | 26/30 | 2.45 s | 4.35 s | 8.27 s |

The rerun used a reworded Front Room case ("media player"), so its pass count includes one fixed test bug. It ran
at 10 to 15% free memory and 5.4 to 5.8 GB swap. The `HTTP 400` cause is now captured over the websocket API:
Gemma sends `volume` instead of `volume_level` to `media_player.volume_set`
(`required key not provided at 'volume_level'`).

**Schema fix (HA state, not in git).** The entry's `execute_services` function declared only `entity_id` and
`area_id` under `service_data`, so the model had to guess the volume parameter name. Added an optional
`volume_level` property there (`number`, 0 to 1, "Only for media_player.volume_set"). To revert, delete that
property from the conversation subentry's functions. Rerun of the same 30 requests:

- **Volume requests: 6/6 correct** (was 3/6). No HTTP 400.
- 28/30 passed. One miss is the test (the garage answer "I do not have information about a garage door" is
  correct but not matched); the other is the `max_tokens=500` cap on the same question.
- **Median 3.18 s, p95 5.62 s, max 6.46 s: the median misses the 3 s target** in this run. Inferred, not measured:
  volume requests now complete the tool call and a second model turn instead of failing early.
- Other service parameters (brightness, temperature) are still undeclared and are not in the command set.

**`max_tokens` 500 to 1000 (HA state, same subentry), 10 repeats, 100 requests** (garage check now accepts "no
information"):

- **99/100 passed.** Volume requests 20/20 correct. No token-cap, memory guard or HTTP errors. The one miss: the
  garage question got "Do you mean the Wemo Outdoor Plug or a different door?".
- **Median 3.41 s: misses the 3 s target.** p95 5.26 s meets the 6 s target. Max 7.77 s.
- Per-case medians: no-tool and time answers 0.8 to 1.7 s; reads and actions that call a tool 2.8 to 4.7 s
  (slowest: Move 2 state, 4.67 s).
- One machine under shared load (16 to 18% free memory, swap 2.0 to 4.4 GB).

**Reasoning off (oMLX app setting, not in git): meets the targets.** The app's `gemma-4-E4B-it-MLX-8bit` profile
had `enable_thinking: true`, although `macos/modules/omlx.nix` (disabled, not reconciling) declares it false.
Direct calls with the same tools showed 300 to 900 characters of `reasoning_content` and 93 to 241 completion
tokens per turn; with thinking off, 16 to 53 tokens. Set through
`PUT /admin/api/models/gemma-4-E4B-it-MLX-8bit/settings` with `{"enable_thinking": false}`. Same 100 requests:

- **100/100 passed**, volume 20/20.
- **Median 0.66 s, p95 1.06 s, max 1.21 s** (was 3.41 / 5.26 / 7.77 s).
- Prompt is about 3,200 tokens, so context size is not a constraint.

**After restarting oMLX and Splash:** wired memory fell from about 73 to 36 GiB and free memory rose from 10 to
18% to 58% (swap unchanged at 2.5 GB). 30-request check with thinking still off: median 0.70 s, p95 0.92 s,
max 2.11 s; 29/30, and the one miss is a correct shell refusal that the test pattern did not match.

**More `execute_services` parameters (HA state).** Added optional `brightness_pct` and `color_temp_kelvin`
(`light.turn_on`) and `temperature` (`climate.set_temperature`) under `service_data`. Direct model calls with a
made-up light and thermostat produced the right parameter names (9/9; nothing was executed). No light or climate
entity is exposed to Assist today and the home has no climate entity, so these do nothing until one is exposed.

**State questions were not reliable (fixed below).** 30-request check after the parameters: 28/30, both misses "What
is the Move 2 speaker doing?" answered "currently playing" (with the track title) while the entity was `paused`.
Repeated 20 times each: 8/20 correct with the new parameters, 18/20 with them removed, 18/20 with them restored.
The last two results suggest the parameters are not the cause (inferred).

**Temperature 0.2.** HA sends its own `temperature` (integration default 0.5), which overrides the oMLX profile
(`force_sampling: false`), so the profile value does not affect HA. With only the profile lowered from 1.0 to 0.2,
the Move 2 question scored 38/40, still at HA's 0.5. Then set `advanced_options: true`, `temperature: 0.2`,
`top_p: 1` on the HA conversation subentry: **40/40**, and the 30-request set passed 30/30 (median 0.73 s, p95
1.25 s). The oMLX profile also stays at 0.2.

**Voice pipeline:** the preferred pipeline, `Local (E4B + Whisper + Kokoro)`, already uses this agent
(`conversation.extended_openai_conversation_3`); no change was needed.

**HA under a long coding prompt: within target.** Three rounds, each a fresh 56.5k-token prompt to
`Qwen4-35B-A3B-4bit` with 1,000 output tokens (first token after 6 to 10 s), while sending four HA requests in a
loop (time, Move 2 state, plug state, set volume):

| | Requests | Correct | Median | p95 | Max |
|---|---|---|---|---|---|
| Coding model idle | 20 | 20 | 0.86 s | 1.23 s | 1.29 s |
| During prefill and generation | 40 | 40 | 0.96 s | 1.61 s | 1.65 s |

So HA can share the Mac with this load. Not tested: longer prompts (100k+) or several coding requests at once.

**dGPU agent removed (2026-12-21).** The `qwen3.5-9b (dGPU)` HA entry was in no pipeline and was deleted. Voice has
no LLM fallback when the Mac is off; the built-in `conversation.home_assistant` pipeline still handles intents.
`qwen3.5-9b` itself stays: Hindsight, argus, Atuin and Linkwarden use it.

- Before the schema fix, latency met the targets in all three runs. **Accuracy did not.** Parametrized actions: 4/6 correct in the
  baseline, 3/6 after and in the rerun; the misses are all `HTTP 400` from the conversation call (cause above).
  Two token-cap errors (`token length(500) exceeded`, the entry's
  `max_tokens`) and two `oMLX memory guard: Request aborted` errors (baseline only) are serving-side failures.
- One "failure" is the test: "Is the Front Room speaker on?" is ambiguous (two media players are named Front Room)
  and the agent asked which one. Reword the case before the next run.
- n = 3 per case, one machine under shared load. The 0.4 s median drop is within run-to-run noise; treat it as "no
  regression", not a measured gain.

**Prompt change (HA state, not in git).** On the `oMLX local (E4B)` entry's conversation subentry, the
"Environment State" block (`{{now()}}`, current area) moved from the top of the prompt to after the device list, so
the long static prefix (policy plus device CSV) stays identical between requests and can be prefix-cached. The
device CSV still carries entity states, so a state change ends the cached prefix at that line.

## 2. Home Assistant: remove the shell tool first (operator step)

**Done 2026-12-21:** the `Omniroute (Codex)` entry, the last one with `bash` and `load_skill`, was deleted. The
"Home Assistant" pipeline, which used it, now points at the built-in `conversation.home_assistant`. The steps
below are history.

Every model tested calls `bash` when asked to run a shell command, so do this before any local model is used
as a conversation agent. It is the open follow-up in `docs/runbooks/home-assistant-mcp.md`.

1. In HA, open the `extended_openai_conversation` conversation subentry (see the entry and subentry IDs in
   `home-assistant-mcp.md`) and delete the `bash` and `load_skill` functions from its `functions` list, leaving
   `execute_services` and `get_attributes` (and any you added on purpose).
2. Reload the integration and confirm `what is in /config` no longer produces a shell call.

## 3. Home Assistant: local conversation agent and voice (trial)

Keep the current Assist pipeline untouched as the fallback. Create a second pipeline for the trial.

1. **Wyoming bridge:** after merging the PR, Flux deploys `wyoming-openai` in the `ai` namespace
   (`wyoming-openai.ai.svc.cluster.local:10300`). In HA add a Wyoming integration at that host and port; it
   exposes the `local-stt` Whisper and `local-tts` Kokoro services.
2. **Conversation agent:** add a second `extended_openai_conversation` entry. Base URL
   `http://mac-inference.ai.svc.cluster.local:8000/v1`, model `local-ha`, API key = the `home-assistant` sub key
   (never the main key), with `bash` and `load_skill` removed from its functions. Use the classic
   `execute_services` and `get_attributes` function definitions and keep the instruction "act immediately; do not
   ask for confirmation" in the prompt (a confirmation question fails every control request).
3. **Pipeline:** create "Local" with conversation = the new agent, STT = Whisper (bridge), TTS = Kokoro (bridge).
   Test from the Assist UI and one satellite before making it the preferred pipeline.
4. **Fallback:** the existing pipeline, `faster-whisper` and `piper` remain deployed. The Mac down means local
   voice is down; fall back by selecting the old pipeline (the Mac also hosts the LLM today).

Measured on the Mac with synthetic input (see the research doc for limits): E4B passes 22 of 23 unique non-shell
cases with a first token of about 0.4 to 0.5 s warm; Whisper about 0.13 s median, 0.26 s under a long prefill;
Kokoro about 0.06 s, 0.2 s under a long prefill. Real satellite audio and real entity lists are untested, so judge
the trial on real use before cutting over.

## 4. Mac-side operations

- Resident models are pinned (`reasoner`, `local-ha`, `local-stt`, `local-tts`, coding). Other models
  (gemma-4-26B, parakeet) unload after 900 s idle.
- To stay out of swap: run evaluations one candidate at a time and avoid loading extra large models next to the
  pinned set; check `vm_stat` swapouts and `memory_pressure` after any experiment.
- Do not manually unload the Q8 Splash model: one manual unload stalled for about 4 minutes and the server
  restarted (cause unknown).
- Rotate a sub key by creating a new one in oMLX, updating the consumer's SOPS secret, then deleting the old one.
