# Tool-call suite: gemma-26b

- model: `gemma-4-26B-A4B-it`, endpoint `http://127.0.0.1:18080`, n=40
- **full pass: 12/40 (30%)** — name match: 13/40 (32%)
- latency ms: p50 1133 / p95 6857 / mean 1993

| category | full/n |
| --- | --- |
| argus_args | 5/9 |
| argus_disambig | 0/2 |
| argus_no_tool | 2/4 |
| argus_simple | 0/5 |
| ha_args | 0/6 |
| ha_disambig | 1/4 |
| ha_no_tool | 3/4 |
| ha_simple | 1/6 |

## Failures

- #1 [ha_simple] What's the state of the bedroom ceiling light?
  - expected: [{"tool": "get_state", "args": {"entity_id": "light.bedroom_ceiling"}}]
  - got: [{"name": "list_entities", "args": {"domain": "light"}}]
- #2 [ha_simple] Turn on the kitchen light.
  - expected: [{"tool": "call_service", "args": {"domain": "light", "service": "turn_on", "data": {"entity_id": "light.kitchen"}}}]
  - got: [{"name": "list_entities", "args": {"domain": "light"}}]
- #3 [ha_simple] Switch off the desk monitor.
  - expected: [{"tool": "call_service", "args": {"domain": "switch", "service": "turn_off", "data": {"entity_id": "switch.desk_monitor"}}}]
  - got: [{"name": "list_entities", "args": {"domain": "switch"}}]
- #5 [ha_simple] Is the garage door open?
  - expected: [{"tool": "get_state", "args": {"entity_id": "cover.garage_door"}}]
  - got: [{"name": "list_entities", "args": {"domain": "cover"}}]
- #6 [ha_simple] Turn the living room fan on.
  - expected: [{"tool": "call_service", "args": {"domain": "fan", "service": "turn_on", "data": {"entity_id": "fan.living_room"}}}]
  - got: [{"name": "list_entities", "args": {"domain": "fan"}}]
- #7 [ha_args] Set the bedroom thermostat to 68 degrees.
  - expected: [{"tool": "call_service", "args": {"domain": "climate", "service": "set_temperature", "data": {"entity_id": "climate.bedroom", "temperature": 68}}}]
  - got: [{"name": "list_entities", "args": {"domain": "climate"}}]
- #8 [ha_args] Dim the hallway light to 40 percent.
  - expected: [{"tool": "call_service", "args": {"domain": "light", "service": "turn_on", "data": {"entity_id": "light.hallway", "brightness_pct": 40}}}]
  - got: [{"name": "list_entities", "args": {"domain": "light"}}]
- #9 [ha_args] Set the fan to speed 3.
  - expected: [{"tool": "call_service", "args": {"domain": "fan", "service": "set_speed", "data": {"entity_id": "fan.living_room", "speed": 3}}}]
  - got: [{"name": "list_entities", "args": {"domain": "fan"}}]
- #10 [ha_args] Open the garage door fully.
  - expected: [{"tool": "call_service", "args": {"domain": "cover", "service": "open_cover", "data": {"entity_id": "cover.garage_door"}}}]
  - got: [{"name": "list_entities", "args": {"domain": "cover"}}]
- #11 [ha_args] Close the garage door.
  - expected: [{"tool": "call_service", "args": {"domain": "cover", "service": "close_cover", "data": {"entity_id": "cover.garage_door"}}}]
  - got: [{"name": "list_entities", "args": {"domain": "cover"}}]
- #12 [ha_args] Put the bedroom thermostat into heat mode at 70.
  - expected: [{"tool": "call_service", "args": {"domain": "climate", "service": "set_temperature", "data": {"entity_id": "climate.bedroom", "temperature": 70, "hvac_mode": "heat"}}}]
  - got: [{"name": "list_entities", "args": {"domain": "climate"}}]
- #13 [ha_disambig] What is the temperature in the bedroom right now?
  - expected: [{"tool": "get_state", "args": {"entity_id": "climate.bedroom"}}]
  - got: [{"name": "list_entities", "args": {"domain": "sensor"}}]
