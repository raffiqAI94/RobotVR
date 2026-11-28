# Rollback

## Snapshot taken before any change

**Location:** `/data/Raffiq/TatweerXR_Snapshots/20261128_pre_remaster/`. Folder mode is 700 and files are 600, because the project archive contains the legacy API token file.

| File | Contents | SHA-256 |
|---|---|---|
| `TatweerXR_project.tar.zst` (78 MB) | `/data/Raffiq/TatweerXR` without Library, Temp, Logs and obj | 9e3f5d91e3b8f202eb54c786c0cb64068a70ac57f904673c312475c550668fdf |
| `TatweerXR_LiveOps.tar.zst` (74 MB) | `/data/Raffiq/TatweerXR_LiveOps`, including the running robot node player; without logs and run | 69c4f60d5fb871afee7a391157905f6f573365e2832e6309242b20e0e2ed6e8b |

### Restore test, 2026-11-28 11:05

Commands run:
1. `sha256sum -c SHA256SUMS`: both archives OK.
2. Extracted both archives into a scratch folder.
3. `diff -r` against the live folders, with the same exclusions as the archives: **no differences** (2,748 project files and 248 Live Ops files).
4. Deleted the scratch copy.

## Rolling back

**During development:** nothing in production is touched, so there is nothing to roll back. The dev checkout has its own git history on branch `remaster`. Commits are only added, never rewritten.

**After an approved release.** A release replaces the production player and project files.
1. `scripts/liveops.sh stop` in `/data/Raffiq/TatweerXR_LiveOps`.
2. Restore the player into a private temporary folder, then mirror it exactly (`--delete` removes files the release added):
   ```
   R=$(mktemp -d)        # mode 700
   tar --zstd -xf <snapshot>/TatweerXR_LiveOps.tar.zst -C "$R"
   rsync -a --delete "$R/TatweerXR_LiveOps/player/" /data/Raffiq/TatweerXR_LiveOps/player/
   rm -rf "$R"
   ```
3. If the project was replaced, restore it from `TatweerXR_project.tar.zst` the same way (private temp folder, `rsync -a --delete`, excluding `Library/`). Library rebuilds itself.
4. `scripts/liveops.sh start`. Check `curl http://127.0.0.1:8600/api/status` shows `"robot": true`.

The release step will add its own pre-release snapshot of the then-current production and a rehearsal of this procedure (P7).
