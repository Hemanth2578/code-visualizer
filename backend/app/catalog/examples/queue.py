from collections import deque

queue = deque()
served = []
for customer in [3, 7, 1, 9]:
    queue.append(customer)
while queue:
    served.append(queue.popleft())
print(served)
