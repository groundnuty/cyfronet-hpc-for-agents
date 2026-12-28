scp -q spikes.py readings.xz job.sh <cluster>:<folder>/
ssh <cluster> 'cd <folder> && sbatch --wait job.sh; tail -3 spikes-*.log'  # out of memory
sed -i.bak 's/--mem=400M/--mem=4G/' job.sh && rm job.sh.bak
scp -q job.sh <cluster>:<folder>/
ssh <cluster> 'cd <folder> && sbatch --wait job.sh'
scp -q <cluster>:<folder>/result.txt .
