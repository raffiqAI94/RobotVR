# Visual QA, regression and release evidence

## Visual evidence matrix
For each of three scenarios capture baseline and candidate at six matching views: overview at eye level, entry/transition, hero close-up, ground/material detail, interior/service area, existing robot viewpoint. Add actual browser captures for at least overview and inspection views in each scenario. Baseline missing views must be explained, not fabricated. Use fixed camera ID, pose, FOV, resolution, exposure and scenario timestamp; label source/decoded images and record commit. Do not stage photos or concept renders as actual Unity output. Capture 1920x1080 or higher where feasible; if browser/headset resolution differs, record actual values. Use 100% crops plus full frame. Avoid credentials and actual private data in captures.

## Defect review
Inspect geometry, scale, surface roughness/texture resolution, shadows, reflections, material transitions, regional plausibility, object grounding, scene continuity, bilingual signage, close-range detail, repetition, browser compression and interaction visibility. Severity: blocker (broken function/safety or missing scene), major (visibly artificial or incomplete on showcase route), minor (localized issue). Record screenshot ID, region, observation, proposed fix, owner, retest evidence. Do not assign arbitrary realism percentages; human approval at benchmark and release. Reviewer should be independent of generator when feasible. Correct defects in bounded iterations, preserve artifacts and report blockers honestly.

## Performance
Record same hardware, scene path, camera and settings baseline/candidate. Warm up then run representative traversal, e.g. 120 s per scene; report duration and sample count. Record CPU/GPU frame time p50/p95/p99, FPS, frame pacing, VRAM, memory, draw calls, triangles, load time, shader compilation issues, browser decode/render metrics and network data when measurable. Use Unity Profiler, player frame timing, GPU metrics and browser stats as appropriate. Desktop target 60 FPS (16.7 ms budget); immersive headset 72/90 Hz target only if supported (13.9/11.1 ms). Evaluate actual frame time and drops, not only average FPS. Use measured baselines to set realistic agreed budgets, adjust quality profiles without changing the underlying design. Document hardware-specific exceptions.

## Functional acceptance
- All original scenes open/switch; existing UI and controls preserved.
- Robot pose, map coordinate frame, navigation routes, collision boundaries and object inspection preserved or explicitly approved changes recorded.
- No missing materials/scripts, unexpected collider or navigation obstructions, error logs or failed asset references.
- Browser input and connection/reconnection work; stage endpoint separate; actual Quest display mode verified or explicitly blocked.
- Live robot commands disabled and isolated throughout tests, no changes to production or tailnet security.
- Build from a clean dev checkout with documented dependencies and licences.

## Evidence ledger
Copy `tests/evidence.example.json` to the development report directory. For every gate ID in `specs/gates.json` record status (`pass`, `fail`, `blocked`, `not_run`), concrete artifact path(s), note, and reviewer where required. Evidence paths must be real nonempty files under chosen report root, not URLs or invented names. Use `scripts/check_evidence.py` to catch missing entries/files. It checks structure, not quality, truth or contents. A release cannot be called complete if any required gate is not pass; explicit user approval for production is outside the checker.

## Release bundle from Claude (not this kit)
Full remastered Unity source and original GUID-preserving assets; Blender sources and recipes; materials/manifest; editor scripts; baseline and actual candidate/browser captures; defects and review; profiling; functional regression; licensing inventory; reproducible build instructions; staging deployment and tested rollback. Report limitations and approvals. Do not delete baseline. No production release until explicitly authorized.
