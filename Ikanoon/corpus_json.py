import json
import os
from bs4 import BeautifulSoup

def clean_html_content(html_content):
    """Clean HTML content and return formatted text"""
    soup = BeautifulSoup(html_content, 'html.parser')
    text = soup.get_text(separator='\n', strip=True)
    cleaned_lines = [line.strip() for line in text.split('\n') if line.strip()]
    return '\n\n'.join(cleaned_lines)

def process_json_files(input_dir, output_file):
    """Process all JSON files into a single output file"""
    try:
        with open(output_file, 'w', encoding='utf-8') as combined_f:
            # Write file header
            combined_f.write("COMBINED LEGAL DOCUMENTS\n")
            combined_f.write("="*40 + "\n\n")
            
            # Counter for document numbering
            doc_count = 1
            
            for root, dirs, files in os.walk(input_dir):
                for file in files:
                    if file.endswith('.json'):
                        json_path = os.path.join(root, file)
                        try:
                            with open(json_path, 'r', encoding='utf-8') as f:
                                data = json.load(f)
                            
                            # Clean content
                            cleaned = clean_html_content(data['doc'])
                            
                            # Write document separator
                            combined_f.write(f"DOCUMENT {doc_count}\n")
                            combined_f.write("-"*40 + "\n")
                            combined_f.write(f"Source File: {file}\n")
                            combined_f.write(f"Title: {data['title']}\n")
                            combined_f.write(f"Publish Date: {data['publishdate']}\n\n")
                            combined_f.write(cleaned + "\n\n")
                            
                            print(f"Processed: {file}")
                            doc_count += 1
                            
                        except Exception as e:
                            print(f"Error processing {file}: {str(e)}")
                            
            # Write final summary
            combined_f.write("\n" + "="*40 + "\n")
            combined_f.write(f"Total Documents Processed: {doc_count-1}\n")
            
    except IOError as e:
        print(f"File error: {str(e)}")

if __name__ == "__main__":
    INPUT_DIR = "freedom of education"  # Replace with your input directory
    OUTPUT_FILE = "combined_legal_docs.txt"  # Single output file
    
    print("Starting processing...")
    process_json_files(INPUT_DIR, OUTPUT_FILE)
    print(f"\nAll documents combined into: {OUTPUT_FILE}")