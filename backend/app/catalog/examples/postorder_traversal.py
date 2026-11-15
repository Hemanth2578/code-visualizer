class Node:
    def __init__(self, key, left=None, right=None):
        self.key = key
        self.left = left
        self.right = right


root = Node(8, Node(3, Node(1), Node(6, Node(4))), Node(10, None, Node(14)))
out = []


def postorder(node):
    if node is None:
        return
    postorder(node.left)
    postorder(node.right)
    out.append(node.key)


postorder(root)
print(out)
