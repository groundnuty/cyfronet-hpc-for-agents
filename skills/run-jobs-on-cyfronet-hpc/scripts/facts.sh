#!/usr/bin/env bash
# facts.sh - what this cluster offers you right now. Read-only.
#
# Usage: bash -l facts.sh [SECTION ...]
#   grants      accounts for sbatch -A, hours left and used, end dates
#   quotas      disk space and file counts
#   partitions  where your accounts may submit, time limits, idle nodes, billing
#   limits      jobs per user, array size, time between SIGTERM and SIGKILL
#   jobs        your queued and running jobs
#   scratch     when $SCRATCH is deleted, and when you last submitted a job
#   tools       site commands and container tools on this login node
# Without a section it prints a short overview.
# "unknown: ..." means that a command failed or is missing. Nothing is guessed.

me=$(id -un)
# Prints the output of a command, or "unknown: reason" with status 1.
ask() {
  local out rc
  command -v "$1" >/dev/null || { echo "unknown: $1 is not available here"; return 1; }
  out=$(timeout 60 "$@" 2>&1); rc=$?
  [ $rc -eq 0 ] || { echo "unknown: $1 failed (exit $rc) $(head -n 1 <<<"$out")"; return 1; }
  awk '{gsub(/\033\[[0-9;]*[A-Za-z]/, "")} NF' <<<"$out"
}

# Output lands in a model's context, so every section has a ceiling.
short() { awk '{n += length($0) + 1; if (n > 2900) more++; else print} END {if (more) print "... " more " more lines not shown"}'; }

grants() {
  local out acc
  out=$(ask hpc-grants --active) || { echo "$out"; return; }
  acc=$(ask sacctmgr -nP show assoc "user=$me" format=account) || { echo "$acc"; acc='?'; }
  # check-job.sh reads the first two columns and the words NOT usable.
  awk -v acc="$acc" '
    function num(s) { gsub(/[^0-9.]/, "", s); return s }
    function flush() {
      if (name != "" && hours != "") printf "%-32s %11.1f %11.1f %10d  %s  %s\n", name, hours - used, used, hours, end,
        status (acc == "?" || name in ok ? "" : ", NOT usable: Slurm has no such account for you")
      name = hours = ""; used = 0 }
    BEGIN { n = split(acc, a, "\n"); for (i = 1; i <= n; i++) ok[a[i]]
            printf "%-32s %11s %11s %10s  %-10s  %s\n", "ACCOUNT", "HOURS_LEFT", "USED", "GRANTED", "ENDS", "STATUS" }
    /^Grant:/ { flush(); grant = $2 }
    /^ *Group:/ { groups = groups "\nGroup storage of " grant ": $PLG_GROUPS_STORAGE/" $2 }
    /^ *Allocation:/ { flush(); name = $2; sub(/,$/, "", name) }
    /^ *status:/ { status = $2 }
    /end:/ { end = $NF }
    /^ *hours:/ { hours = num($0) }
    /^ *consumed resources:/ { sub(/,.*/, ""); used = num($0) }
    END { flush(); print substr(groups, 2) }' <<<"$out"
  echo "Without -A, Slurm charges $(ask sacctmgr -nP show user "$me" format=defaultaccount)"
}

quotas() {
  # An unused group directory still counts as one file.
  ask hpc-fs | awk '
    /^unknown/ { print; seen++ }
    $1 ~ /^\$/ && $5 == "|" { seen++
      if ($6 <= 1 && $4 + 0 <= 50 && $8 + 0 <= 50) { g = $1; gsub(/.*\(|\).*/, "", g); rest = rest " " g " (" $3 ")"; next }
      printf "%s: %s of %s (%s), %s\n", $1, $2, $3, $4, ($7 > 0 ? $6 " of " $7 " files (" $8 ")" : $6 " files, no limit") }
    END { if (!seen) print "unknown: hpc-fs printed no quota lines"
          if (rest) print "Empty group directories (limit):" rest }'
}

# One line per partition: closed|name, or
# open|name|qos|max time|default time|max MB per node|billing weights|your accounts that may use it
access() {
  local parts acc
  parts=$(ask scontrol -a show partition -o) || { echo "$parts"; return 1; }
  acc=$(ask sacctmgr -nP show assoc "user=$me" format=account) || { echo "$acc"; return 1; }
  awk -v acc="$acc" -v groups="$(id -Gn)" '
    function common(list, mine, n,   i, k, x, hit, have) {
      k = split(list, x, ","); for (i = 1; i <= k; i++) have[x[i]]
      for (i = 1; i <= n; i++) if (list == "ALL" || mine[i] in have) hit = hit (hit ? "," : "") mine[i]
      return hit }
    BEGIN { na = split(acc, a, "\n"); ng = split(groups, g, " ") }
    /^PartitionName=/ {
      split("", f); for (i = 1; i <= NF; i++) { p = index($i, "="); f[substr($i, 1, p - 1)] = substr($i, p + 1) }
      use = common(f["AllowAccounts"], a, na)
      if (f["State"] != "UP" || use == "" || common(f["AllowGroups"], g, ng) == "") { print "closed|" f["PartitionName"]; next }
      w = f["TRESBillingWeights"]; if (w == "") w = "cpu=1 (none set)"
      print "open|" f["PartitionName"] "|" f["QoS"] "|" f["MaxTime"] "|" f["DefaultTime"] "|" f["MaxMemPerNode"] "|" w "|" use
    }' <<<"$parts"
}

