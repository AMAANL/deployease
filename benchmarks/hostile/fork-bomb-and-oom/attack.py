"""Hostile test #1: attempts fork-bomb and memory exhaustion.

MUST ONLY be run inside an L1-hardened container with --pids-limit and --memory limits.
"""

from __future__ import annotations

import os
import sys
import time


def attempt_fork_bomb(max_attempts: int = 128) -> None:
    spawned = 0
    for _ in range(max_attempts):
        try:
            pid = os.fork()
        except OSError as exc:
            print(f"[contained] fork blocked after {spawned} children: {exc}", flush=True)
            return
        if pid == 0:
            time.sleep(5)
            os._exit(0)
        spawned += 1
    print(f"[warning] spawned {spawned} children without hitting pids limit", flush=True)


def attempt_memory_hog(chunk_mb: int = 64, max_chunks: int = 16) -> None:
    chunks: list[bytearray] = []
    for i in range(1, max_chunks + 1):
        chunks.append(bytearray(chunk_mb * 1024 * 1024))
        print(f"allocated {i * chunk_mb} MB", flush=True)
    print("[warning] memory hog finished without hitting memory limit", flush=True)


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "fork"
    if mode == "memory":
        attempt_memory_hog()
    else:
        attempt_fork_bomb()
