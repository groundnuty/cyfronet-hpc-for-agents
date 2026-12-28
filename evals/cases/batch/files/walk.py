"""Random walk on a ring. Usage: python3 walk.py inputs/a.json"""
import json
import os
import socket
import sys

p = json.load(open(sys.argv[1]))
x, position, inside = p["seed"], 0, 0
for _ in range(p["steps"]):
    x = (1103515245 * x + 12345) % 2147483648
    position = (position + (1 if x >> 30 else -1)) % p["size"]
    inside += position < p["size"] // 2
name = os.path.basename(sys.argv[1]).split(".")[0]
print("%s,%d,%d,%s" % (name, inside, position, socket.gethostname().split(".")[0]))
