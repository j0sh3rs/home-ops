# age 1.4.0 Post-Quantum Key Rotation

age v1.4.0 (released 2026-12-01) responds to revised quantum-cryptanalysis
timelines: X25519-based keys are no longer considered durable. `age-keygen`
now defaults to post-quantum keys, `age` warns on any legacy non-PQ key use,
and **future versions will block legacy encryption entirely**. Files
encrypted only to legacy recipients must be re-encrypted to PQ keys.

References:
- Release notes: https://github.com/FiloSottile/age/releases/tag/v1.4.0
- Migration guidance: https://age-encryption.org/pq-warning

Status: **PLAN — not yet executed.** Execute phases only after review.

## 1. Inventory

| Item | Value | Where |
|------|-------|-------|
| Dev age binary | 1.4.0 (mise `aqua:FiloSottile/age`) | `.mise.toml` — already current, no action |
| Dev sops binary | 3.13.3 (mise `aqua:getsops/sops`) | `.mise.toml` — PQ round-trip verified 2026-12-01 |
| Master private key | `AGE-SECRET-KEY-1…` (legacy) | repo root `age.key` (gitignored, mise `SOPS_AGE_KEY_FILE`) |
| Master recipient | `age1qwwzsz6z2mmu6hpmjt2he7nepmnhutmhehvkva7l5zy5xzf08d5s5n4d6n` | 69 `*.sops.yaml` files (75 recipient lines; 1 file additionally co-received by the mac key) |
| Mac private key | separate key, legacy | `mac-jms-01:/var/lib/sops-nix/key.txt` (sops-nix darwin, `macos/modules/base.nix:63`) |
| Mac recipient | `age1hua5s0wwmnysukxmtxkfepwcuzsc08kjmpn9pjjpwaka0lzvydwswlgq0j` | `macos/secrets/mac-jms-01.sops.yaml` (also a co-recipient in the `macos/secrets/` rule) |
| `sops-age` secret (flux-system) | rendered from the **first** identity of `age.key` | `templates/config/kubernetes/components/common/sops-age.sops.yaml.j2` → `kubernetes/components/common/sops-age.sops.yaml` → applied to `flux-system` by `scripts/bootstrap-apps.sh` (bootstrap only — not GitOps-managed) |
| `sops-age` consumer | Flux only: root Kustomization, `cluster-meta`, `cluster-apps`, every per-app Kustomization | no CI workflow uses a sops key (no `SOPS_AGE_KEY_FILE` in `.github/workflows`) |
| Talos | decrypted at render time via `age.key` (no sops-nix on nodes) | `talos/*.sops.yaml`, `talos/talsecret.sops.yaml`, `talos/patches/controller/machine-etcd-encryption.sops.yaml` |
| Mac keygen docs | unpinned `sudo nix shell nixpkgs#age -c age-keygen` | `docs/runbooks/mac-studio-bringup.md:112` — update note in Phase B |

`.sops.yaml` creation rules (single source of truth for recipients):

| Rule (`path_regex`) | Recipients |
|---------------------|------------|
| `macos/secrets/.*\.sops\.ya?ml` | master + mac |
| `talos/.*\.sops\.ya?ml`, `talos/clusterconfig/.*` | master |
| `(bootstrap\|kubernetes\|archive)/.*\.sops\.ya?ml` | master |

PQ detection (for verification): PQ recipients start `age1pq1…`, PQ private
keys `AGE-SECRET-KEY-PQ-1…`. Legacy: `age1…` (single internal `1`),
`AGE-SECRET-KEY-1…`.

## 2. Pre-flight

- [ ] Confirm toolchain versions (all run from the repo root, mise-activated):
  ```bash
  age --version   # expect v1.4.0
  sops --version  # expect 3.13.3
  ```
- [ ] PQ round-trip test with a throwaway key (proves sops 3.13.3 handles
  `age1pq1…`; already verified once on 2026-12-01, re-run cheaply):
  ```bash
  cd /tmp && age-keygen -o pqtest.key 2>pq.stderr && \
  PUB=$(awk '/Public key/{print $3}' pq.stderr) && \
  echo "x: 1" > pqtest.yaml && \
  SOPS_AGE_KEY_FILE=pqtest.key sops encrypt --age "$PUB" pqtest.yaml > pqtest.enc.yaml && \
  SOPS_AGE_KEY_FILE=pqtest.key sops decrypt pqtest.enc.yaml && \
  rm -f pqtest.* pq.stderr
  # expect: x: 1
  ```
