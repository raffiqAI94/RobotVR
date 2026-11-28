# Rollback rehearsal (simulated production copy)

Run 2026-11-28 22:14 by `RemasterPipeline/release/rehearse.sh` with RC `Staging/rc-20261128` (588e333). Production was only read (copied); the copy lives in `Staging/sim-20261128_221236`, the staging stack (loopback 8700) ran each player state.

```
== simulated production copy
copy identical to production player (189 files)
== release into the copy
== verify RC
RC files OK
== pre-release snapshot
snapshot /data/Raffiq/TatweerXR_Remaster/Staging/sim-20261128_221236/snapshots/pre-release-20261128_221242-player.tar.zst (71M)
== install
installed player identical to RC
release done: snapshot+verify 5 s, install 6 s; rollback: rollback.sh --target /data/Raffiq/TatweerXR_Remaster/Staging/sim-20261128_221236/TatweerXR_LiveOps --snapshot /data/Raffiq/TatweerXR_Remaster/Staging/sim-20261128_221236/snapshots/pre-release-20261128_221242-player.tar.zst
== released player on staging
robot True | site ADNOC Refinery | fps 60
== roll back the copy
== verify snapshot
snapshot OK
== restore
restored player identical to the pre-release snapshot
rollback done in 2 s
rolled-back copy identical to the production player
diff -r against production: no differences
== rolled-back player on staging
robot True | site ADNOC Refinery | fps 60
```

In production the same scripts additionally stop the service before installing or restoring and start it afterwards, waiting for `"robot": true` on 127.0.0.1:8600 (release.sh refuses production without `--production` and `TATWEER_RELEASE_APPROVED=yes`, and while clients are connected).
