#!/usr/bin/env python3
"""What the library is worth: against the same in plain Python, and against NumPy if it is installed.
First: fang build --lib fast.fang -o fast"""
import array, math, random, time
import fast
try: import numpy
except ImportError: numpy = None

def best(*jobs, rounds=5):
    """Seconds of each, the best of several rounds, in turn, so that a busy moment does not hit only one of them."""
    low = [math.inf] * len(jobs)
    for _ in range(rounds):
        for i, job in enumerate(jobs):
            t = time.perf_counter(); job(); low[i] = min(low[i], time.perf_counter() - t)
    return low

def times(n, f, *a):
    def go():
        for _ in range(n): f(*a)
    return go

def line(what, *all):
    print(f"{what:44}" + "".join(f"{name} {t * unit:9.{digits}f} {short}   " for name, t, (unit, digits, short) in all))

MS, NS = (1e3, 2, "ms"), (1e9, 0, "ns")

# ---- what a call costs
def nothing(): pass
def add(a, b): return a + b
N = 200_000
plain, there, plain2, there2 = best(times(N, nothing), times(N, fast.nothing), times(N, add, 1, 2), times(N, fast.add, 1, 2))
line("a call that does nothing", ("Python", plain / N, NS), ("Fang", there / N, NS))
line("add(1, 2)", ("Python", plain2 / N, NS), ("Fang", there2 / N, NS))
few = array.array("d", [1, 2, 3])
line("spread of 3 numbers in an array", ("Fang", best(times(N // 10, fast.spread, few))[0] / (N // 10), NS))

# ---- texts
def distance(a, b):
    row = list(range(len(b) + 1))
    for i, x in enumerate(a):
        corner, row[0] = row[0], i + 1
        for j, y in enumerate(b):
            above = row[j + 1]
            row[j + 1] = min(min(above, row[j]) + 1, corner + (x != y))
            corner = above
    return row[-1]

rnd = random.Random(1)
words = ["".join(rnd.choices("etaoinshrdlucmfw", k=rnd.randint(3, 12))) for _ in range(20_000)]
text = "\n".join(words)
slow, one, quick = best(lambda: min(range(len(words)), key=lambda i: distance("information", words[i])), lambda: min(range(len(words)), key=lambda i: fast.distance("information", words[i])), lambda: fast.nearest("information", text), rounds=3)
assert min(range(len(words)), key=lambda i: distance("information", words[i])) == fast.nearest("information", text)
line("nearest of 20,000 words", ("Python", slow, MS), ("Fang, a call per word", one, MS), ("Fang, one call", quick, MS))

# ---- numbers
def smooth(xs, by):
    level = xs[0]
    for i, x in enumerate(xs):
        level += (x - level) * by
        xs[i] = level
def spread(xs):
    mean = total = 0.0
    for i, x in enumerate(xs):
        d = x - mean
        mean += d / (i + 1)
        total += d * (x - mean)
    return [mean, math.sqrt(total / len(xs))]

xs = array.array("d", (rnd.gauss(5, 2) for _ in range(1_000_000)))
a, b = xs[:], xs[:]; smooth(a, 0.1); fast.smooth(b, 0.1); assert a == b and spread(xs) == fast.spread(xs)
slow, quick = best(lambda: smooth(a, 0.1), lambda: fast.smooth(b, 0.1), rounds=3)
line("smooth 1,000,000 numbers", ("Python", slow, MS), ("Fang", quick, MS))
as_list = list(xs)
slow, quick, copied = best(lambda: spread(xs), lambda: fast.spread(xs), lambda: fast.spread(as_list), rounds=3)
line("spread of 1,000,000 numbers", ("Python", slow, MS), ("Fang", quick, MS), ("Fang, from a list", copied, MS))
if numpy:
    ns = numpy.array(xs)
    theirs, ours = best(lambda: (ns.mean(), ns.std()), lambda: fast.spread(ns))
    line("spread of 1,000,000 numbers", ("NumPy", theirs, MS), ("Fang", ours, MS))
else: print("(NumPy is not installed)")
