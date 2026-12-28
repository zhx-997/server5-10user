import numpy as np


def pairs(values):
    """Pack consecutive INT16 values, placing the first in the low halfword."""
    halves = np.asarray(values, dtype=np.int64).ravel() & 0xffff
    if halves.size % 2:
        raise ValueError("A 32-bit write needs two INT16 values")
    return halves[::2] | (halves[1::2] << 16)


def emit(path, words):
    """Write a 32-bit word per line for the RTL testbench."""
    data = np.asarray(words, dtype=np.int64).ravel() & 0xffffffff
    path.write_bytes("".join(f"{int(value):08x}\n" for value in data).encode("ascii"))
