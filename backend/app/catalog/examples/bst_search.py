class Node:
    def __init__(self, key, left=None, right=None):
        self.key = key
        self.left = left
        self.right = right


root = Node(8, Node(3, Node(1), Node(6, Node(4))), Node(10, None, Node(14)))
target = 6
node = root
steps = 0
while node is not None and node.key != target:
    steps += 1
    if target < node.key:
        node = node.left
    else:
        node = node.right
print(node is not None, steps)
