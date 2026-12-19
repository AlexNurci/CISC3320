import os
import shlex
import signal
import subprocess
import tempfile
import threading
import time
from dataclasses import dataclass


@dataclass
class Job:
    number: int
    args: list
    submitted: float
    process: object = None
    output: object = None
    state: str = 'queued'
    started: float = 0
    ended: float = 0
    watcher: object = None


class Shell:
    def __init__(self):
        self.jobs = {}
        self.next_id = 1
        self.changed = threading.Condition(threading.RLock())
        self.print_lock = threading.Lock()
        self.foreground = None

    def say(self, *args):
        with self.print_lock:
            print(*args, flush=True)

    def new_job(self, args):
        if not args:
            raise ValueError('missing command')

        with self.changed:
            job = Job(self.next_id, args, time.perf_counter())
            self.jobs[job.number] = job
            self.next_id += 1
            return job

    def launch(self, job):
        with self.changed:
            job.output = tempfile.TemporaryFile()
            job.started = time.perf_counter()

            try:
                job.process = subprocess.Popen(
                    job.args,
                    stdin=subprocess.DEVNULL,
                    stdout=job.output,
                    stderr=subprocess.STDOUT,
                    start_new_session=True
                )

            except OSError as e:
                job.output.write(str(e).encode())
                job.state = 'finishing'
                job.ended = time.perf_counter()

            else:
                job.state = 'running'
                job.watcher = threading.Thread(
                    target=self.reap,
                    args=(job,)
                )

                self.say(
                    f'[{job.number}] PID {job.process.pid} '
                    f'{shlex.join(job.args)}'
                )

                job.watcher.start()
                return

        self.finish(job)

    def reap(self, job):
        while True:
            _, status = os.waitpid(
                job.process.pid,
                os.WUNTRACED | os.WCONTINUED
            )

            with self.changed:
                if os.WIFSTOPPED(status):
                    job.state = 'stopped'

                elif os.WIFCONTINUED(status):
                    job.state = 'running'

                else:
                    job.process.returncode = os.waitstatus_to_exitcode(status)
                    job.ended = time.perf_counter()
                    job.state = 'finishing'
                    break

                self.changed.notify_all()

        self.finish(job)

    def finish(self, job):
        try:
            self.handle_output(job)

        except Exception as e:
            self.say('Output error:', e)

        finally:
            job.output.close()

            with self.changed:
                job.state = 'done'
                self.changed.notify_all()

    def handle_output(self, job):
        job.output.seek(0)
        self.deliver(job, job.output.read())

    def deliver(self, job, data):
        if data:
            self.say(data.decode(errors='replace').rstrip())

    def wait_job(self, job, foreground=False):
        if foreground:
            self.foreground = job

        try:
            with self.changed:
                while job.state not in ('done', 'stopped'):
                    self.changed.wait()

        finally:
            if foreground:
                self.foreground = None

    def send(self, job, sig):
        with self.changed:
            if job.state not in ('running', 'stopped'):
                return

            try:
                os.killpg(job.process.pid, sig)

            except ProcessLookupError:
                return

            if sig == signal.SIGCONT:
                job.state = 'running'

    def forward(self, sig, frame):
        if self.foreground is not None:
            self.send(self.foreground, sig)

        elif sig == signal.SIGINT:
            raise KeyboardInterrupt

    def execute(self, words):
        cmd = words[0]

        if cmd == 'exit':
            return False

        if cmd == 'jobs':
            with self.changed:
                for j in self.jobs.values():
                    self.say(
                        f'[{j.number}] {j.state} '
                        f'{shlex.join(j.args)}'
                    )

        elif cmd in ('fg', 'bg', 'kill'):
            if len(words) != 2:
                raise ValueError(cmd + ' JOB_NUMBER')

            with self.changed:
                j = self.jobs.get(int(words[1].lstrip('%')))

                if j is None or j.state not in ('running', 'stopped'):
                    raise ValueError('no active job')

            sig = signal.SIGKILL if cmd == 'kill' else signal.SIGCONT
            self.send(j, sig)

            if cmd == 'fg':
                self.wait_job(j, True)

        else:
            background = words[-1] == '&'
            job = self.new_job(words[:-1] if background else words)

            self.launch(job)

            if not background:
                self.wait_job(job, True)

        return True

    def before(self, line):
        return shlex.split(line)

    def close(self):
        with self.changed:
            jobs = list(self.jobs.values())

        for j in jobs:
            self.send(j, signal.SIGKILL)

        for j in jobs:
            if j.watcher:
                j.watcher.join()

    def run(self):
        signal.signal(signal.SIGINT, self.forward)
        signal.signal(signal.SIGTSTP, self.forward)

        try:
            while True:
                try:
                    line = input('pysh> ').strip()

                    if not line:
                        continue

                    words = self.before(line)

                    if words and not self.execute(words):
                        break

                except EOFError:
                    break

                except KeyboardInterrupt:
                    self.say('Interrupted')

                except (ValueError, OSError) as e:
                    self.say('Error:', e)

        finally:
            self.close()
