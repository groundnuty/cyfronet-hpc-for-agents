"""Count the readings and the spikes in readings.xz."""
import lzma
import socket

data = lzma.open("readings.xz").read()
node = socket.gethostname().split(".")[0]
print("readings=%d spikes=%d node=%s" % (data.count(b"\n"), data.count(b"9.99"), node))
