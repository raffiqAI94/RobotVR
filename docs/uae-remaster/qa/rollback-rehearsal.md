# Rollback rehearsal (simulated production copy)

Run 2026-12-03 11:33 by `RemasterPipeline/release/rehearse.sh` with RC `Staging/rc-20261203-photo1` (c7772fb). Production was only read (copied); the copy lives in `Staging/sim-20261203_113102`, the staging stack (loopback 8700) ran each player state.

```
== simulated production copy
copy identical to production player (220 files)
== release into the copy
== verify RC
RC files OK
RC code OK (39 files)
== pre-release snapshot
snapshot /data/Raffiq/TatweerXR_Remaster/Staging/sim-20261203_113102/snapshots/pre-release-20261203_113119-player.tar.zst (549M)
code snapshot /data/Raffiq/TatweerXR_Remaster/Staging/sim-20261203_113102/snapshots/pre-release-20261203_113119-code.tar.zst (39 files)
== install
installed player identical to RC
installed code identical to RC
release done: snapshot+verify 16 s, install 8 s; rollback: rollback.sh --target /data/Raffiq/TatweerXR_Remaster/Staging/sim-20261203_113102/TatweerXR_LiveOps --snapshot /data/Raffiq/TatweerXR_Remaster/Staging/sim-20261203_113102/snapshots/pre-release-20261203_113119-player.tar.zst --code-snapshot /data/Raffiq/TatweerXR_Remaster/Staging/sim-20261203_113102/snapshots/pre-release-20261203_113119-code.tar.zst
copy carries the RC code
== released player on staging
robot True | site UAE Oil Refinery | fps 60
== roll back the copy
== verify snapshot
snapshot OK
code snapshot OK
== restore
restored player identical to the pre-release snapshot
restored code identical to the pre-release snapshot
rollback done in 12 s
rolled-back copy identical to the production player
diff -r against production: no differences
rolled-back code identical to production (39 files)
== rolled-back player on staging
robot True | site UAE Oil Refinery | fps 60
```

In production the same scripts additionally stop the service before installing or restoring and start it afterwards, waiting for `"robot": true` on 127.0.0.1:8600 (release.sh refuses production without `--production` and `TATWEER_RELEASE_APPROVED=yes`, and while clients are connected).
