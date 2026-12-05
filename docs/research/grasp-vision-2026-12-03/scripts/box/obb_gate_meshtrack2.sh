# obb_gate.sh (agent, 2026-12-04 ~23:25 UTC): the obb control takes ~3x as long as v2 per track (episode 0: 881 s),
# which would exhaust the credit; keep obb only on OBB_EPS (+ episode 0, done) and kill other obb perc2 runs at start.
OBB_EPS=" 0 12 18 21 31 "
while true; do
  for p in $(pgrep -f "pipeline/perc2.py"); do
    e=$(tr '\0' '\n' < /proc/$p/environ 2> /dev/null)
    out=$(echo "$e" | grep '^OUT=' | cut -d= -f2); ep=$(echo "$e" | grep '^EP=' | cut -d= -f2)
    case "$out" in
      */meshtrack/obb/ep*) [[ "$OBB_EPS" == *" $ep "* ]] || { kill $p; echo "$(date -u +%FT%TZ) skipped obb ep$ep (subset, cost)" >> /content/obb_skip.log; } ;;
    esac
  done
  sleep 2
done
