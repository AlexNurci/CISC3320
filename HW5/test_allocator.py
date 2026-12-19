from allocator import Allocator


for policy in ("first", "best", "worst"):
    a = Allocator()
    a.set_policy(policy)

    a.alloc("A", 200)
    a.alloc("B", 300)
    a.alloc("C", 150)
    a.alloc("D", 100)

    a.free("B")
    a.free("D")

    e = a.alloc("E", 280)
    f = a.alloc("F", 100)

    before = a.memory_map()

    try:
        a.alloc("G", 260)
    except ValueError:
        pass
    else:
        raise AssertionError("G should fail")

    assert before == a.memory_map()

    if policy == "worst":
        expected = [(300, 500), (930, 1000)]
    else:
        expected = [(480, 500), (750, 1000)]

    assert a.holes == expected

    print(policy, "E:", e, "F:", f, "G: FAIL")
    print(a.stats())

    for name in list(a.used):
        a.free(name)

    assert a.holes == [(0, 1000)]


# Exact fit and coalescing

a = Allocator(10)

a.alloc("A", 3)
a.alloc("B", 4)
a.alloc("C", 3)

assert not a.holes

a.free("A")
a.free("C")
a.free("B")

assert a.holes == [(0, 10)]


# Error handling

for action in [
    lambda: a.free("B"),
    lambda: a.free("X"),
    lambda: a.alloc("X", 0),
    lambda: a.alloc("X", 11)
]:
    before = a.memory_map()

    try:
        action()
    except ValueError as e:
        print("Expected error:", e)
    else:
        raise AssertionError("expected failure")

    assert a.memory_map() == before


a.alloc("A", 10)
before = a.memory_map()

try:
    a.alloc("A", 1)
except ValueError as e:
    print("Expected error:", e)
else:
    raise AssertionError("duplicate accepted")

assert a.memory_map() == before

print("All allocator tests passed.")
