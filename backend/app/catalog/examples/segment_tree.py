arr = [2, 1, 5, 3, 4]
n = len(arr)
tree = [0] * (2 * n)
for i in range(n):
    tree[n + i] = arr[i]
for i in range(n - 1, 0, -1):
    tree[i] = tree[2 * i] + tree[2 * i + 1]


def query(lo, hi):
    total = 0
    lo += n
    hi += n
    while lo < hi:
        if lo % 2 == 1:
            total += tree[lo]
            lo += 1
        if hi % 2 == 1:
            hi -= 1
            total += tree[hi]
        lo //= 2
        hi //= 2
    return total


print(query(1, 4))