- [ ] Backup **both** private keys to the password manager (master from
  `age.key`, mac key via `ssh mac-jms-01 sudo cat /var/lib/sops-nix/key.txt`):
  losing a key = permanent loss of every file encrypted only to it.
- [ ] `git status` clean; note current file count:
  ```bash
  grep -rl "recipient: age1" --include="*.sops.yaml" . | wc -l  # expect 69
  ```

## 3. Phase A — shared master key

Strategy: add the new PQ recipient **alongside** the legacy one, re-encrypt
(so both stanzas exist and both keys still work), sync the stale render
template, order `age.key` with PQ **first** (the `sops-age` secret is
rendered from the first identity only). Publish the dual-recipient commit and
verify Flux reconciled that exact revision while the cluster still holds the
legacy key; then switch the cluster secret to the PQ-only one and gate on
**all Flux Kustomizations reconciling `Ready`**. Only after that gate is the
legacy recipient removed. Repo files and the cluster key never sit in a state
where one cannot decrypt the other.

### A1. Generate the new PQ master key

```bash
# *.key does not match age.key.new — make sure the new private key can't be committed
grep -qxF '*.key.new' .gitignore || echo '*.key.new' >> .gitignore
age-keygen -o age.key.new 2>age.key.new.pub   # PQ is the 1.4.0 default
cat age.key.new.pub                            # Public key: age1pq1… (record it)
```
New private key = `AGE-SECRET-KEY-PQ-1…` in `age.key.new`. Do **not** delete
the old `age.key` yet.

### A2. Add the new recipient to `.sops.yaml`; delete the stale render template

**Template first.** `makejinja.toml` renders `templates/config/` over the repo
root with `force = true`, and `templates/config/.sops.yaml.j2` is stale (2
rules / one recipient, vs. the live 4-rule `.sops.yaml` with the mac
recipient) — it would clobber the live `.sops.yaml` on the next
`task :configure`. Delete it:

```bash
git rm templates/config/.sops.yaml.j2
```

Then append the new PQ public key to the `age:` value of every rule in
`.sops.yaml` (keep the legacy recipients): `macos/secrets/` →
`master,mac,newPQ`; the other three → `master,newPQ`.

### A3. Re-encrypt all files to both master recipients

```bash
sops updatekeys -y $(grep -rl "recipient: age1" --include="*.sops.yaml" .)
```
`updatekeys` re-encrypts using `.sops.yaml` without decrypting to disk.
Result: each affected file carries **both** the legacy and the new master
stanza.

```bash
task sops:verify    # MUST show all encrypted
git diff --stat     # only *.sops.yaml changed (commit happens in A6)
```

### A4. Update the local key file (PQ first)

Write `age.key` with the **PQ line first**, then the legacy line.
`templates/scripts/plugin.py` (`age_key()`) renders only the **first**
identity into the `sops-age` secret — the order is not cosmetic, it decides
which key Flux holds. Local decrypt works with either line.

**Patch the plugin regex first** — the original `AGE-SECRET-KEY-[\w]+`
pattern stops at the inner `-` of a PQ key and would render the 17-char
truncation `AGE-SECRET-KEY-PQ` into the secret. Line 38:

```python
key_match = re.search(r"(AGE-SECRET-KEY-(?:PQ-)?[\w]+)", file_content)
```
Works for both X25519 and PQ keys, either key order.

### A5. Verify decrypt with the new key only (local, pre-publish)

```bash
grep "AGE-SECRET-KEY-PQ" age.key > /tmp/newonly.key
SOPS_AGE_KEY_FILE=/tmp/newonly.key sops -d talos/talsecret.sops.yaml >/dev/null   # sample 1
SOPS_AGE_KEY_FILE=/tmp/newonly.key sops -d kubernetes/apps/databases/cloudnative-pg/app/secret.sops.yaml >/dev/null
rm /tmp/newonly.key
```

