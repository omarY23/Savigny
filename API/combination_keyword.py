import csv
import itertools

# Read the input.csv file
try:
    with open('input.csv', 'r') as file:
        reader = csv.reader(file)
        text_cells = [cell for row in reader for cell in row if cell.strip()]
except FileNotFoundError:
    print("Error: input.csv file not found.")
    exit(1)

if not text_cells:
    print("Error: input.csv is empty or contains no valid data.")
    exit(1)

# Generate all possible combinations
all_combinations = []
for r in range(1, len(text_cells) + 1):
    all_combinations.extend(itertools.combinations(text_cells, r))

# Write combinations to keywords.csv
with open('keywords.csv', 'w', newline='') as file:
    writer = csv.writer(file)
    for combination in all_combinations:
        writer.writerow([' '.join(combination)])

print(f"All combinations have been written to keywords.csv")
