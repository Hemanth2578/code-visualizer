arr = [4, 8, 15, 16, 23, 42]
target = 23
found = -1
for i in range(len(arr)):
    if arr[i] == target:
        found = i
        break
print(found)
