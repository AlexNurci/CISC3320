from pathlib import Path
import threading
from allocator import Allocator
from pipeline import PipelineShell


class MemoryShell(PipelineShell):
    def __init__(self):
        super().__init__()

        self.pool = Allocator(65536)
        self.pool_lock = threading.Lock()
        self.buffer = bytearray(65536)

    def handle_output(self, job):
        size = job.output.seek(0, 2)

        if not size:
            self.deliver(job, b'')
            return

        name = f'job{job.number}'

        try:
            with self.pool_lock:
                a, b = self.pool.alloc(name, size)

        except ValueError:
            self.say(f'[{job.number}] output dropped: allocator full')
            return

        try:
            self.say(f'[{job.number}] output buffer [{a}-{b})')

            job.output.seek(0)

            view = memoryview(self.buffer)[a:b]
            count = job.output.readinto(view)

            self.deliver(job, bytes(view[:count]))

        finally:
            with self.pool_lock:
                self.pool.free(name)

    def execute(self, words):
        if words[0] != 'memstat':
            return super().execute(words)

        with self.changed:
            active = [
                (j.number, j.process.pid)
                for j in self.jobs.values()
                if j.state in ('running', 'stopped')
            ]

        for number, pid in active:
            try:
                lines = Path(
                    f'/proc/{pid}/status'
                ).read_text().splitlines()

                data = {
                    x.split(':')[0]: x.split(':')[1].strip()
                    for x in lines
                    if x.startswith(('VmRSS:', 'VmSize:'))
                }

                self.say(
                    f'[{number}] PID {pid} '
                    f'RSS {data.get("VmRSS", "unavailable")} '
                    f'VSZ {data.get("VmSize", "unavailable")}'
                )

            except OSError:
                self.say(f'[{number}] process exited')

        with self.pool_lock:
            self.say('allocator:', self.pool.stats())

        return True

