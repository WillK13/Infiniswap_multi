# Sourced by disposable init after the two-worker test
ip link set lo up
mkdir /tmp
chmod 1777 /tmp
cd /tmp
ulimit -n 4096
stats() {
  report "$1 policy=$pct reads=$(cat "$r") faults=$(cat "$p/faults") issued=$(cat "$p/issued") denied=$(cat "$p/denied") consumed=$(cat "$p/consumed") expired=$(cat "$p/expired") used=$(cat "$p/used")"
}
launch() {
  group=/mem/$1
  mkdir -p "$group"
  echo 94371840 > "$group/memory.limit_in_bytes"
  param=$1
  shift
  (sleep 1; exec "$@") &
  pid=$!
  echo "$pid" > "$group/tasks"
  echo "$pid" > "$p/$param"
}
set +x
order="101 50 75 25 off"
if grep -qw multi_reverse /proc/cmdline; then
  order="solo_mem solo_redis off 25 75 50 101"
fi
for pct in $order; do
  test "$(cat "$p/used")" = 0,0
  echo 0 > "$p/pages_budget"
  report loading="$pct"
  echo 0 > "$p/mem_pid"
  echo 0 > "$p/redis_pid"
  if test "$pct" != solo_redis; then
    launch mem_pid memcached -u nobody -l 127.0.0.1 -p 11211 -m 256 -M -t 1
    a=$pid
  fi
  if test "$pct" != solo_mem; then
    launch redis_pid redis-server --bind 127.0.0.1 --port 6379 --save "" --appendonly no --maxmemory 256mb --maxmemory-policy noeviction --loglevel warning
    b=$pid
  fi
  sleep 2
  case "$pct" in
    solo_mem|solo_redis)
      if test "$pct" = solo_mem; then
        service=memcached
        server=$a
      else
        service=redis
        server=$b
      fi
      getbench "$service" fill
      stats before
      t=$(cut -d. -f1 /proc/uptime)
      getbench "$service" "$((t+2))" >solo
      stats after
      check_io
      report "policy=$pct $(cat solo)"
      kill "$server"
      wait "$server" || :
      sleep 1
      continue
      ;;
  esac
  getbench memcached fill &
  x=$!
  getbench redis fill &
  y=$!
  wait "$x"
  wait "$y"
  if test "$pct" != off; then
    echo "$pct" > "$p/mem_pct"
    echo 128 > "$p/pages_budget"
  fi
  stats before
  t=$(cut -d. -f1 /proc/uptime)
  t=$((t+2))
  getbench memcached "$t" >m &
  x=$!
  getbench redis "$t" >r &
  y=$!
  wait "$x"
  wait "$y"
  stats after
  check_io
  report "policy=$pct $(cat m)"
  report "policy=$pct $(cat r)"
  kill "$a" "$b"
  wait "$a" || :
  wait "$b" || :
  sleep 1
done
report apps-finished
