class Node:
    def __init__(self, key, left=None, right=None):
        self.key = key
        self.left = left
        self.right = right


def min_node(node):
    while node.left is not None:
        node = node.left
    return node


def delete(node, key):
    if node is None:
        return None
    if key < node.key:
        node.left = delete(node.left, key)
    elif key > node.key:
        node.right = delete(node.right, key)
    else:
        if node.left is None:
            return node.right
        if node.right is None:
            return node.left
        successor = min_node(node.right)
        node.key = successor.key
        node.right = delete(node.right, successor.key)
    return node


def inorder(node, out):
    if node is not None:
        inorder(node.left, out)
        out.append(node.key)
        inorder(node.right, out)


root = Node(8, Node(3, Node(1), Node(6, Node(4))), Node(10, None, Node(14)))
root = delete(root, 3)
keys = []
inorder(root, keys)
print(keys)
