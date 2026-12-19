from shell import Shell


class ScheduledShell(Shell):
    def __init__(self):
        super().__init__()
        self.pending = []

    def take_pending(self):
        with self.changed:
            jobs = self.pending[:]
            self.pending.clear()
            return jobs

    def report(self, j):
        with self.changed:
            if j.state == 'done':
                wait = j.started - j.submitted
                turnaround = j.ended - j.submitted

                self.say(
                    f'[{j.number}] wait {wait:.3f}s '
                    f'turnaround {turnaround:.3f}s'
                )

            else:
                self.say(f'[{j.number}] stopped; timing incomplete')

    def execute(self, words):
        if words[0] == 'submit':
            with self.changed:
                j = self.new_job(words[1:])
                self.pending.append(j)

            self.say(f'[{j.number}] queued')

        elif words[0] == 'schedule':
            for j in self.take_pending():
                self.launch(j)
                self.wait_job(j, True)
                self.report(j)

        elif words[0] == 'policy':
            if words[1:] not in ([], ['fcfs']):
                raise ValueError('only FCFS is implemented')

            self.say('policy: FCFS')

        else:
            return super().execute(words)

        return True
