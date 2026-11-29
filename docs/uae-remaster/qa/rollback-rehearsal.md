# Rollback rehearsal (simulated production copy)

Run 2026-11-29 13:31 by `RemasterPipeline/release/rehearse.sh` with RC `Staging/rc-20261129-ops` (a2a5538). Production was only read (copied); the copy lives in `Staging/sim-20261129_133034`, the staging stack (loopback 8700) ran each player state.

```
== simulated production copy
copy identical to production player (190 files)
== release into the copy
== verify RC
RC files OK
RC code OK (6 files)
== pre-release snapshot
snapshot /data/Raffiq/TatweerXR_Remaster/Staging/sim-20261129_133034/snapshots/pre-release-20261129_133048-player.tar.zst (454M)
code snapshot /data/Raffiq/TatweerXR_Remaster/Staging/sim-20261129_133034/snapshots/pre-release-20261129_133048-code.tar.zst (6 files)
== install
installed player identical to RC
installed code identical to RC
release done: snapshot+verify 13 s, install 6 s; rollback: rollback.sh --target /data/Raffiq/TatweerXR_Remaster/Staging/sim-20261129_133034/TatweerXR_LiveOps --snapshot /data/Raffiq/TatweerXR_Remaster/Staging/sim-20261129_133034/snapshots/pre-release-20261129_133048-player.tar.zst --code-snapshot /data/Raffiq/TatweerXR_Remaster/Staging/sim-20261129_133034/snapshots/pre-release-20261129_133048-code.tar.zst
copy carries the RC code
== released player on staging
skipped staging run: a headset session is live in production
== roll back the copy
== verify snapshot
snapshot OK
code snapshot OK
== restore
restored player identical to the pre-release snapshot
restored code identical to the pre-release snapshot
rollback done in 9 s
rolled-back copy identical to the production player
diff -r against production: no differences
rolled-back code identical to production (6 files)
== rolled-back player on staging
skipped staging run: a headset session is live in production
```

In production the same scripts additionally stop the service before installing or restoring and start it afterwards, waiting for `"robot": true` on 127.0.0.1:8600 (release.sh refuses production without `--production` and `TATWEER_RELEASE_APPROVED=yes`, and while clients are connected).