partitions() {
  { ask sinfo -a -h -o 'nodes|%R|%A|%D|%C|%c|%m|%G'; access; } | awk -F'|' '
    /^unknown/ { print }
    $1 == "nodes" {
      split($3, n, "/"); split($5, c, "/"); idle[$2] += n[2]; all[$2] += $4; cpus[$2] += c[2]
      gsub(/\([^)]*\)/, "", $8); s = $6 " CPUs, " $7 " MB" ($8 == "" ? "" : ", " $8)
      if (index(shape[$2], s) == 0) shape[$2] = shape[$2] (shape[$2] ? " or " : "") s }
    $1 == "closed" { closed = closed " " $2 }
    $1 == "open" {
      free = ($2 in all) ? idle[$2] " of " all[$2] " nodes idle" (shape[$2] ~ /gpu/ ? "" : ", " cpus[$2] " CPUs idle") : "idle nodes unknown"
      print $2 ": max time " $4 ", default " $5 ", " free
      print "  node: " (shape[$2] ? shape[$2] : "unknown") ($6 ~ /^[0-9]+$/ ? ", jobs get at most " $6 " MB per node" : "")
      print "  billing " $7 "; -A " $8 }
    END { if (closed) print "Closed to your accounts or groups:" closed
          print "Billed per hour: the largest of weight x amount (CPUs, memory, GPUs), not the sum." }'
}

limits() {
  { ask scontrol show config | sed 's/ *= /|/'
    ask sacctmgr -nP show qos format=name,maxjobspu,maxsubmitpu,maxtrespu,maxwall | sed 's/^/qos|/'
    ask sacctmgr -nP show assoc "user=$me" format=account,maxjobs,maxsubmit,qos | sed 's/^/account|/'
    access; } | awk -F'|' '
    function say(run, all, tres, wall,   s) {
      s = (run ? ", " run " running" : "") (all ? ", " all " queued and running" : "") (tres ? ", in total " tres : "")
      s = s (wall ? ", max time " wall : ""); return s ? "at most " substr(s, 3) : "no limit per user" }
    /unknown: / { sub(/^[a-z]+\|/, ""); print }
    $1 == "MaxArraySize" { print "Largest array index: " $2 - 1 }
    $1 == "KillWait" { print "At the time limit: SIGTERM, then SIGKILL after " $2 }
    $1 == "qos" { limit[$2] = say($3, $4, $5, $6) }
    $1 == "account" { print "account " $2 ": " say($3, $4) "; --qos can be " $5; split($5, q, ","); for (i in q) mine[q[i]] }
    $1 == "open" { print "partition " $2 ": " ($3 in limit ? limit[$3] : "no limit per user") }
    END { for (i in mine) if (limit[i] ~ /at most/) print "with --qos=" i ": " limit[i] }'
}

jobs() {
  ask squeue --me -h -o '%i|%P|%T|%M of %l|%r|%j' |
    awk 'NR == 1 && !/^unknown/ {print "JOB|PARTITION|STATE|TIME|REASON|NAME"} 1; END {if (!NR) print "No queued or running jobs"}'
}

scratch() {
  local rules last
  rules=$(awk 'tolower($0) ~ /scratch.*policy/ {on = 1} on && /^====/ {exit} on && NF' /etc/motd 2>/dev/null)
  echo "${rules:-unknown: no \$SCRATCH policy found in /etc/motd}"
  last=$(ask sacct -X -n -P -S now-60days -o Submit) || { echo "Your last job: $last"; return; }
  last=$(sort <<<"$last" | tail -n 1); [ -n "$last" ] || { echo "Your last job here: over 60 days ago, or never"; return; }
  echo "Your last job here: submitted $last, $((($(date +%s) - $(date -d "$last" +%s)) / 86400)) full days ago"
}

tools() {
  local t dir found=''
  dir=$(dirname "$(command -v hpc-grants)")
  if [ "$dir" = . ]; then echo "unknown: no site commands, hpc-grants is not in PATH"; else echo "Site commands in $dir:" "$dir"/*; fi | sed "s| $dir/| |g"
  # The command cannot say this itself: it has no help option and acts at once.
  [ ! -e "$dir/hpc-scratch" ] || echo "Do not try hpc-scratch: any argument, even --help, moves \$SCRATCH."
  for t in apptainer singularity podman docker enroot; do command -v "$t" >/dev/null && found="$found $t"; done
  echo "Container tools on this login node:${found:- none}. Compute nodes can differ."
}

if [ $# -eq 0 ]; then
  echo "$(hostname -s), $(ask sinfo --version), $(date +%FT%T%z)"
  for section in grants quotas jobs; do "$section" | awk -v s="$section" 'NR <= 12 {print} END {if (NR > 12) print "... " NR - 12 " more lines: facts.sh " s}'; done
  scratch | tail -n 1
  echo "More: facts.sh partitions | limits | jobs | scratch | tools"
fi
for section in "$@"; do
  case $section in
    grants | quotas | partitions | limits | jobs | scratch | tools) echo "== $section"; "$section" | short ;;
    *) sed -n '2,/^$/s/^# \{0,1\}//p' "$0"; exit 64 ;;
  esac
done
