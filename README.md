# Home Operations

This is how I run my home lab. Kubernetes runs on four Talos machines. Flux reconciles the cluster from Git, and a separate Mac Studio runs local inference. The [platform reference](docs/platform.md) explains what runs where and how to check it live.

| If you want to… | Start here |
| --- | --- |
| Understand the cluster, hardware, or network | [Platform reference](docs/platform.md) |
| Change a cluster app | [Application changes](#application-changes) |
| Work on a Talos machine | [Talos patches](talos/patches/README.md) |
| Work on the inference host | [Mac Studio configuration](macos/README.md) and [operations runbook](docs/runbooks/mac-studio-operations.md) |
| Run inference evaluations | [AI evaluation tooling](tools/ai-eval/README.md) |
| Find a recovery procedure or an old design decision | [Documentation index](docs/README.md) |

## Application changes

Start with the app under [`kubernetes/apps/`](kubernetes/apps/). Follow the surrounding namespace's layout. For a new Helm app, use an `OCIRepository` and reference it with `HelmRelease.spec.chartRef`; see [Omniroute](kubernetes/apps/ai/omniroute/app/) for a release that uses the shared app template. Add the app's Flux Kustomization to the namespace only when you're ready for Flux to manage it.

For secrets, check the path against [`.sops.yaml`](.sops.yaml) before encrypting. Never commit a decrypted file. The [task definitions](.taskfiles/) are the source for local commands; the [workflows](.github/workflows/) show what CI checks.

Build the changed Kustomize entry point before pushing. A successful build checks local composition, not live reconciliation. After the change lands, check the owning Flux Kustomization and, for Helm apps, the HelmRelease conditions.

```sh
kubectl get kustomizations,helmreleases -A
```

For node maintenance, use the repository's Talos tasks and change one node at a time. Wait for the node and etcd to recover before touching the next one.
