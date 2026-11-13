arr = [2, 1, 5, 3, 4]
n = len(arr)
bit = [0] * (n + 1)


def update(i, delta):
    while i <= n:
        bit[i] += delta
        i += i & -i


def prefix(i):
    total = 0
    while i > 0:
        total += bit[i]
        i -= i & -i
    return total


for index, value in enumerate(arr):
    update(index + 1, value)
print(prefix(4))
