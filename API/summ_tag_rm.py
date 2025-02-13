import os
import re

def extract_text_from_file(file_path):
    """
    Reads a file and extracts text after the first </think> tag
    and before the second <think> tag if it exists.
    If there is only one <think> block, extracts everything after its closing </think>.
    """
    try:
        with open(file_path, "r", encoding="utf-8") as file:
            text = file.read()

        # Find the first think block
        think_pattern = re.compile(r'<think>.*?</think>', re.DOTALL)
        think_matches = think_pattern.findall(text)

        if not think_matches:
            return "No <think> block found in the document."

        # Find where the first </think> closes
        first_think_end = text.find(think_matches[0]) + len(think_matches[0])

        # Check for the second <think> tag after the first closing </think>
        second_think_start = text.find('<think>', first_think_end)

        if second_think_start != -1:
            # Extract text between first </think> and second <think>
            extracted_text = text[first_think_end:second_think_start].strip()
        else:
            # Extract everything after the first </think>
            extracted_text = text[first_think_end:].strip()

        return extracted_text

    except FileNotFoundError:
        return "Error: File not found!"
    except Exception as e:
        return f"Error: {str(e)}"

# Process All Files in ./output_summaries/ and Save Output
def process_all_files_and_save(directory, output_file):
    """Extract content from all .txt files in the given directory and save the output."""
    if not os.path.exists(directory):
        print(f"⚠️ Error: Directory '{directory}' does not exist.")
        return

    txt_files = [f for f in os.listdir(directory) if f.endswith(".txt")]

    if not txt_files:
        print(f"⚠️ No .txt files found in '{directory}'.")
        return

    extracted_contents = []

    for file_name in txt_files:
        file_path = os.path.join(directory, file_name)
        extracted_content = extract_text_from_file(file_path)

        # Append extracted content with file reference
        extracted_contents.append(f"{extracted_content}\n\n\n{'=' * 80}\n\n\n")

    # Write extracted content to the output file
    with open(output_file, "w", encoding="utf-8") as out_file:
        out_file.writelines(extracted_contents)

    print(f"✅ Extracted summaries saved to {output_file}")

# Run the script for all files in ./output_summaries/ and save to extracted_summaries.txt
if __name__ == "__main__":
    process_all_files_and_save("./output_summaries/", "extracted_summaries.txt")
