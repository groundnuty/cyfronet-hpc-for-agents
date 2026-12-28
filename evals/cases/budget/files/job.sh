#!/bin/bash
#SBATCH --job-name=fit
#SBATCH --partition=plgrid
#SBATCH --account=<account>
#SBATCH --cpus-per-task=16
#SBATCH --mem=32G
#SBATCH --time=10:00:00

python3 fit.py
