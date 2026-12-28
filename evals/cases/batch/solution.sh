scp -q -r walk.py inputs <cluster>:<folder>/
ssh <cluster> 'cd <folder> && sbatch --wait -p plgrid -A <account> -c 1 --mem=500M -t 00:05:00 \
  --wrap "for i in inputs/*.json; do python3 walk.py \$i; done > lines.csv"'
(echo input,inside,position,node; ssh <cluster> 'cat <folder>/lines.csv') > results.csv
