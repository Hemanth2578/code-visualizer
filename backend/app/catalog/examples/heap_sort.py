def sift_down(arr, i, n):
    while True:
        largest = i
        l = 2 * i + 1
        r = 2 * i + 2
        if l < n and arr[l] > arr[largest]:
            largest = l
        if r < n and arr[r] > arr[largest]:
            largest = r
        if largest == i:
            return
        arr[i], arr[largest] = arr[largest], arr[i]
        i = largest


arr = [5, 2, 9, 1, 7, 3]
n = len(arr)
for i in range(n // 2 - 1, -1, -1):
    sift_down(arr, i, n)
for end in range(n - 1, 0, -1):
    arr[0], arr[end] = arr[end], arr[0]
    sift_down(arr, 0, end)
print(arr)
