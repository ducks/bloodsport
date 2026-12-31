def within_deadline(t: int, limit: int) -> bool:
    return t <= limit


def clamp(x: int, low: int, high: int) -> int:
    if x < low:
        return low
    if x > high:
        return high
    return x


def bucket_index(x: int, width: int) -> int:
    return x // width


def wrap_index(x: int, length: int) -> int:
    return x % length


def sum_even(xs: list[int]) -> int:
    total = 0
    for x in xs:
        if x % 2 == 0:
            total += x
    return total


def first_max_index(xs: list[int]) -> int:
    best = -1
    for i in range(len(xs)):
        if best == -1 or xs[i] > xs[best]:
            best = i
    return best


def longest_run(xs: list[int]) -> int:
    best = 0
    current = 0
    for i in range(len(xs)):
        if i > 0 and xs[i] == xs[i - 1]:
            current += 1
        else:
            current = 1
        if current > best:
            best = current
    return best


def count_rises(xs: list[int]) -> int:
    count = 0
    for i in range(1, len(xs)):
        if xs[i] > xs[i - 1]:
            count += 1
    return count


def stable_unique(xs: list[int]) -> list[int]:
    out = []
    for x in xs:
        if x not in out:
            out.append(x)
    return out


def rotate_left(xs: list[int], offset: int) -> list[int]:
    if not xs:
        return []
    start = offset % len(xs)
    return xs[start:] + xs[:start]


def is_balanced(s: str) -> bool:
    depth = 0
    for ch in s:
        if ch == '(':
            depth += 1
        else:
            depth -= 1
        if depth < 0:
            return False
    return depth == 0


def parse_duration(s: str) -> int:
    if len(s) < 2 or s[-1] not in "sm":
        return -1
    value = 0
    for ch in s[:-1]:
        if ch < "0" or ch > "9":
            return -1
        value = value * 10 + int(ch)
    if s[-1] == "m":
        return value * 60
    return value
