arr = [1, 3, 4, 7, 9, 12, 15, 20]
target = 12
lo, hi = 0, len(arr) - 1
found = -1
while lo <= hi:
    mid = (lo + hi) // 2
    if arr[mid] == target:
        found = mid
        break
    if arr[mid] < target:
        lo = mid + 1
    else:
        hi = mid - 1
print(found)
