size = 4
buckets = [[] for _ in range(size)]


def put(key):
    index = key % size
    if key not in buckets[index]:
        buckets[index].append(key)


for key in [10, 7, 4, 13, 7, 22]:
    put(key)
print(buckets)
