#!/usr/bin/env bash
set -euo pipefail
project=$(cd "$(dirname "$0")/../.." && pwd)
cd "$project"
export STAGING_PLAYER=gitex-release
export STAGING_DATA="$project/Staging/gitex-data-exhibit"
export TATWEER_REAL_STATION=http://127.0.0.1:9
stage=LiveOpsStaging/scripts/staging.sh
case "${1:-start}" in
  build)
    RemasterPipeline/unity/unity-batch.sh TatweerXR.Gitex.Editor.GitexBuild.Build -liveopsOutput "$project/Staging/$STAGING_PLAYER/TatweerRobotNode.x86_64"
    ;;
  start|restart)
    if [[ "${1:-start}" == restart ]]; then "$stage" stop; fi
    "$stage" start --quality std
    python3 RemasterPipeline/gitex/operator.py site "${2:-gitex-03}"
    ;;
  reset)
    python3 RemasterPipeline/gitex/operator.py fixture "${2:-changed}"
    ;;
  stop|status) "$stage" "$1";;
  *) echo "Usage: $0 build | start [site] | restart [site] | reset [normal|changed|inconclusive] | stop | status"; exit 2;;
esac
