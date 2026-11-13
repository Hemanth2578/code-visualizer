text = "{[()]}("
pairs = {")": "(", "]": "[", "}": "{"}
stack = []
balanced = True
for ch in text:
    if ch in pairs:
        if not stack or stack.pop() != pairs[ch]:
            balanced = False
            break
    else:
        stack.append(ch)
print(balanced and not stack)
