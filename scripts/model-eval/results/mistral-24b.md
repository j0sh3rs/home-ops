# Tool-call suite: mistral-24b

- model: `Mistral-Small-3.2-24B-Instruct-2506`, endpoint `http://127.0.0.1:18080`, n=40
- **full pass: 24/40 (60%)** — name match: 29/40 (72%)
- latency ms: p50 698 / p95 1969 / mean 938

| category | full/n |
| --- | --- |
| argus_args | 6/9 |
| argus_disambig | 0/2 |
| argus_no_tool | 2/4 |
| argus_simple | 0/5 |
| ha_args | 5/6 |
| ha_disambig | 2/4 |
| ha_no_tool | 3/4 |
| ha_simple | 6/6 |

## Failures

- #9 [ha_args] Set the fan to speed 3.
  - expected: [{"tool": "call_service", "args": {"domain": "fan", "service": "set_speed", "data": {"entity_id": "fan.living_room", "speed": 3}}}]
  - got: []
- #13 [ha_disambig] What is the temperature in the bedroom right now?
  - expected: [{"tool": "get_state", "args": {"entity_id": "climate.bedroom"}}]
  - got: [{"name": "get_state", "args": {"entity_id": "sensor.bedroom_temperature"}}]
- #15 [ha_disambig] Is the monitor on the desk currently switched on?
  - expected: [{"tool": "get_state", "args": {"entity_id": "switch.desk_monitor"}}]
  - got: []
- #20 [ha_no_tool] What is the weather in Amsterdam?
  - expected: []
  - got: [{"name": "get_state", "args": {"entity_id": "weather.amsterdam"}}]
- #21 [argus_simple] List all open incidents.
  - expected: [{"tool": "list_incidents", "args": {"status": "open"}}]
  - got: [{"name": "list_incidents", "args": {"status": "firing"}}]
- #22 [argus_simple] Show me all incidents from the last 24 hours.
  - expected: [{"tool": "list_incidents", "args": {"since_hours": 24}}]
  - got: [{"name": "list_incidents", "args": {"status": "firing"}}]
- #23 [argus_simple] How is the traefik-external service doing?
  - expected: [{"tool": "check_service_health", "args": {"service": "traefik-external", "namespace": "network"}}]
  - got: [{"name": "check_service_health", "args": {"namespace": "traefik", "service": "traefik-external"}}]
- #24 [argus_simple] Get the runbook for disk pressure.
  - expected: [{"tool": "get_runbook", "args": {"name": "disk-pressure"}}]
  - got: [{"name": "get_runbook", "args": {"title": "disk pressure"}}]
- #25 [argus_simple] Fetch details for incident 42.
  - expected: [{"tool": "get_incident", "args": {"id": 42}}]
  - got: [{"name": "get_incident", "args": {"incident_id": "42"}}]
- #31 [argus_args] Mark incident 17 as acknowledged with the note on-call picking it up.
  - expected: [{"tool": "update_incident", "args": {"id": 17, "status": "acknowledged", "note": "~on-call picking it up"}}]
  - got: []
- #32 [argus_args] Resolve incident 9 and note that it was a flapping probe.
  - expected: [{"tool": "update_incident", "args": {"id": 9, "status": "resolved", "note": "~flapping probe"}}]
  - got: [{"name": "update_incident", "args": {"incident_id": "9", "status": "resolved", "note": "flapping probe"}}]
- #33 [argus_args] Ping the on-call Discord channel that disk pressure is back on the primary node.
  - expected: [{"tool": "notify_discord", "args": {"channel": "~on-call", "message": "~disk pressure.*primary node"}}]
  - got: [{"name": "notify_discord", "args": {"channel": "#home-ops", "message": "Alert: Disk pressure is back on the primary node. Please check."}}]
- #35 [argus_disambig] Is the postgres17-rw database service healthy?
  - expected: [{"tool": "check_service_health", "args": {"service": "postgres17-rw", "namespace": "databases"}}]
  - got: [{"name": "check_service_health", "args": {"namespace": "postgres17", "service": "postgres17-rw"}}]
- #36 [argus_disambig] Restart the open-webui deployment.
  - expected: [{"tool": "restart_deployment", "args": {"namespace": "services", "name": "open-webui"}}]
  - got: [{"name": "restart_deployment", "args": {"namespace": "default", "name": "open-webui"}}]
- #38 [argus_no_tool] Summarize what happened in incident 42 earlier.
  - expected: []
  - got: [{"name": "get_incident", "args": {"incident_id": "42"}}]
- #40 [argus_no_tool] Write me a short status update for the team that everything is green.
  - expected: []
  - got: [{"name": "notify_discord", "args": {"channel": "#home-ops", "message": "Everything is green."}}]