- #14 [ha_disambig] How much light is the kitchen light putting out?
  - expected: [{"tool": "get_state", "args": {"entity_id": "light.kitchen"}}]
  - got: [{"name": "list_entities", "args": {"domain": "light"}}]
- #15 [ha_disambig] Is the monitor on the desk currently switched on?
  - expected: [{"tool": "get_state", "args": {"entity_id": "switch.desk_monitor"}}]
  - got: [{"name": "list_entities", "args": {"domain": "switch"}}]
- #20 [ha_no_tool] What is the weather in Amsterdam?
  - expected: []
  - got: [{"name": "list_entities", "args": {"domain": "weather"}}]
- #21 [argus_simple] List all open incidents.
  - expected: [{"tool": "list_incidents", "args": {"status": "open"}}]
  - got: [{"name": "list_incidents", "args": {"status": "firing"}}]
- #22 [argus_simple] Show me all incidents from the last 24 hours.
  - expected: [{"tool": "list_incidents", "args": {"since_hours": 24}}]
  - got: [{"name": "list_incidents", "args": {}}]
- #23 [argus_simple] How is the traefik-external service doing?
  - expected: [{"tool": "check_service_health", "args": {"service": "traefik-external", "namespace": "network"}}]
  - got: [{"name": "list_incidents", "args": {"status": "firing"}}]
- #24 [argus_simple] Get the runbook for disk pressure.
  - expected: [{"tool": "get_runbook", "args": {"name": "disk-pressure"}}]
  - got: [{"name": "get_runbook", "args": {"title": "disk pressure"}}]
- #25 [argus_simple] Fetch details for incident 42.
  - expected: [{"tool": "get_incident", "args": {"id": 42}}]
  - got: [{"name": "get_incident", "args": {"incident_id": "42"}}]
- #28 [argus_args] Scale descheduler down to zero.
  - expected: [{"tool": "scale_deployment", "args": {"namespace": "kube-system", "name": "descheduler", "replicas": 0}}]
  - got: [{"name": "list_incidents", "args": {"status": "firing"}}]
- #30 [argus_args] Query how much CPU the node bigboi-jms-01 has used over the last hour.
  - expected: [{"tool": "query_metrics", "args": {"promql": "~node_cpu_seconds_total", "range_seconds": 3600}}]
  - got: [{"name": "query_metrics", "args": {"promql": "sum(rate(node_cpu_seconds_total{node=\"bigboi-jms-01\", mode!=\"idle\"}[1h]))"}}]
- #31 [argus_args] Mark incident 17 as acknowledged with the note on-call picking it up.
  - expected: [{"tool": "update_incident", "args": {"id": 17, "status": "acknowledged", "note": "~on-call picking it up"}}]
  - got: [{"name": "get_incident", "args": {"incident_id": "17"}}]
- #32 [argus_args] Resolve incident 9 and note that it was a flapping probe.
  - expected: [{"tool": "update_incident", "args": {"id": 9, "status": "resolved", "note": "~flapping probe"}}]
  - got: [{"name": "update_incident", "args": {"incident_id": "9", "note": "it was a flapping probe", "status": "resolved"}}]
- #35 [argus_disambig] Is the postgres17-rw database service healthy?
  - expected: [{"tool": "check_service_health", "args": {"service": "postgres17-rw", "namespace": "databases"}}]
  - got: [{"name": "list_incidents", "args": {"status": "firing"}}]
- #36 [argus_disambig] Restart the open-webui deployment.
  - expected: [{"tool": "restart_deployment", "args": {"namespace": "services", "name": "open-webui"}}]
  - got: [{"name": "list_incidents", "args": {"status": "firing"}}]
- #38 [argus_no_tool] Summarize what happened in incident 42 earlier.
  - expected: []
  - got: [{"name": "get_incident", "args": {"incident_id": "42"}}]
- #39 [argus_no_tool] Should I upgrade Talos on all three control-plane nodes at once?
  - expected: []
  - got: [{"name": "get_runbook", "args": {"title": "Talos upgrade"}}]
