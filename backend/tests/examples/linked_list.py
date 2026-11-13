class ListNode:
    def __init__(self, val, next=None):
        self.val = val
        self.next = next


head = None
for val in [4, 3, 2, 1]:
    head = ListNode(val, head)
node = head
total = 0
while node is not None:
    total += node.val
    node = node.next
print(total)
