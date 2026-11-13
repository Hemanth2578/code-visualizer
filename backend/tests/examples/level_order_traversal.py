from collections import deque


class Node:
    def __init__(self, key, left=None, right=None):
        self.key = key
        self.left = left
        self.right = right


root = Node(8, Node(3, Node(1), Node(6, Node(4))), Node(10, None, Node(14)))
out = []
queue = deque([root])
while queue:
    node = queue.popleft()
    out.append(node.key)
    if node.left is not None:
        queue.append(node.left)
    if node.right is not None:
        queue.append(node.right)
print(out)
