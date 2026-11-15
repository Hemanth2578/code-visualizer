arr = [4, 2, 2, 8, 3, 3, 1]
k = max(arr) + 1
count = [0] * k
for x in arr:
    count[x] += 1
out = []
for value in range(k):
    for _ in range(count[value]):
        out.append(value)
print(out)
