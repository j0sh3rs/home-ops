# Platform reference

## Hardware

The roles and machine settings are in [`talos/talconfig.yaml`](../talos/talconfig.yaml). Installed RAM below is the operator-confirmed hardware inventory. Kubernetes reports memory visible to the OS, not the installed total; GPU memory reservations reduce what the OS sees. Planned GPU allocation changes are not reflected here.

| Node | Role | Installed RAM | Kubernetes capacity (GiB, rounded) |
| --- | --- | ---: | ---: |
| `bee-jms-01` | Control plane | 32 GB | 28 |
| `bee-jms-02` | Control plane | 32 GB | 28 |
| `bee-jms-03` | Control plane | 64 GB | 47 |
| `bigboi-jms-01` | Worker | 32 GB | 31 |

The `amd.com/gpu.vram` label is unreliable on the APU nodes (live 2026-11-29: bee-jms-01/-02 report 128G, bee-jms-03 reports none); dedicated VRAM is the BIOS UMA allocation of 3/3/16 GiB, per the [APU light inference tier spec](superpowers/specs/2026-08-16-apu-light-inference-tier-design.md).

```bash
kubectl get nodes -o custom-columns=NAME:.metadata.name,OS:.status.nodeInfo.osImage,MEMORY:.status.capacity.memory
```

The Mac Studio is managed separately from Talos. See the [nix-darwin configuration](../macos/) and [Mac Studio operations](runbooks/mac-studio-operations.md).

## GitOps

The [Flux instance](../kubernetes/apps/flux-system/flux-instance/app/) defines repository sync. [Cluster manifests](../kubernetes/flux/) and [app manifests](../kubernetes/apps/) describe desired state. A manifest on disk doesn't tell you that a release is healthy.

The live HelmRelease inventory includes Cilium, OpenEBS, Tetragon, and VPA in `kube-system`; CloudNativePG and Dragonfly in `databases`; and Grafana Operator, Vector, and VictoriaMetrics Operator in `monitoring`. Check the cluster for the full list and current conditions:

```mermaid
flowchart LR
    Git[Git repository] --> Sync[Flux repository sync]
    Sync --> KS[Flux Kustomizations]
    KS --> HR[HelmReleases]
    KS --> Resources[Plain Kubernetes resources]
    OCI[OCI chart source] --> HR
    HR --> Resources
```

```sh
kubectl get kustomizations,helmreleases -A
```

## Storage

`kubectl get storageclass` reports `openebs-hostpath` as the default, alongside `openebs-hostpath-fast` and `nfs-client`. OpenEBS local volumes are tied to a node; use the [volume migration runbook](runbooks/pv-node-migration.md) before moving a workload that depends on one. Check the PVC's actual storage class rather than assuming it uses today's default.

```sh
kubectl get storageclass
kubectl get pvc -A
```

## Network entry points

The [network namespace](../kubernetes/apps/network/) holds Cloudflare Tunnel, DNS, and the two Traefik deployments. The [tunnel's declared origin](../kubernetes/apps/network/cloudflared/app/helmrelease.yaml) is external Traefik. Both gateways appeared as programmed in `kubectl get gateways -A`. Follow the `parentRefs` on a service's HTTPRoute to see which gateway serves it; don't infer exposure from the hostname alone.

```mermaid
flowchart LR
    Internet[Public client] --> Tunnel[Cloudflare Tunnel]
    Tunnel --> External[External Traefik gateway]
    LAN[LAN client] --> Internal[Internal Traefik gateway]
    External --> Routes[HTTPRoutes attached to each gateway]
    Internal --> Routes
    Routes --> Services[Kubernetes Services]
```

## Inference

The [AI namespace](../kubernetes/apps/ai/) contains Omniroute and both llama-swap releases. The model catalogs live with [llama-swap](../kubernetes/apps/ai/llama-swap/app/configmap.yaml) and [llama-swap-apu](../kubernetes/apps/ai/llama-swap-apu/app/configmap.yaml). For the Mac-hosted runtimes, use the [Mac Studio operations runbook](runbooks/mac-studio-operations.md). Check the active provider and model before treating a benchmark or cutover note as the routing source of truth.
