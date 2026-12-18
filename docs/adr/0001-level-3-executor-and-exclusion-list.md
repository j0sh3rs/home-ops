# Level 3 autonomy runs through a server-side executor with a machine-enforced exclusion list

Agents that remediate the cluster (starting with Argus) never hold direct write rights. They pick from a fixed playbook menu and call an allow-list executor, which enforces the whitelist (restart pod, force-reconcile, suspend/resume HelmRelease), refuses the exclusion list (nodes, Talos, any concurrent mutating action, and the protected set: Argus, the executor, Omniroute, llama-swap, Flux), rate-limits, and records each action to Hindsight and Discord before it runs. We chose this over giving Argus's ServiceAccount write verbs because the quorum-safety rules in `CLAUDE.md` are prose for humans; a confused or prompt-injected agent would otherwise walk into the documented 3-to-2 etcd scenario.

## Considered Options

- Argus ServiceAccount with direct write verbs: rejected; the model's prompt becomes the only guard.
- Model authors the remediation: rejected for now; needs an eval bar stricter than schema validity because a bad remediation acts. Revisit once the Argus replay bar is defined.

## Consequences

Level 3 mostly acts on crash-looping app pods in `ai` and `services`. Force-reconcile adds little over Flux's own interval. The value is the executor, which later levels reuse.
