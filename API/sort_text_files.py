import os
import shutil

def get_text_file_sizes(directory):
    """Retrieve all text files and their sizes."""
    text_files = []

    for root, _, files in os.walk(directory):
        for file in files:
            if file.endswith(".txt"):
                file_path = os.path.join(root, file)
                file_size = os.path.getsize(file_path)
                text_files.append((file_path, file_size))

    return sorted(text_files, key=lambda x: x[1])  # Sort by increasing size

def move_sorted_files(sorted_files, sorted_dir):
    """Move sorted text files to a new directory while maintaining structure."""
    if not os.path.exists(sorted_dir):
        os.makedirs(sorted_dir)

    for file_path, _ in sorted_files:
        relative_path = os.path.relpath(file_path, "output_texts")
        new_path = os.path.join(sorted_dir, relative_path)

        os.makedirs(os.path.dirname(new_path), exist_ok=True)
        shutil.move(file_path, new_path)

        print(f"Moved: {file_path} -> {new_path}")

# Define directories
output_text_dir = "output_texts"
sorted_output_dir = "sorted_output_texts"

# Get sorted list of text files by size
sorted_text_files = get_text_file_sizes(output_text_dir)

# Print sorted order
print("Sorted Text Files (by increasing size):")
for file_path, size in sorted_text_files:
    print(f"{file_path} - {size} bytes")

# Move files into sorted_output_texts directory
move_sorted_files(sorted_text_files, sorted_output_dir)

print("\nSorting and moving of text files completed!")
