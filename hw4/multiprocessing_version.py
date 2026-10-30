
import multiprocessing as mp
import time
import random

PRODUCERS = 3
CONSUMERS = 3
ITEMS_PER_PRODUCER = 5
CAPACITY = 2


def producer(pid, buffer, produced):
    for i in range(ITEMS_PER_PRODUCER):
        time.sleep(random.uniform(0.01, 0.05))
        buffer.put((pid, i))

        with produced.get_lock():
            produced.value += 1

        print(f"[producer {pid}] produced item {i}", flush=True)

    print(f"[producer {pid}] finished", flush=True)


def consumer(cid, buffer, consumed):
    while True:
        item = buffer.get()

        if item is None:
            print(f"[consumer {cid}] received stop signal - exiting",
                  flush=True)
            break

        time.sleep(random.uniform(0.01, 0.05))

        with consumed.get_lock():
            consumed.value += 1

        print(f"[consumer {cid}] consumed item {item}", flush=True)


def main():
    buffer = mp.Queue(maxsize=CAPACITY)
    produced = mp.Value("i", 0)
    consumed = mp.Value("i", 0)

    start = time.perf_counter()

    consumers = [
        mp.Process(target=consumer, args=(i, buffer, consumed))
        for i in range(1, CONSUMERS + 1)
    ]

    producers = [
        mp.Process(target=producer, args=(i, buffer, produced))
        for i in range(1, PRODUCERS + 1)
    ]

    for p in consumers + producers:
        p.start()

    for p in producers:
        p.join()

    for _ in consumers:
        buffer.put(None)

    for p in consumers:
        p.join()

    elapsed = time.perf_counter() - start

    print(f"Produced: {produced.value}")
    print(f"Consumed: {consumed.value}")
    print(f"Items left: {buffer.qsize()}")
    print(f"Execution time: {elapsed:.4f} seconds")

    buffer.close()
    buffer.join_thread()


if __name__ == "__main__":
    main()

