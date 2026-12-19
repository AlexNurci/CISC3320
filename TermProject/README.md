PyShell OS

Requirements

Linux and Python 3. No external Python libraries required.

Running

python3 pysh.py

Demonstration: sh demo.sh

Commands

command &

Background job

jobs

List jobs

fg N

Foreground job

bg N

Resume background job

kill N

Terminate job

submit command

Queue job

policy fcfs

Scheduling policy

schedule

Run queued jobs sequentially

pipeline

Run jobs concurrently

memstat

Memory statistics

history

Command history

alias hi=echo hello

Create alias

fsstat

File system statistics

fsls /logs

List job logs

fscat /logs/job1

Read job log

exit

Save and exit

Design

Shell: Linux processes, signals and waitpid for child cleanup.

Scheduling: FCFS with measured waiting and turnaround times.

Concurrency: Two workers and a bounded producer-consumer queue.

Memory: First-fit allocator with coalescing, a 65,536-byte output buffer pool and real /proc statistics.

File system: HW6 stores history, aliases and logs in a persistent disk image.

The job table and pending queue use a condition and RLock. The allocator and file system use separate locks. The worker queue provides its own synchronization.

Persistence and limitations

The disk image is saved after changes. Job numbers continue after restarting. Full memory or disk conditions produce warnings. Invalid disk images offer reformatting.

PyShell runs in user space and supports noninteractive commands. Output is displayed on completion. Only FCFS is implemented. The pipeline is a producer-consumer job queue, not a Unix pipe. Image saving is not journaled or crash-atomic.

Testing

Run sh demo.sh to reproduce the presentation evidence, including persistence after restarting.
