# Glossary

Domain language for the home-ops AI stack. Terms only; no implementation detail.

**Automated consumer**
A workload that calls a model without a human in the loop (for example Hindsight, Argus, Linkwarden auto-tagging, Home Assistant voice).

**Interactive use**
A human driving a model from a coding or chat session. Distinct from an automated consumer.

**Interactive lane**
The path interactive use takes to a model. Today it is the Mac Studio coding agent (t3.codes via omp-t3 to OMP), which also fronts Codex and Claude OAuth sessions. It is a lab-hosted client, not lab-served weights, and is outside this repo's scope until deliberately retired.

**Third-party model**
Any model whose weights are served outside the lab (Anthropic, OpenAI/Codex), however it is reached. The goal is zero third-party models in this repo.

**Lab-served weights**
Model weights loaded and executed on lab hardware (the Mac Studio's oMLX, `llama-swap`). Internal-only means every model call resolves to lab-served weights.

**Lab-hosted client**
A client program running on lab hardware. It is not internal-only if it forwards to third-party models.

**Internal-only**
The end state for this repo: no automated consumer and no gateway route depends on a third-party model. The interactive lane is excluded until the operator retires its OAuth legs.

**Replacement bar**
The written, per-consumer threshold a local model must clear on replayed real traffic (schema validity, tool-call correctness, latency) before it replaces a third-party model for that consumer.

**Eval corpus**
Private captured real traffic used to replay candidate models against a consumer.

**Gateway**
Omniroute, the single OpenAI-compatible entry point automated consumers use.

**Combo**
A named model alias on the gateway that fans out to one or more models.

**Inference key**
A per-consumer credential for the gateway or for the Mac inference host.

**Autonomy level**
How far an agent may act on its own: 1 triage only, 2 proposes changes for human merge, 3 acts within a whitelist of remediations, 4 full self-healing.

**Remediation whitelist**
The explicit, short list of actions an agent at autonomy level 3 may perform without a human.

**Remediation executor**
The allow-list service an agent calls to perform a remediation. The agent never holds direct cluster write rights; the executor enforces the whitelist and exclusion list, rate-limits, and records each action before it runs.

**Playbook menu**
The fixed set of deterministic remediations a model may choose between at autonomy level 3. The model selects; it does not author.

**Exclusion list**
Actions an agent may never take at any autonomy level, whatever the signal (node mutation, reboot, reset, power, concurrent node-mutating work).
