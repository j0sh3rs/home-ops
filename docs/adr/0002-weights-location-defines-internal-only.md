# Internal-only is defined by where model weights run, not where the client runs

A model counts as third-party when its weights are served outside the lab, however it is reached. A client running on lab hardware (such as the Mac Studio coding agent, which can front Codex and Claude OAuth sessions) is a lab-hosted client, not lab-served weights, so it does not make the call internal. We chose this so "keep everything internal to the lab" stays falsifiable: it is the only definition that can be checked against what each route actually resolves to.

The interactive lane is deliberately excluded from this repo's scope until the operator retires its OAuth legs. The target for this repo is no automated consumer and no gateway route depending on a third-party model, ending with deletion of the `cliproxyapi` sidecar.
