# Home-ops documentation

Start with the [platform reference](platform.md) for current deployment and hardware evidence. The rest of the docs separate operating procedures from records of past work.

## Run the lab

| Task | Guide |
| --- | --- |
| Operate the Mac Studio | [Mac Studio operations](runbooks/mac-studio-operations.md) |
| Recover Flux and CloudNativePG | [Flux and CNPG recovery](runbooks/2026-10-23-flux-cnpg-recovery.md) |
| Move a node-local volume | [Persistent volume migration](runbooks/pv-node-migration.md) |
| Understand ingress authentication | [Authentication architecture](runbooks/authentication-architecture.md) |
| Diagnose Tetragon | [Tetragon operations](runbooks/tetragon-operations.md) |
| Find another procedure or baseline | [Runbooks](runbooks/) |

Check the linked manifests or current resources before running a dated procedure. A command recorded during a recovery may assume the state of that incident.

## Find past decisions

- [AI stack history](ai-history/README.md) records prior components and decisions.
- [Research](research/) contains measurements and evaluations taken under specific configurations.
- [Handoffs](handoffs/), [implementation plans](superpowers/plans/), and [design specs](superpowers/specs/) record work as it was proposed or handed off.
- [Repository plans](../plans/), [older operations notes](../claudedocs/), and [historical ledgers and handoffs](../thoughts/) are records, not a deployment inventory.

Use historical docs to understand why something changed. Use the platform reference and manifests to find what is in use now.
