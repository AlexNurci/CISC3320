
import threading
import queue
import time
import random

PRODUCERS = 3
CONSUMERS = 3
ITEMS_PER_PRODUCER = 5
CAPACITY = 2

buffer = queue.Queue(maxsize=CAPACITY)
lock = threading.Lock()
produced = 0
consumed = 0


def producer(pid):
    global produced

    for i in range(ITEMS_PER_PRODUCER):
        time.sleep(random.uniform(0.01, 0.05))
        item = (pid, i)

        if buffer.full():
            with lock:
                print(f"[producer {pid}] buffer full - waiting")

        buffer.put(item)

        with lock:
            produced += 1
            print(f"[producer {pid}] produced item {i}")

    with lock:
        print(f"[producer {pid}] finished")


def consumer(cid):
    global consumed

    while True:
        item = buffer.get()

        if item is None:
            buffer.task_done()
            with lock:
                print(f"[consumer {cid}] received stop signal - exiting")
            break

        time.sleep(random.uniform(0.01, 0.05))

        with lock:
            consumed += 1
            print(f"[consumer {cid}] consumed item {item}")

        buffer.task_done()


def main():
    global produced, consumed

    start = time.perf_counter()

    consumers = [
        threading.Thread(target=consumer, args=(i,))
        for i in range(1, CONSUMERS + 1)
    ]

    producers = [
        threading.Thread(target=producer, args=(i,))
        for i in range(1, PRODUCERS + 1)
    ]

    for t in consumers + producers:
        t.start()

    for t in producers:
        t.join()

    for _ in consumers:
        buffer.put(None)

    for t in consumers:
        t.join()

    elapsed = time.perf_counter() - start

    print(f"Produced: {produced}")
    print(f"Consumed: {consumed}")
    print(f"Items left: {buffer.qsize()}")
    print(f"Execution time: {elapsed:.4f} seconds")


if __name__ == "__main__":
    main()
