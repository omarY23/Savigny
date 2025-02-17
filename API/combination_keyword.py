import csv
import itertools

# Read the keywords.csv file
try:
    with open('keywords.csv', 'r') as file:
        reader = csv.reader(file)
        keywords = [row[0] for row in reader if row]
except FileNotFoundError:
    print("Error: keywords.csv file not found.")
    exit(1)

if not keywords:
    print("Error: keywords.csv is empty or contains no valid data.")
    exit(1)

# Generate combinations with a maximum length of 4
all_combinations = []
for r in range(1, min(len(keywords), 4) + 1):  # Limiting to max 4 elements
    all_combinations.extend(itertools.combinations(keywords, r))

# Write combinations to output.csv
with open('keywords_combinations.csv', 'w', newline='') as file:
    writer = csv.writer(file)
    for combination in all_combinations:
        writer.writerow([','.join(combination)])

print("Combinations (up to 4 elements) have been written to keywords_combinations.csv")
