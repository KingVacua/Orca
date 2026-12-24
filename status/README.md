# Status snapshots

`main` is protected, so a token push cannot update snapshots there. The self-check and heartbeat workflows write snapshots to the unprotected `status` branch, never to `main`:

- [status/health.json](https://raw.githubusercontent.com/KingVacua/Orca/status/status/health.json)
- [status/heal.json](https://raw.githubusercontent.com/KingVacua/Orca/status/status/heal.json)
- [status/heartbeat.json](https://raw.githubusercontent.com/KingVacua/Orca/status/status/heartbeat.json)
