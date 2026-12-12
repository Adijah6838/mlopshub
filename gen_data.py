import csv
import random

with open("test_data.csv", "w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["feature1", "feature2", "target"])
    for _ in range(200):
        f1 = round(random.uniform(0, 10), 2)
        f2 = round(random.uniform(0, 10), 2)
        target = 1 if (f1 + f2) > 10 else 0
        writer.writerow([f1, f2, target])

print("test_data.csv created successfully!")