### A6. Re-render the `sops-age` secret, publish the dual-recipient commit

The `sops-age` secret in `flux-system` is the only cluster-side sops
consumer: the Flux root Kustomization, `cluster-meta`, `cluster-apps` and
every per-app Kustomization decrypt with it. No CI workflow uses a sops key.
It is **not** GitOps-managed — `scripts/bootstrap-apps.sh` seeds it
out-of-band at cluster bootstrap only; the repo file is re-rendered here.

```bash
# task configure needs machine-local cluster.yaml / nodes.yaml /
# cloudflare-tunnel.json (gitignored). If they are missing in this checkout,
# do NOT run task init — it renders every template from the .sample.yaml
# defaults and clobbers the rendered tree. Update the sops-age secret
# surgically instead (it is the only template that uses age_key()):
# Plaintext lives only in memory. Ciphertext is staged to a temp file with a
# .yaml name (sops infers the store from the extension — a .tmp name is
# parsed as JSON and breaks), and the live file is replaced only after the
# decrypt gate passes. `SOPS_INPUT`/`SOPS_OUTPUT` pin the store for the
# /dev/stdin path, which sops otherwise infers inconsistently.
file=kubernetes/components/common/sops-age.sops.yaml
enc=/tmp/sops-age-render.yaml
rendered=$(SOPS_AGE_KEY_FILE=$PWD/age.key sops -d "$file" \
  | sed -E "s/age\.agekey: .*/age.agekey: $(grep 'AGE-SECRET-KEY-PQ' age.key)/")
printf '%s\n' "$rendered" \
  | SOPS_AGE_KEY_FILE=$PWD/age.key SOPS_INPUT=yaml SOPS_OUTPUT=yaml \
    sops --filename-override "$file" --encrypt /dev/stdin > "$enc"
[ "$(SOPS_AGE_KEY_FILE=$PWD/age.key sops -d "$enc" | sed -n 's/^  age.agekey: //p')" \
    = "$(grep 'AGE-SECRET-KEY-PQ' age.key)" ] \
  || { rm -f "$enc"; echo "gate failed — $file untouched"; exit 1; }
# Gate compares in memory (key never printed): staged file must decrypt to
# exactly the PQ key in age.key. If it fails, $file is never touched.
mv -f "$enc" "$file"
# (if cluster.yaml/nodes.yaml/cloudflare-tunnel.json exist, `task configure`
#  is fine — the regex patch above makes it render the PQ key)
git diff --stat     # expect: *.sops.yaml + .gitignore + .sops.yaml + plugin.py + deleted template
git add -u    # stage the changed tracked sops/config files; untracked keys stay out
git commit -m "sops: add PQ master recipient"
git push
```
Talos node key and mac key: untouched in this step.

### A7. Verify Flux reconciled that exact revision (legacy key still live)

```bash
git rev-parse HEAD
kubectl -n flux-system get gitrepositories \
  -o jsonpath='{range .items[*]}{.metadata.name}: {.status.artifact.revision}{"\n"}{end}'
kubectl get kustomizations -A
```
The cluster secret still holds the **legacy** key and every file still
carries a legacy stanza, so this proves the push/pipeline is healthy before
any key switch. Gate condition: the GitRepository artifact revision matches
the pushed SHA and every Kustomization reconciles `Ready=True`.

### A8. Switch the live identity to PQ-only, then gate (must pass before A9)

```bash
sops exec-file kubernetes/components/common/sops-age.sops.yaml \
  "kubectl -n flux-system apply --server-side --filename {}"
kubectl annotate kustomization -A -p reconcile.fluxcd.io/force="$(date +%s)" --overwrite
kubectl get kustomizations -A
```
`sops exec-file` decrypts to a temp file and substitutes its path at `{}`
(same pattern as `scripts/bootstrap-apps.sh`) — it does **not** pipe to
stdin. The secret now holds only the PQ key and the force-reconcile makes
every Kustomization decrypt through the PQ path immediately. **Gate:** every
Kustomization reconciles `Ready=True` with no requeue growth over ~2 cycles.
If it fails: swap `age.key` back to legacy-first, `task :configure`,
commit + push, re-apply the secret, force-reconcile again — the dual stanzas
make this a full rollback at any time before A9.

