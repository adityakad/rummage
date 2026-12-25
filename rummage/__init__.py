"""Rummage has to fit in a free server's 512 MB, so it's strict about memory from the first import."""
import ctypes
import os
import sys

os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')      # numpy sets memory aside for every thread it might use

if sys.platform == 'linux':
    # Linux keeps memory a program has finished with, in case it's wanted again. This hands big pieces straight back.
    try:
        tune = ctypes.CDLL(None).mallopt
        tune(-8, 2)                                     # M_ARENA_MAX: at most two pools, not eight for every processor
        tune(-3, 128 * 1024)                            # M_MMAP_THRESHOLD
        tune(-1, 128 * 1024)                            # M_TRIM_THRESHOLD
    except (AttributeError, OSError):
        pass                                            # some small Linuxes don't have it, and that's fine
