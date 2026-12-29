import os
import shutil
import subprocess
import time
from pathlib import Path

import psutil


class Monitor:
    def __init__(self, scratch=None):
        self.scratch = Path(scratch) if scratch else Path.cwd()
        self.worker = psutil.Process()
        self.peak = 0
        self.vram = 0
        self.update = 0
        self.metrics = {}
        psutil.cpu_percent()

    def read(self):
        if time.monotonic() < self.update:
            return self.metrics
        self.update = time.monotonic() + 3
        rss = 0
        for proc in [self.worker, *self.worker.children(recursive=True)]:
            try:
                rss += proc.memory_info().rss
            except psutil.Error:
                pass
        self.peak = max(self.peak, rss // 1024**2)
        self.metrics = dict(
            cpu=psutil.cpu_percent(),
            ram=rss // 1024**2,
            peak=self.peak,
            free=shutil.disk_usage(self.scratch if self.scratch.is_dir() else Path.cwd()).free
            // 1024**2,
        )
        if smi := shutil.which("nvidia-smi"):
            try:
                raw = subprocess.check_output(
                    [
                        smi,
                        "-i",
                        "0",
                        "--query-gpu=utilization.gpu,memory.used,memory.total",
                        "--format=csv,noheader,nounits",
                    ],
                    timeout=2,
                    creationflags=0x08000000 if os.name == "nt" else 0,
                )
                gpu, used, total = map(int, raw.split(b","))
                self.vram = max(self.vram, used)
                self.metrics.update(gpu=gpu, vram=used, total=total, peakVram=self.vram)
            except (OSError, subprocess.SubprocessError, ValueError):
                pass
        return self.metrics