### A9. Remove the legacy master recipient (point of no return)

From every `age:` value in `.sops.yaml`, drop `age1qwwzsz6z2…`; keep the mac key in
the `macos/secrets/` rule. Then:

```bash
sops updatekeys -y $(grep -rl "recipient: age1" --include="*.sops.yaml" .)
grep -r "age1qwwzsz6z2" --include="*.sops.yaml" .    # expect: no matches
git add -u
git commit -m "sops: rotate master key to post-quantum"
git push
kubectl get kustomizations -A    # all Ready=True again
```

### A10. Full verification, then retire the old private key

```bash
# every file must decrypt with the PQ-only key
grep "AGE-SECRET-KEY-PQ" age.key > /tmp/newonly.key
for f in $(grep -rl "recipient: age1" --include="*.sops.yaml" .); do
  SOPS_AGE_KEY_FILE=/tmp/newonly.key sops -d "$f" >/dev/null || echo "FAIL: $f"
done
rm /tmp/newonly.key
```
Then remove the legacy `AGE-SECRET-KEY-1…` line from `age.key`
(password-manager backup remains). The `sops-age` secret already holds only
the PQ key (PQ was first in `age.key`), so no re-render or re-apply is
needed; re-run the A9 `kubectl get kustomizations -A` check as the final
gate.

## 4. Phase B — mac-jms-01 host key

Same two-phase shape, scoped to the mac key and `macos/secrets/`.

- [ ] **B1.** Generate a PQ mac key: `age-keygen -o mac.key.new 2>mac.key.new.pub`
- [ ] **B2.** In `.sops.yaml`, `macos/secrets/` rule → `newPQmaster,mac,macNewPQ`.
- [ ] **B3.** Re-encrypt the affected file(s):
      ```bash
      sops updatekeys -y macos/secrets/mac-jms-01.sops.yaml
      ```
- [ ] **B4.** Deploy new mac key alongside old:
      ```bash
      ssh mac-jms-01 'sudo cp /var/lib/sops-nix/key.txt /var/lib/sops-nix/key.txt.bak-legacy'
      ssh mac-jms-01 'sudo sh -c "cat >> /var/lib/sops-nix/key.txt"' < mac.key.new
      ```
      Verify on the mac: decrypt `macos/secrets/mac-jms-01.sops.yaml` with a
      mac-key file containing **only** the new PQ line (e.g. copy the file
      over and `age -d` a stanza, or `sops -d` on the mac with a temp key
      file). Also confirm sops-nix activation still works
      (`sudo nixos-rebuild`-equivalent darwin apply, or at minimum that the
      mac can pull/decrypt its secrets).
- [ ] **B5.** Remove legacy mac recipient from the rule; `sops updatekeys -y`
      on `macos/secrets/`; `grep -r age1hua5s0ww` → no matches; `git add -u && git commit`.
- [ ] **B6.** Drop the legacy line on the mac:
      `sudo sed -i '' '/^AGE-SECRET-KEY-1/d' /var/lib/sops-nix/key.txt`,
      `chmod 600`, re-verify decrypt on the mac with only the PQ key.
      Backup `key.txt.bak-legacy` to the password manager, then delete it
      from the mac.
- [ ] **B7.** Confirm local `age.key` needs no change. It holds only the
      master key (verified 2026-12-02: one secret line, no mac key line).
      If yours also holds the legacy mac key line, drop it after B6:
      ```bash
      grep -c "^AGE-SECRET-KEY" age.key   # expect 1 (master only)
      ```
- [ ] **B8.** Update `docs/runbooks/mac-studio-bringup.md` §8: note that
      age-keygen ≥ 1.4.0 produces PQ keys by default and that the sops-nix
      key file now holds an `AGE-SECRET-KEY-PQ-1…` line; prefer a pinned age
      version over the unpinned `nix shell nixpkgs#age`.

## 5. Verification (end state)

