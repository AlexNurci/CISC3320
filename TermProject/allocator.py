import argparse


class Allocator:
    def __init__(self, size=1000):
        if size <= 0:
            raise ValueError("pool size must be positive")

        self.size = size
        self.holes = [(0, size)]
        self.used = {}
        self.freed = set()
        self.policy = "first"

    def set_policy(self, policy):
        if policy not in ("first", "best", "worst"):
            raise ValueError("invalid policy")

        self.policy = policy

    def alloc(self, name, size):
        if name in self.used:
            raise ValueError("duplicate name")

        if size <= 0:
            raise ValueError("size must be positive")

        choices = [
            (a, b) for a, b in self.holes
            if b - a >= size
        ]

        if not choices:
            raise ValueError("out of memory")

        if self.policy == "first":
            a, b = choices[0]

        elif self.policy == "best":
            a, b = min(
                choices,
                key=lambda h: (h[1] - h[0], h[0])
            )

        else:
            a, b = min(
                choices,
                key=lambda h: (h[0] - h[1], h[0])
            )

        self.holes.remove((a, b))

        if a + size < b:
            self.holes.append((a + size, b))
            self.holes.sort()

        self.used[name] = (a, a + size)
        self.freed.discard(name)

        self.check()
        return self.used[name]

    def free(self, name):
        if name not in self.used:
            if name in self.freed:
                raise ValueError("double free")
            raise ValueError("unknown name")

        block = self.used.pop(name)
        self.freed.add(name)

        self.holes.append(block)
        self.holes.sort()

        merged = []

        for a, b in self.holes:
            if merged and merged[-1][1] == a:
                merged[-1] = (merged[-1][0], b)
            else:
                merged.append((a, b))

        self.holes = merged

        self.check()
        return block

    def stats(self):
        free = sum(b - a for a, b in self.holes)

        largest = max(
            (b - a for a, b in self.holes),
            default=0
        )

        return {
            "pool": self.size,
            "used": self.size - free,
            "free": free,
            "holes": len(self.holes),
            "largest": largest,
            "fragmentation":
                100 * (1 - largest / free) if free else 0
        }

    def memory_map(self):
        return sorted(
            [(a, b, "free") for a, b in self.holes] +
            [(a, b, n) for n, (a, b) in self.used.items()]
        )

    def check(self):
        end = 0

        for a, b, name in self.memory_map():
            assert a == end and b > a
            end = b

        assert end == self.size

        assert all(
            x[1] < y[0]
            for x, y in zip(self.holes, self.holes[1:])
        )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--size", type=int, default=1000)
    args = parser.parse_args()

    try:
        pool = Allocator(args.size)
    except ValueError as e:
        parser.error(str(e))

    while True:
        try:
            words = input("alloc> ").split()
        except (EOFError, KeyboardInterrupt):
            break

        if not words:
            continue

        try:
            cmd = words[0]

            if cmd == "exit" and len(words) == 1:
                break

            elif cmd == "alloc" and len(words) == 3:
                a, b = pool.alloc(words[1], int(words[2]))
                print(f"{words[1]}: {b-a} bytes at [{a}-{b})")

            elif cmd == "free" and len(words) == 2:
                pool.free(words[1])
                print(words[1], "freed")

            elif cmd == "policy" and len(words) == 2:
                pool.set_policy(words[1])
                print("policy:", pool.policy + "-fit")

            elif cmd == "stats" and len(words) == 1:
                s = pool.stats()

                print(
                    "pool {pool} used {used} free {free} "
                    "holes {holes}".format(**s)
                )

                print(
                    "largest hole {largest} "
                    "fragmentation {fragmentation:.1f}%"
                    .format(**s)
                )

                print(
                    "free list:",
                    " ".join(f"[{a}-{b})" for a, b in pool.holes)
                )

            elif cmd == "map" and len(words) == 1:
                for a, b, name in pool.memory_map():
                    print(f"[{a}-{b}) {name} {b-a} bytes")

            else:
                raise ValueError("invalid command")

        except ValueError as e:
            print("Error:", e)


if __name__ == "__main__":
    main()
