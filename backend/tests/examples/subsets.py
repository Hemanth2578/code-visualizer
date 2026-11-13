nums = [1, 2, 3]
result = []
path = []


def backtrack(start):
    result.append(path[:])
    for i in range(start, len(nums)):
        path.append(nums[i])
        backtrack(i + 1)
        path.pop()


backtrack(0)
print(len(result))