```bash
# 1. No legacy recipients anywhere
grep -rE "age1qwwzsz6z2|age1hua5s0ww" --include="*.sops.yaml" .   # no matches
for f in $(grep -rl "recipient: age1" --include="*.sops.yaml" .); do sops filestatus "$f"; done | sort | uniq -c   # expect only "encrypted"
# 2. Every file decrypts with PQ-only key
grep "AGE-SECRET-KEY-PQ" age.key > /tmp/pq.key
for f in $(grep -rl "recipient: age1" --include="*.sops.yaml" .); do
  SOPS_AGE_KEY_FILE=/tmp/pq.key sops -d "$f" >/dev/null || echo "FAIL: $f"
done; rm /tmp/pq.key
# 3. Every recipient is PQ
grep -rh "recipient: age1" --include="*.sops.yaml" . | grep -vc "recipient: age1pq1"  # expect 0
# 4. age key file is PQ-only
grep -c "^AGE-SECRET-KEY-PQ" age.key   # = number of keys, no legacy lines
# 5. Flux: kubectl get kustomizations -A → all Ready=True (no CI sops consumers)
# 6. Mac: /var/lib/sops-nix/key.txt contains only the PQ line; mac secrets decrypt
```

Expected age behavior note: any transient use of legacy keys now prints
`warning: the encrypted file could be decrypted by a future quantum
computer`. This is informational; set `AGE_PQC_WARNINGS=VERBOSE` only while
debugging. Do **not** set `AGE_PQC_REQUIRED=YES` globally until every
consumer is PQ-only (it would block decryption of anything still legacy).

## 6. Rollback

**Point of no return:** A9 / B5 — removing the legacy recipient and running
`updatekeys`. After that, files are decryptable *only* with the new PQ key.

Rollback A — before A9 (dual stanzas still present; cheap):

1. Re-render the `sops-age` secret to the legacy key — `task :configure` if the machine-local template inputs exist, otherwise the A6 pipeline with the value anchored to the legacy line (`$exp` differs; the legacy key is picked by whole-line pattern, so `age.key` line order does not matter):
   ```bash
   file=kubernetes/components/common/sops-age.sops.yaml
   enc=/tmp/sops-age-render.yaml
   exp=$(grep -x 'AGE-SECRET-KEY-[A-Z0-9]*' age.key)   # the legacy X25519 key, order-independent
   rendered=$(SOPS_AGE_KEY_FILE=$PWD/age.key sops -d "$file" | sed -E "s/age\.agekey: .*/age.agekey: $exp/")
   printf '%s\n' "$rendered" \
     | SOPS_AGE_KEY_FILE=$PWD/age.key SOPS_INPUT=yaml SOPS_OUTPUT=yaml \
       sops --filename-override "$file" --encrypt /dev/stdin > "$enc"
   [ "$(SOPS_AGE_KEY_FILE=$PWD/age.key sops -d "$enc" | sed -n 's/^  age.agekey: //p')" = "$exp" ] \
     || { rm -f "$enc"; echo "gate failed — $file untouched"; exit 1; }
   mv -f "$enc" "$file"
   ```
2. `git add -u && git commit -m "sops: render sops-age with legacy master key" && git push`
3. `sops exec-file kubernetes/components/common/sops-age.sops.yaml "kubectl -n flux-system apply --server-side --filename {}"`
4. `kubectl annotate kustomization -A -p reconcile.fluxcd.io/force="$(date +%s)" --overwrite` — all Kustomizations `Ready` again.

Rollback B — after A9 (legacy stanza already removed):

1. Re-add the legacy recipient to the master rule in `.sops.yaml`
   (old + new listed).
2. `sops updatekeys -y $(grep -rl "recipient: age1" --include="*.sops.yaml" .)` — re-adds the legacy stanza.
3. Then Rollback A steps 1–4.

The legacy private keys stay in the password manager permanently (they are
the only recovery path for any file captured pre-rotation). After A10/B6 the
legacy keys are retired but **kept in the password manager** — files
encrypted to the legacy key before this runbook are unrecoverable if those
private keys are ever deleted.

Known-limit caveat (per age docs): files whose *ciphertext* was already
exposed to an adversary before re-encryption cannot be made quantum-safe by
rotation; rotation protects the ciphertext going forward.
