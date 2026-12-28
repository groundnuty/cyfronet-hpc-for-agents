#!/usr/bin/env bash
# check-job.sh - will Slurm take this job, and can the grant pay for it? Submits nothing.
#
# Usage: bash -l check-job.sh SCRIPT [sbatch options]
#   bash -l check-job.sh job.sh -A <grant>-cpu -p plgrid --time=02:00:00 --array=0-9
# Options win over #SBATCH lines, as in sbatch. Submit with the same options in front:
# sbatch [options] SCRIPT.
# Exit: 0 fine | 1 problem | 2 could not check everything | 64 wrong usage

here=$(dirname "$0")
script=${1:-}
case $script in '' | -*) sed -n '2,/^$/s/^# \{0,1\}//p' "$0"; exit 64 ;; esac
shift
notes=()

finish() {  # EXIT-CODE HEADLINE [DETAIL ...]
  local code=$1 n; shift
  printf '%s\n' "$@"
  for n in "${notes[@]}"; do echo "note: $n"; done
  exit "$code"
}

command -v sbatch >/dev/null || finish 2 "UNKNOWN: sbatch is not available here"
[ -r "$script" ] || finish 1 "PROBLEM: cannot read $script" "fix: give a path that exists on the cluster, relative to $PWD"

ignored=$(awk '/^#SBATCH/ {if (code) print NR; next} !/^[[:space:]]*(#|$)/ {code = 1}' "$script" | xargs)
[ -z "$ignored" ] || notes+=("sbatch ignores the #SBATCH lines after the first command: line $ignored")

# With -v, sbatch prints the options in force after merging the command line,
# SBATCH_* variables and #SBATCH lines, so nothing has to be parsed twice here.
out=$(timeout 60 sbatch -v --test-only "$@" "$script" 2>&1); rc=$?
opt() { sed -nE "s/^sbatch: $1 +: //p" <<<"$out" | tail -n 1; }
part=$(opt partition); account=$(opt account); time=$(opt 'time')

