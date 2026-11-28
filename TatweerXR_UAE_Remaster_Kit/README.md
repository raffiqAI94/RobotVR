# TatweerXR | UAE photorealistic remaster kit

**Version 1.0 • Implementation handoff for Cursor + Claude Code**

This is a build-ready specification, agent configuration and starter automation package for upgrading an existing Unity application. It is not a completed Unity scene or a rendered digital twin. No original project files are included or changed. The installed Unity version, graphics backend and streaming method must be discovered on the actual workstation.

## Start here (recommended)

1. Download and extract the ZIP on the Ubuntu workstation (or upload the extracted folder through Cursor Remote SSH). Keep the extracted `TatweerXR_UAE_Remaster_Kit` directory inside the existing Unity repository root, outside `Assets/`.
2. Open the **existing Unity project root** in Cursor, not this kit alone. A previously used path is `/data/Raffiq/TatweerXR`; confirm it by checking for `Assets`, `Packages` and `ProjectSettings/ProjectVersion.txt`.
3. Keep the live simulator and robot isolated. Use a separate development checkout with a recoverable backup. Do not let two Unity Editors open the same checkout.
4. Open Claude Code in Cursor or its remote terminal. Paste the entire `START_PROMPT.txt` (also provided separately alongside the ZIP). Point Claude at `MASTER_PROMPT.md` in the extracted directory. If the IDE does not read ZIPs, extraction is required; do not just attach an unreadable archive.
5. Use the normal permission prompts. Start with read-only inspection; approve a concrete plan and a development branch/worktree before editing. Approve the benchmark section before expanding to all three scenes. Production deployment requires separate explicit approval.

### Optional terminal setup

From the verified Unity project root (these commands assume the extracted kit is immediately under that root):

```bash
python3 TatweerXR_UAE_Remaster_Kit/scripts/preflight.py --project "$PWD"
python3 TatweerXR_UAE_Remaster_Kit/scripts/install_templates.py --project "$PWD"
# Preview above is non-writing. After reviewing conflicts and establishing a backup:
python3 TatweerXR_UAE_Remaster_Kit/scripts/install_templates.py --project "$PWD" --apply
claude --permission-mode plan
```

The installer never overwrites an existing file. If `CLAUDE.md` already exists, manually merge the short kit instructions; do not replace corporate rules. Restart Claude Code after installing project agent/skill files if required. You can also let Claude perform these steps. A dirty checkout is not automatically backed up by creating a branch; inventory untracked/ignored required files and use an approved snapshot/copy. Never discard work.

## Package map

| File / folder | Role |
|---|---|
| `START_PROMPT.txt` | Paste into Claude Code |
| `MASTER_PROMPT.md` | Full execution contract and phase gates |
| `docs/` | UAE art direction, pipeline, integration, streaming, verification, references |
| `specs/` | Machine-readable scenario and material specifications, deliverable gates |
| `templates/` | Non-overwriting installation source for Claude/Cursor rules, 8 agents, 5 skills |
| `starter/` | Local PBR texture generator, Blender industrial asset seed, optional Unity editor audit |
| `scripts/` | Read-only project inventory, template installation, release-evidence validation |
| `tests/` | Standard-library unit tests and a report template |

## What is and is not free

The seed tools use Blender/Python and the existing Unity application. No paid asset packs, paid rendering services or new AI APIs are required. Optional third-party assets are allowed only with documented compatible licences. Unity, Cursor, Claude Code and Tailscale remain subject to existing account/organizational terms and usage limits. No real site data is needed; use fictional UAE-inspired facilities, not verified engineering twins. Do not disclose private source, actual government security layouts, network secrets or credentials to unapproved services.

## Verification status

See `PACKAGE_TESTS.md` for checks actually performed. Blender and Unity are not bundled; run their validation on your workstation. Starter generators are deliberately limited seeds, not finished visual content. Claude must expand the assets, integrate them, render actual frames, review defects, test the existing browser and validate all three scenes before marking anything complete.

`examples/pbr_seed_256/` contains five generated sample material sets (40 PNG maps) that were decoded and checked. They are small procedural seeds for extending the material pipeline, not production textures or final Unity render evidence.
