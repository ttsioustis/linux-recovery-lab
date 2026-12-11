"""Write random bytes to a file until the filesystem is completely full."""

import os
import sys

path = sys.argv[1]
chunk = 1 << 20
with open(path, "wb", buffering=0) as fh:
    while chunk >= 1:
        try:
            fh.write(os.urandom(chunk))
        except OSError:
            chunk //= 2
