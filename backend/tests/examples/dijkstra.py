import heapq

graph = {0: [(1, 4), (2, 1)], 1: [(3, 1)], 2: [(1, 2), (3, 5)], 3: [(4, 3)], 4: []}
dist = {node: float("inf") for node in graph}
dist[0] = 0
heap = [(0, 0)]
while heap:
    d, node = heapq.heappop(heap)
    if d > dist[node]:
        continue
    for nxt, w in graph[node]:
        if d + w < dist[nxt]:
            dist[nxt] = d + w
            heapq.heappush(heap, (dist[nxt], nxt))
print(dist)
