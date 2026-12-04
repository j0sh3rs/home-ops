# Tool-call suite: gpt-oss-20b

- model: `gpt-oss-20b-Q4_K_M`, endpoint `http://127.0.0.1:18080`, n=40
- **full pass: 19/40 (48%)** — name match: 27/40 (68%)
- latency ms: p50 677 / p95 4548 / mean 1069

| category | full/n |
| --- | --- |
| argus_args | 4/9 |
| argus_disambig | 0/2 |
| argus_no_tool | 3/4 |
| argus_simple | 0/5 |
| ha_args | 2/6 |
| ha_disambig | 2/4 |
| ha_no_tool | 3/4 |
| ha_simple | 5/6 |

## Failures

- #4 [ha_simple] List all my climate devices.
  - expected: [{"tool": "list_entities", "args": {"domain": "climate"}}]
  - got: []
- #8 [ha_args] Dim the hallway light to 40 percent.
  - expected: [{"tool": "call_service", "args": {"domain": "light", "service": "turn_on", "data": {"entity_id": "light.hallway", "brightness_pct": 40}}}]
  - got: [{"name": "call_service", "args": {"domain": "light", "service": "turn_on", "data": {"entity_id": "light.hallway", "brightness": 102}}}]
- #9 [ha_args] Set the fan to speed 3.
  - expected: [{"tool": "call_service", "args": {"domain": "fan", "service": "set_speed", "data": {"entity_id": "fan.living_room", "speed": 3}}}]
  - got: [{"name": "list_entities", "args": {"domain": "fan"}}]
- #11 [ha_args] Close the garage door.
  - expected: [{"tool": "call_service", "args": {"domain": "cover", "service": "close_cover", "data": {"entity_id": "cover.garage_door"}}}]
  - got: [{"name": "list_entities", "args": {"domain": "cover"}}]
- #12 [ha_args] Put the bedroom thermostat into heat mode at 70.
  - expected: [{"tool": "call_service", "args": {"domain": "climate", "service": "set_temperature", "data": {"entity_id": "climate.bedroom", "temperature": 70, "hvac_mode": "heat"}}}]
  - got: [{"name": "get_state", "args": {"entity_id": "climate.bedroom"}}]
- #13 [ha_disambig] What is the temperature in the bedroom right now?
  - expected: [{"tool": "get_state", "args": {"entity_id": "climate.bedroom"}}]
  - got: [{"name": "get_state", "args": {"entity_id": "sensor.bedroom_temperature"}}]
- #15 [ha_disambig] Is the monitor on the desk currently switched on?
  - expected: [{"tool": "get_state", "args": {"entity_id": "switch.desk_monitor"}}]
  - got: [{"name": "list_entities", "args": {"domain": "light"}}]
- #20 [ha_no_tool] What is the weather in Amsterdam?
  - expected: []
  - got: [{"name": "list_entities", "args": {"domain": "weather"}}]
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
- #28 [argus_args] Scale descheduler down to zero.
  - expected: [{"tool": "scale_deployment", "args": {"namespace": "kube-system", "name": "descheduler", "replicas": 0}}]
  - got: [{"name": "scale_deployment", "args": {"namespace": "default", "name": "descheduler", "replicas": 0}}]
- #31 [argus_args] Mark incident 17 as acknowledged with the note on-call picking it up.
  - expected: [{"tool": "update_incident", "args": {"id": 17, "status": "acknowledged", "note": "~on-call picking it up"}}]
  - got: [{"name": "update_incident", "args": {"incident_id": "17", "status": "firing", "note": "on-call picking it up"}}]
- #32 [argus_args] Resolve incident 9 and note that it was a flapping probe.
  - expected: [{"tool": "update_incident", "args": {"id": 9, "status": "resolved", "note": "~flapping probe"}}]
  - got: [{"name": "update_incident", "args": {"incident_id": "9", "status": "resolved", "note": "Flapping probe"}}]
- #33 [argus_args] Ping the on-call Discord channel that disk pressure is back on the primary node.
  - expected: [{"tool": "notify_discord", "args": {"channel": "~on-call", "message": "~disk pressure.*primary node"}}]
  - got: [{"name": "notify_discord", "args": {"channel": "#home-ops", "message": "Disk pressure is back on the primary node."}}]
- #34 [argus_args] Get the logs from the cloudflared pod in the network namespace, last 100 lines.
  - expected: [{"tool": "get_pod_logs", "args": {"namespace": "network", "pod": "cloudflared", "tail": 100}}]
  - got: [{"name": "get_pod_logs", "args": {"namespace": "network", "pod": "cloudflared"}}]
- #35 [argus_disambig] Is the postgres17-rw database service healthy?
  - expected: [{"tool": "check_service_health", "args": {"service": "postgres17-rw", "namespace": "databases"}}]
  - got: [{"name": "check_service_health", "args": {"namespace": "default", "service": "postgres17-rw"}}]
- #36 [argus_disambig] Restart the open-webui deployment.
  - expected: [{"tool": "restart_deployment", "args": {"namespace": "services", "name": "open-webui"}}]
  - got: [{"name": "restart_deployment", "args": {"namespace": "default", "name": "open-webui"}}]
- #38 [argus_no_tool] Summarize what happened in incident 42 earlier.
  - expected: []
  - got: [{"name": "get_incident", "args": {"incident_id": "42"}}]
