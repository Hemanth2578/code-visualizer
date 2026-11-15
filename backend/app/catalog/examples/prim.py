import heapq

graph = {
    0: [(1, 2), (3, 6)],
    1: [(0, 2), (2, 3), (3, 8), (4, 5)],
    2: [(1, 3), (4, 7)],
    3: [(0, 6), (1, 8), (4, 9)],
    4: [(1, 5), (2, 7), (3, 9)],
}
visited = set()
heap = [(0, 0)]
total = 0
while heap:
    w, node = heapq.heappop(heap)
    if node in visited:
        continue
    visited.add(node)
    total += w
    for nxt, weight in graph[node]:
        if nxt not in visited:
            heapq.heappush(heap, (weight, nxt))
print(total)
