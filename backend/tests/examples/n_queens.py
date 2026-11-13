n = 4
cols = []
count = 0


def safe(row, col):
    for r in range(row):
        if cols[r] == col or abs(cols[r] - col) == row - r:
            return False
    return True


def place(row):
    global count
    if row == n:
        count += 1
        return
    for col in range(n):
        if safe(row, col):
            cols.append(col)
            place(row + 1)
            cols.pop()


place(0)
print(count)
