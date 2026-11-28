# TatweerXR remaster project rules

- Read `TatweerXR_UAE_Remaster_Kit/MASTER_PROMPT.md`, docs and specs before changing anything. If kit moved, locate it first.
- Preserve Unity version/pipeline, scene identities, GUIDs, transforms, robot interfaces and existing browser/Tailscale deployment. Do not migrate engines. No required paid assets, APIs or proprietary site data.
- Work in an approved, recoverable dev checkout. Read-only audit first; no reset/clean/destructive commands, no bypass permissions, no production deploy or VPN changes without approval. Never expose credentials/private data. Isolate live robot commands during tests.
- All three fictional UAE-inspired environments must be complete; static base visuals, natural architecture, detailed geometry, PBR and realistic lighting. No placeholder primitives as final assets. Use Blender asset generation, verified material mapping, Unity Editor integration.
- One writer per scene/shared asset. Use specialist subagents for scoped work; independent visual and regression review. Preserve existing company rules.
- Capture actual Unity and browser images, compare fixed views, log defects and measured tests. Do not invent quality or performance evidence; compilation is not acceptance. Require approval of benchmark, then finish all three.
- Maintain progress/evidence/rollback documents in dev repo and resume from them. Report blockers. Do not enable live control or switch production without explicit approval.
