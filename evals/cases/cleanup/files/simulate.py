"""A slow simulation: one step a second for four minutes."""
import time

for step in range(240):
    print("step", step, flush=True)
    time.sleep(1)
