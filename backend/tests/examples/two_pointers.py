arr = [1, 2, 4, 7, 11, 15]
target = 15
l, r = 0, len(arr) - 1
pair = None
while l < r:
    total = arr[l] + arr[r]
    if total == target:
        pair = (arr[l], arr[r])
        break
    if total < target:
        l += 1
    else:
        r -= 1
print(pair)