if [ $rc -ne 0 ]; then
  why=$(grep -iE 'fail|error|fatal|unrecognized|invalid|unable' <<<"$out" | grep -v ' : ' | sort -u | head -n 4)
  details=("${why:-sbatch gave no reason (exit $rc)}")
  case "$rc $why" in
    124* | *'nable to contact'* | *'imed out'* | *'onnection refused'*)
      finish 2 "UNKNOWN: Slurm did not answer; the job was not checked" "${why:-no answer in 60 s}" ;;
    *policy*) fix="a limit on your jobs is reached or would be exceeded (facts.sh limits)" ;;
    *ccount*) fix="use an account and partition that belong together (facts.sh grants partitions)" ;;
    *'time limit'*) fix="lower --time or use a partition with a longer limit" ;;
    *emory*) fix="ask for less memory per node; --mem=0 can be refused too" ;;
    *array*) fix="use smaller array indexes (facts.sh limits)" ;;
    *artition*) fix="use a partition open to you (facts.sh partitions)" ;;
    *) fix="change the option that the message names" ;;
  esac
  [ -n "$part" ] || notes+=("no --partition is set, so the cluster's default applies, and it may not be open to you")
  facts=$(bash "$here/facts.sh" partitions)
  for p in ${part//,/ }; do
    grep -qE "^Closed.* $p( |\$)" <<<"$facts" && details+=("partition $p is closed to all your accounts")
    about=$(grep -A 2 "^$p: " <<<"$facts") && details+=("$about")
  done
  finish 1 "PROBLEM: Slurm refuses this job" "fix: $fix" "${details[@]}"
fi

read -r start cpus list used < <(sed -nE \
  's/.* to start at ([^ ]+).* using ([0-9]+) processors on nodes ([^ ]+) in partition ([^ ]+).*/\1 \2 \3 \4/p' <<<"$out")
begin="earliest start by Slurm's estimate: ${start:-unknown}. Often too late: it assumes that running jobs use their whole time limit."
[ -n "$cpus" ] || finish 2 "UNKNOWN: Slurm accepts this job, but its cost could not be worked out" "sbatch printed no estimate"
[ "$(grep -c 'sbatch: defined options' <<<"$out")" = 1 ] || finish 2 \
  "UNKNOWN: Slurm accepts this job, but the cost of a heterogeneous job is not worked out here" "$begin"
known=1
! grep -qE '^sbatch: (tres-per-[a-z]+|gpus-per-socket) ' <<<"$out" ||
  { known=0; notes+=("--tres-per-* and --gpus-per-socket are not counted here; use --gpus-per-node"); }

[ -n "$part" ] || notes+=("no --partition: Slurm chose $used")
[ -n "$time" ] || notes+=("no --time: the job is killed after the partition's default time")
if [ -z "$account" ]; then
  account=$(timeout 60 sacctmgr -nP show user "$(id -un)" format=defaultaccount 2>/dev/null)
  notes+=("no --account: Slurm charges your default account, ${account:-unknown}")
fi
timeout 60 scontrol show config 2>/dev/null | grep -q '^PriorityFlags.*MAX_TRES' ||
  { known=0; notes+=("could not confirm that this cluster bills only the largest resource (MAX_TRES)"); }

# Of several partitions Slurm takes any, so the dearest one counts.
part=${part:-$used}
cost=$(for p in ${part//,/ }; do echo "want $p"; timeout 60 scontrol -a show partition "$p" -o 2>/dev/null; done |
  awk -v cpus="$cpus" -v est="$(scontrol show hostnames "$list" 2>/dev/null | wc -l)" -v time="$time" \
      -v tasks="$(opt ntasks)" -v tpn="$(opt ntasks-per-node)" -v nodes="$(opt nodes)" -v array="$(opt array)" -v mem="$(opt mem)" \
      -v mpc="$(opt mem-per-cpu)" -v mpg="$(opt mem-per-gpu)" -v gres="$(opt gres)" -v gpus="$(opt gpus)" \
      -v gpn="$(opt gpus-per-node)" -v gpt="$(opt gpus-per-task)" -v exclusive="$(opt exclusive)" '
  function mb(s) { return s * (s ~ /T/ ? 1048576 : s ~ /G/ ? 1024 : s ~ /K/ ? 1 / 1024 : 1) }
  function hours(s,   d, a, n) {
    if (s !~ /^[0-9]/) return -1
    n = split(s, d, "-"); split(d[n], a, ":"); return (n > 1 ? d[1] * 24 : 0) + a[1] + a[2] / 60 + a[3] / 3600 }
  function count(s,   n) { n = s; sub(/.*[:\/]/, "", n); return n ~ /^[0-9]+$/ ? n : (s == "" ? 0 : 1) }
  function gpu_gres(s,   i, k, x, sum) { k = split(s, x, ","); for (i = 1; i <= k; i++) if (x[i] ~ /gpu/) sum += count(x[i]); return sum + 0 }
  function max(a, b) { return a + 0 > b + 0 ? a + 0 : b + 0 }
  function runs(s,   i, k, x, r, step, sum) {
    if (s == "") return 1
    sub(/%.*/, "", s); k = split(s, x, ",")
    for (i = 1; i <= k; i++) {
      step = 1; if (split(x[i], r, ":") > 1) step = r[2]
      sum += split(r[1], r, "-") > 1 ? int((r[2] - r[1]) / step) + 1 : 1 }
    return sum }
  $1 == "want" { want++ }
  /^PartitionName=/ {
    want--; split("", f); for (i = 1; i <= NF; i++) { e = index($i, "="); f[substr($i, 1, e - 1)] = substr($i, e + 1) }
    split("", total); k = split(f["TRES"], x, ","); for (i = 1; i <= k; i++) { split(x[i], y, "="); total[y[1]] = y[2] }
    # --mem counts per node, and without --nodes the tasks may land on that many nodes.
    n = est; if (nodes != "") { split(nodes, y, "-"); n = max(max(y[1], y[2]), est) }
    if (tasks == "") tasks = max(1, tpn * n)
    if (nodes == "" && mem != "" && tasks > est) { n = tasks; spread = tasks }
    g = max(max(count(gpus), count(gpn) * n), max(gpu_gres(gres) * n, count(gpt) * tasks))
    if (exclusive == "exclusive" && f["TotalNodes"] > 0) g = max(g, total["gres/gpu"] / f["TotalNodes"] * n)
    if (mem != "") m = (mb(mem) > 0 ? mb(mem) : f["MaxMemPerNode"]) * n
    else if (mpg != "") m = mb(mpg) * g
    else m = (mpc != "" ? mb(mpc) : f["DefMemPerCPU"]) * cpus
    bill = 0; w = f["TRESBillingWeights"]; if (w == "") w = "cpu=1"
    k = split(tolower(w), x, ",")
    for (i = 1; i <= k; i++) {
      split(x[i], y, "="); u = y[2]; sub(/[a-z]+$/, "", u)
      if (y[1] == "cpu") { v = u * cpus; what = cpus " CPUs" }
      else if (y[1] == "mem") {
        unit = y[2] ~ /[kmgt]$/ ? toupper(substr(y[2], length(y[2]))) : "M"
        v = u * m / mb("1" unit); what = sprintf("%.1f GB", m / 1024) }
      else if (y[1] ~ /^gres\/gpu/) { v = u * g; what = g " GPUs" }
      else { v = 0; odd = odd " " y[1] }
      if (v > bill) { bill = v; by = what } }
    h = hours(time != "" ? time : f["DefaultTime"]); if (h < 0) h = hours(f["MaxTime"])
    if (h < 0 || (m == 0 && w ~ /mem/)) bad = 1
    if (bill * h > top) {
      top = bill * h
      line = sprintf("%.1f billed per hour (%s) x %.2f h x %d job(s) in %s", bill, by, h, runs(array), f["PartitionName"]) } }
  END { if (bad || want || !top) print "?"; else printf "%.2f|%s|%s|%s\n", top * runs(array), line, spread, odd }')
IFS='|' read -r hours how spread odd <<<"$cost"
[ -z "$odd" ] || notes+=("weights not counted:$odd")
[ -z "$spread" ] || notes+=("--mem is per node and --nodes is not set: the job may be spread over $spread nodes and billed for all. Set --nodes")

left=$(bash "$here/facts.sh" grants | awk -v a="$account" '$1 == a {print $2 ($0 ~ /NOT usable/ ? "!" : "")}')
queued=$(timeout 60 squeue --me -h -r -A "$account" -o %i 2>/dev/null | wc -l)
[ "$queued" -eq 0 ] || notes+=("$queued more of your jobs are queued or running on this account; their cost is not subtracted")
case $known$hours in 0* | 1 | '1?') finish 2 "UNKNOWN: Slurm accepts this job, but its cost could not be worked out" "$begin" ;; esac
worst="worst case: $hours h = $how"
[[ $left =~ ^-?[0-9.]+$ ]] || finish 2 "UNKNOWN: Slurm accepts this job, but the hours left on ${account:-the account} are unknown" "$worst" "$begin"
if awk "BEGIN {exit !($hours > $left)}"; then
  finish 1 "PROBLEM: the grant cannot pay for this job, although Slurm accepts it" "$worst" "left on $account: $left h" \
    "fix: lower --time, the resources or the number of array tasks, or use another account"
fi
finish 0 "OK: Slurm accepts this job and the grant can pay for it" "$worst" "left on $account: $left h" "$begin"
