#!/usr/bin/env bash
# Header helper for the "home-assistant" MCP server entry.
# Claude Code (.mcp.json headersHelper): no args, prints one JSON object.
# omp (.omp/mcp.json `!command` header value): pass --raw for the bare value.
# Use the OMP-native .omp/mcp.json for omp — that is the verified-working path.
#
# Same rationale as scripts/omniroute-mcp-headers.sh: Claude Code's ${VAR}
# expansion for MCP headers doesn't source .env/.env.local, so a static
# header referencing a mise-managed env var never actually resolves.
# headersHelper sidesteps that by decrypting the live SOPS secret on every
# connect/reconnect/401/403 instead.
#
# Must print exactly one JSON object to stdout (headers), nothing else.
# Any diagnostic output goes to stderr, which Claude Code ignores.
set -euo pipefail

# omp runs this as a `!command` header value from GUI-launched processes too,
# where Homebrew/mise are absent from PATH.
command -v mise >/dev/null 2>&1 || export PATH="/opt/homebrew/bin:$HOME/.local/share/mise/shims:$PATH"

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SECRET_FILE="kubernetes/apps/services/home-assistant/app/mcp-secret.sops.yaml"

cd "$REPO_ROOT"

TOKEN="$(mise exec -- sops -d --extract '["stringData"]["HA_MCP_ADMIN_TOKEN"]' "$SECRET_FILE" 2>/dev/null || true)"

if [ -z "$TOKEN" ]; then
  echo "home-assistant-mcp-headers: failed to decrypt HA_MCP_ADMIN_TOKEN" >&2
  exit 1
fi

# Opaque urlsafe token — no JSON escaping needed, printf keeps this dependency-free.
# --raw: bare header value for omp's `!command` headers; default: JSON object for
# Claude Code's headersHelper contract.
if [ "${1:-}" = "--raw" ]; then
  printf 'Bearer %s\n' "$TOKEN"
else
  printf '{"Authorization": "Bearer %s"}' "$TOKEN"
fi
