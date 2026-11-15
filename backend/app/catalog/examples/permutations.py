nums = [1, 2, 3]
result = []


def permute(path, used):
    if len(path) == len(nums):
        result.append(path[:])
        return
    for i in range(len(nums)):
        if not used[i]:
            used[i] = True
            path.append(nums[i])
            permute(path, used)
            path.pop()
            used[i] = False


permute([], [False] * len(nums))
print(len(result))
