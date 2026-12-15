# Run on an idle Mac. Owns the lab Compose service for this experiment.
set -eu
: "${REVISION:?Export an immutable Qwen model commit first}"
export REVISION
compose_lab() { docker compose -f serving/docker-compose.yml "$@"; }
test -s data/squad_prompts.json || make prompts
mkdir -p runs
log="runs/session-$(date +%s).txt"
echo "$REVISION" > "$log"
shasum -a 256 data/squad_prompts.json >> "$log"
docker info --format '{{.NCPU}} {{.MemTotal}}' >> "$log"
compose_lab build
trap 'compose_lab stop' EXIT
for setting in default serial larger prefixOff prefixOn; do
  export KV_BYTES=268435456 SEQS=4 PREFIX_FLAG=--enable-prefix-caching
  set --
  case "$setting" in
    serial) export SEQS=1 ;;
    larger) export KV_BYTES=536870912 ;;
    prefixOff) export PREFIX_FLAG=--no-enable-prefix-caching; set -- --repeat ;;
    prefixOn) set -- --repeat ;;
  esac
  echo "$setting $KV_BYTES $SEQS $PREFIX_FLAG" >> "$log"
  compose_lab up -d --force-recreate
  make smoke
  python3 benchmarks/run.py "$setting" --count "${COUNT:-40}" "$@"
  curl -fsS http://127.0.0.1:8000/metrics > "runs/$setting-$(date +%s).prom"
  compose_lab stop
done
