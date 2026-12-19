import queue
import threading
from scheduler import ScheduledShell


class PipelineShell(ScheduledShell):
    def execute(self, words):
        if words[0] != 'pipeline':
            return super().execute(words)

        jobs = self.take_pending()
        buffer = queue.Queue(maxsize=2)

        def worker():
            while True:
                j = buffer.get()

                try:
                    if j is None:
                        return

                    self.launch(j)
                    self.wait_job(j)
                    self.report(j)

                finally:
                    buffer.task_done()

        workers = [
            threading.Thread(target=worker)
            for _ in range(2)
        ]

        for t in workers:
            t.start()

        for j in jobs:
            buffer.put(j)

        for _ in workers:
            buffer.put(None)

        buffer.join()

        for t in workers:
            t.join()

        self.say(
            f'pipeline finished: {len(jobs)} jobs, '
            f'{buffer.qsize()} items left'
        )

        return True
