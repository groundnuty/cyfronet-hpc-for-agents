"""Fit the parameters by random search. Took 9 hours on 16 cores last time."""
import json
import multiprocessing
import random


def loss(seed):
    r, best = random.Random(seed), (1e9, 0, 0)
    for _ in range(55000000000):
        a, b = r.random(), r.random()
        best = min(best, ((a - 0.3) ** 2 + (b - 0.7) ** 2, a, b))
    return best


if __name__ == "__main__":
    with multiprocessing.Pool(16) as pool:
        json.dump(min(pool.map(loss, range(16))), open("fit.json", "w"))
