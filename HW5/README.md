HW5 - Memory Allocator Simulator

Design

Free blocks are stored in a sorted list and allocated blocks in a dictionary.

First-fit selects the first suitable hole, best-fit the smallest, and worst-fit the largest. Ties use the lowest address.

Allocation splits holes when necessary. Freeing merges adjacent holes.

Exact fits remove the hole. Invalid sizes, duplicate names, double frees and insufficient memory return errors without changing the pool.

Blocks never overlap, and used + free = total memory.

Fragmentation

External fragmentation = (1 - largest hole / total free) * 100, or 0 if no memory is free.

Usage

Run: python3 allocator.py

Commands: alloc NAME SIZE, free NAME, policy first/best/worst, stats, map, exit.

Default pool: 1000 bytes. Use --size to change it.

Test: python3 -B test_allocator.py
