#!/bin/bash
#SBATCH --job-name=spikes
#SBATCH --partition=plgrid
#SBATCH --account=<account>
#SBATCH --cpus-per-task=1
#SBATCH --mem=400M
#SBATCH --time=00:05:00
#SBATCH --output=spikes-%j.log

python3 spikes.py > result.txt
