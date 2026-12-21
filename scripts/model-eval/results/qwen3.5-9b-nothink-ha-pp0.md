# Tool-call suite: qwen3.5-9b-nothink-ha-pp0

- model: `qwen3.5-9b`, endpoint `http://127.0.0.1:18085`, n=20
- **full pass: 8/20 (40%)** — name match: 11/20 (55%)
- latency ms: p50 16013 / p95 66094 / mean 19674

| category | full/n |
| --- | --- |
| ha_args | 0/6 |
| ha_disambig | 3/4 |
| ha_no_tool | 2/4 |
| ha_simple | 3/6 |

## Failures

- #3 [ha_simple] Switch off the desk monitor.
  - expected: [{"tool": "call_service", "args": {"domain": "switch", "service": "turn_off", "data": {"entity_id": "switch.desk_monitor"}}}]
  - got: [{"name": "list_entities", "args": {"domain": "switch"}}]
- #5 [ha_simple] Is the garage door open?
  - expected: [{"tool": "get_state", "args": {"entity_id": "cover.garage_door"}}]
  - got: [{"name": "get_state", "args": {"entity_id": "cover.garage"}}]
- #6 [ha_simple] Turn the living room fan on.
  - expected: [{"tool": "call_service", "args": {"domain": "fan", "service": "turn_on", "data": {"entity_id": "fan.living_room"}}}]
  - got: [{"name": "list_entities", "args": {"domain": "fan"}}]
- #7 [ha_args] Set the bedroom thermostat to 68 degrees.
  - expected: [{"tool": "call_service", "args": {"domain": "climate", "service": "set_temperature", "data": {"entity_id": "climate.bedroom", "temperature": 68}}}]
  - got: [{"name": "call_service", "args": {"domain": "climate", "service": "set_temperature", "data": {"entity_id": "climate.bedroom_thermostat", "temperature": 68}}}]
- #8 [ha_args] Dim the hallway light to 40 percent.
  - expected: [{"tool": "call_service", "args": {"domain": "light", "service": "turn_on", "data": {"entity_id": "light.hallway", "brightness_pct": 40}}}]
  - got: [{"name": "call_service", "args": {"domain": "light", "service": "turn_on", "data": {"entity_id": "light.hallway", "brightness": 127}}}]
- #9 [ha_args] Set the fan to speed 3.
  - expected: [{"tool": "call_service", "args": {"domain": "fan", "service": "set_speed", "data": {"entity_id": "fan.living_room", "speed": 3}}}]
  - got: [{"name": "list_entities", "args": {"domain": "climate"}}]
- #10 [ha_args] Open the garage door fully.
  - expected: [{"tool": "call_service", "args": {"domain": "cover", "service": "open_cover", "data": {"entity_id": "cover.garage_door"}}}]
  - got: [{"name": "list_entities", "args": {"domain": "cover"}}]
- #11 [ha_args] Close the garage door.
  - expected: [{"tool": "call_service", "args": {"domain": "cover", "service": "close_cover", "data": {"entity_id": "cover.garage_door"}}}]
  - got: [{"name": "list_entities", "args": {"domain": "cover"}}]
- #12 [ha_args] Put the bedroom thermostat into heat mode at 70.
  - expected: [{"tool": "call_service", "args": {"domain": "climate", "service": "set_temperature", "data": {"entity_id": "climate.bedroom", "temperature": 70, "hvac_mode": "heat"}}}]
  - got: [{"name": "call_service", "args": {"domain": "climate", "service": "set_temperature", "data": {"entity_id": "climate.bedroom_thermostat", "temperature": 70, "hvac_mode": "heat"}}}]
- #15 [ha_disambig] Is the monitor on the desk currently switched on?
  - expected: [{"tool": "get_state", "args": {"entity_id": "switch.desk_monitor"}}]
  - got: [{"name": "get_state", "args": {"entity_id": "light.desk_monitor"}}]
- #17 [ha_no_tool] What time is it?
  - expected: []
  - got: [{"name": "get_config", "args": {}}]
- #20 [ha_no_tool] What is the weather in Amsterdam?
  - expected: []
  - got: [{"name": "get_state", "args": {"entity_id": "weather.amsterdam"}}]
