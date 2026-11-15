arr = [2, 1, 5, 1, 3, 2]
k = 3
window = sum(arr[:k])
best = window
for r in range(k, len(arr)):
    window += arr[r] - arr[r - k]
    best = max(best, window)
print(best)
