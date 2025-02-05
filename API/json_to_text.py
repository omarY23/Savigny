import os
import json
from bs4 import BeautifulSoup


def extract_text_from_html(html_content):
    """Extract text from HTML content using BeautifulSoup"""
    soup = BeautifulSoup(html_content, 'html.parser')
    return soup.get_text(separator=' ', strip=True)


def extract_text_from_json(json_file):
    """Extract all text from a JSON file that contains HTML content."""
    with open(json_file, 'r', encoding='utf-8') as file:
        data = json.load(file)

    extracted_text = []

    for key, value in data.items():
        if isinstance(value, str):  # If value is a string, extract text
            extracted_text.append(extract_text_from_html(value))

    return ' '.join(extracted_text)


def process_json_files(input_dir, output_dir):
    """Recursively process JSON files in input_dir and save extracted text in output_dir"""
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    for root, _, files in os.walk(input_dir):
        for file in files:
            if file.endswith(".json"):
                json_file_path = os.path.join(root, file)
                extracted_text = extract_text_from_json(json_file_path)

                # Create corresponding directory structure in output_dir
                relative_path = os.path.relpath(json_file_path, input_dir)
                output_text_file = os.path.join(output_dir, os.path.splitext(relative_path)[0] + ".txt")
                output_text_dir = os.path.dirname(output_text_file)

                if not os.path.exists(output_text_dir):
                    os.makedirs(output_text_dir)

                with open(output_text_file, "w", encoding="utf-8") as text_file:
                    text_file.write(extracted_text)

                print(f"Processed: {json_file_path} -> {output_text_file}")


# Define input and output directories
input_directory = "./data/POSH ACT"  # Change this path as needed
output_directory = "./output_texts"  # Directory where extracted text files will be saved

# Run the processing function
process_json_files(input_directory, output_directory)

print("Text extraction complete. All outputs saved in", output_directory)
