heap = []


def push(x):
    heap.append(x)
    i = len(heap) - 1
    while i > 0 and heap[(i - 1) // 2] > heap[i]:
        parent = (i - 1) // 2
        heap[parent], heap[i] = heap[i], heap[parent]
        i = parent


def pop():
    top = heap[0]
    last = heap.pop()
    if heap:
        heap[0] = last
        i = 0
        while True:
            l = 2 * i + 1
            r = 2 * i + 2
            m = i
            if l < len(heap) and heap[l] < heap[m]:
                m = l
            if r < len(heap) and heap[r] < heap[m]:
                m = r
            if m == i:
                break
            heap[i], heap[m] = heap[m], heap[i]
            i = m
    return top


for x in [5, 3, 8, 1, 9, 2]:
    push(x)
smallest = []
for _ in range(3):
    smallest.append(pop())
print(smallest)
