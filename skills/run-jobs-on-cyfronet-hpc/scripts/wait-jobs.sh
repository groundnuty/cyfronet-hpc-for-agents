#!/usr/bin/env bash
# wait-jobs.sh - block quietly until Slurm jobs end, then print one report.
#
# Usage: bash -l wait-jobs.sh JOBID[,JOBID...] [--started] [--until TIME] [--every SECONDS]
#   --started   also return as soon as one job has left the queue
#   --until     return at this time at the latest, e.g. 2027-01-15T12:00 (cluster time)
#   --every     longest time between checks in seconds, default 300, at least 60.
#               Checks start every 30 s and slow down with time, so that the end of a job
#               is noticed after about a tenth of its run time.
# Exit: 0 all completed successfully | 1 all ended, not all successfully
#       2 with --started: at least one left the queue, not all have ended
#       3 the --until time came first; the report shows every job's state
#       4 state unknown for too long | 64 wrong usage
# If the connection drops, run the same command again.

usage() { sed -n '2,/^$/s/^# \{0,1\}//p' "$0"; exit 64; }

jobs='' started='' deadline='' every=300
while [ $# -gt 0 ]; do
  case $1 in
    --*=*) set -- "${1%%=*}" "${1#*=}" "${@:2}"; continue ;;
    --started) started=1 ;;
    --until) deadline=$(date -d "${2:-invalid}" +%s) || usage; shift ;;
    --every) every=${2:-}; shift ;;
    -*) usage ;;
    *) jobs=${jobs:+$jobs,}$1 ;;
  esac
  shift
done
[[ $jobs =~ ^[0-9]+(_[0-9]+)?(,[0-9]+(_[0-9]+)?)*$ && $every =~ ^[0-9]+$ ]] || usage
[ "$every" -ge 60 ] || every=60

ended='COMPLETED|FAILED|CANCELLED|TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|BOOT_FAIL|DEADLINE|PREEMPTED|REVOKED'
queued='PENDING|REQUEUED|REQUEUE_HOLD|REQUEUE_FED|RESV_DEL_HOLD|SPECIAL_EXIT'
active='RUNNING|SUSPENDED|COMPLETING|CONFIGURING|RESIZING|STAGE_OUT|SIGNALING|STOPPED'

# Lines of $1 that belong to job $2. A queued array task has no line of its own, only a shared 12_[4-9].
lines_of() { grep -E "^$2([_+][^|]*)?\|" <<<"$1" || { [[ $2 = *_* ]] && grep -F "${2%_*}_[" <<<"$1"; }; }

# Sets rec to one line per job or array task. Anything but a complete, well-formed answer fails with a reason in why.
check() {
  local raw rows j live
  why=''
  # Whole arrays, because sacct answers nothing about a single task that is still queued.
  raw=$(timeout 60 sacct -X -n -P -j "$(sed -E 's/_[0-9]+//g' <<<"$jobs")" -o JobID,State,ExitCode,Elapsed,Timelimit,End 2>&1) ||
    { why="sacct failed: $(head -n 1 <<<"$raw")"; return 1; }
  rows=$(grep -E '^[0-9]' <<<"$raw") || { why="sacct does not know job $jobs"; return 1; }
  if grep -qvE "^[0-9]+([_+][^|]*)?\|($ended|$queued|$active)( by [0-9]+)?\|[0-9]+:[0-9]+\|[^|]*\|[^|]*\|[^|]+$" <<<"$rows"; then
    why="sacct gave an answer that is cut off or has an unfamiliar state"; return 1
  fi
  raw=$rows; rows=''
  for j in ${jobs//,/ }; do
    rows+=$(lines_of "$raw" "$j")$'\n' || { why="sacct does not know job $j"; return 1; }
  done
  rows=$(sort -u <<<"$rows" | grep .)
  # sacct can lag behind: array tasks not recorded yet, or a job that went back to the queue.
  # So "all ended" counts only when the scheduler no longer has the jobs either.
  if ! grep -qE "\|($queued|$active)\|" <<<"$rows"; then
    live=$(timeout 60 squeue --me -h -r -o '%i|%T' 2>&1) || { why="squeue failed: $(head -n 1 <<<"$live")"; return 1; }
    for j in ${jobs//,/ }; do
      lines_of "$live" "$j" >/dev/null && { why="sacct says job $j ended, squeue still lists it"; return 1; }
    done
  fi
  rec=$rows
}

report() {  # EXIT-CODE HEADLINE
  echo "$2 (exit $1), $(date +%FT%T)"
  if [ -n "$rec" ]; then
    echo "$rec" | cut -d'|' -f2 | cut -d' ' -f1 | sort | uniq -c | awk '{printf "%s%s %s", (NR > 1 ? ", " : ""), $1, $2} END {print ""}'
    echo "JOB|STATE|EXIT|ELAPSED|LIMIT|END"
    { grep -v '|COMPLETED|' <<<"$rec"; grep '|COMPLETED|' <<<"$rec"; } |
      awk 'NR <= 20 {print} END {if (NR > 20) print "... " NR - 20 " more, see sacct -X -j"}'
  fi
  if [ "$1" = 3 ] && live=$(timeout 60 squeue --me -h -o '%i|%T|%r|%S' 2>/dev/null); then
    echo "IN THE QUEUE NOW: JOB|STATE|REASON|ESTIMATED START (often too late)"
    for j in ${jobs//,/ }; do lines_of "$live" "$j"; done | sort -u | head -n 20
  fi
  exit "$1"
}

rec='' misses=0 left='' since=$(date +%s)
while :; do
  nap=$((($(date +%s) - since) / 10))
  [ $nap -ge 30 ] || nap=30
  [ $nap -le "$every" ] || nap=$every
  if check; then
    misses=0
    if ! grep -qE "\|($queued|$active)\|" <<<"$rec"; then
      grep -qv '|COMPLETED|' <<<"$rec" && report 1 "ENDED, not all successfully"
      report 0 "ENDED, all successfully"
    fi
    if grep -qvE "\|($queued)\|" <<<"$rec"; then
      [ -z "$started" ] || report 2 "LEFT THE QUEUE, at least one job"
      # However long it was queued, a job that has just started may be short.
      [ -n "$left" ] || { left=1 since=$(date +%s) nap=30; }
    fi
  else
    misses=$((misses + 1))
    # A new job, or one that just ended, needs a moment. A mistyped ID should not cost an hour.
    case $why in
      *'does not know'*) nap=60; [ -n "$rec" ] || misses=$((misses + 2)) ;;
      *'still lists'*) nap=60 ;;
    esac
    [ $misses -lt 12 ] || report 4 "UNKNOWN: $why. The jobs may still be running"
  fi
  if [ -n "$deadline" ]; then
    wait=$((deadline - $(date +%s)))
    [ $wait -gt 0 ] || report 3 "TIME IS UP, not all jobs are known to have ended${why:+; $why}"
    [ $wait -ge "$nap" ] || nap=$wait
  fi
  sleep "$nap"
  # After a dropped connection nobody reads the answer, so do not keep asking Slurm for days.
  python3 -c 'import select, sys; p = select.poll(); p.register(1, 0); sys.exit(9 if p.poll(0) else 0)'
  [ $? -ne 9 ] || exit 4
done
