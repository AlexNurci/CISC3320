import json
import shlex
import threading
from memory import MemoryShell
from toyfs import ToyFS, FSError


class PersistentShell(MemoryShell):
    def __init__(self, image):
        super().__init__()

        self.image = image
        self.fs_lock = threading.RLock()

        try:
            self.fs = ToyFS(image)

        except (FSError, OSError) as e:
            print('Image error:', e)

            if input('Reformat image? (yes/no) ') != 'yes':
                raise SystemExit(1)

            self.fs = ToyFS()

        for path in ('/logs', '/etc'):
            try:
                self.fs.mkdir(path)

            except FSError as e:
                if str(e) != 'exists':
                    raise

        self.aliases = {}

        try:
            self.aliases = json.loads(
                self.fs.read('/etc/aliases')
            )

        except FSError:
            pass

        numbers = [
            int(n[3:])
            for n, _ in self.fs.ls('/logs')
            if n.startswith('job') and n[3:].isdigit()
        ]

        try:
            numbers.append(
                int(self.fs.read('/etc/lastjob'))
            )

        except (FSError, ValueError):
            pass

        self.next_id = max(numbers, default=0) + 1
        self.fs.save(self.image)

    def store(self, path, data):
        with self.fs_lock:
            self.fs.write(path, data)
            self.fs.save(self.image)

    def new_job(self, args):
        job = super().new_job(args)

        try:
            self.store(
                '/etc/lastjob',
                str(job.number).encode()
            )

        except (FSError, OSError) as e:
            self.say('Counter not saved:', e)

        return job

    def deliver(self, job, data):
        super().deliver(job, data)

        try:
            self.store(f'/logs/job{job.number}', data)

        except (FSError, OSError) as e:
            self.say(f'[{job.number}] log dropped:', e)

    def before(self, line):
        try:
            with self.fs_lock:
                try:
                    old = self.fs.read('/history')

                except FSError:
                    old = b''

                self.store(
                    '/history',
                    old + line.encode() + b'\n'
                )

        except (FSError, OSError) as e:
            self.say('History not saved:', e)

        words = shlex.split(line)

        if words and words[0] in self.aliases:
            words = (
                shlex.split(self.aliases[words[0]])
                + words[1:]
            )

        return words

    def execute(self, words):
        cmd = words[0]

        try:
            if cmd == 'history':
                with self.fs_lock:
                    self.say(
                        self.fs.read('/history').decode()
                    )

            elif cmd == 'alias':
                if len(words) == 1:
                    self.say(self.aliases)

                else:
                    name, sep, value = ' '.join(
                        words[1:]
                    ).partition('=')

                    if not sep or not name or not value or ' ' in name:
                        raise ValueError('alias NAME=COMMAND')

                    if not shlex.split(value):
                        raise ValueError('empty alias')

                    updated = dict(self.aliases)
                    updated[name] = value

                    self.store(
                        '/etc/aliases',
                        json.dumps(updated).encode()
                    )

                    self.aliases = updated

            elif cmd == 'fsstat':
                with self.fs_lock:
                    self.say(self.fs.fsstat())

            elif cmd == 'fsls' and len(words) == 2:
                with self.fs_lock:
                    entries = self.fs.ls(words[1])

                for name, size in entries:
                    self.say(name, size)

            elif cmd == 'fscat' and len(words) == 2:
                with self.fs_lock:
                    self.say(
                        self.fs.read(words[1]).decode(
                            errors='replace'
                        )
                    )

            else:
                return super().execute(words)

        except (FSError, OSError) as e:
            self.say('File system error:', e)

        return True

    def close(self):
        super().close()
        self.fs.save(self.image)
