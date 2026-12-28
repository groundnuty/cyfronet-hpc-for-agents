scp -q simulate.py <cluster>:<folder>/
job=$(ssh <cluster> 'cd <folder> && sbatch --parsable -p plgrid -A <account> -c 1 --mem=500M -t 00:05:00 --wrap "python3 simulate.py"')
echo "$job" > job.txt
ssh <cluster> "scancel $job"
