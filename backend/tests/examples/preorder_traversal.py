class Node:
    def __init__(self, key, left=None, right=None):
        self.key = key
        self.left = left
        self.right = right


root = Node(8, Node(3, Node(1), Node(6, Node(4))), Node(10, None, Node(14)))
out = []


def preorder(node):
    if node is None:
        return
    out.append(node.key)
    preorder(node.left)
    preorder(node.right)


preorder(root)
print(out)
