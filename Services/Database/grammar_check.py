import aiohttp
import asyncio
import json
import re
from typing import Optional, List, Dict

# Configuration (to be set as environment variables in production)
OPENAI_API_KEY = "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"
MAX_RESPONSE_TOKENS = 1500  # Adjust for longer responses if needed

async def check_grammar(pages_text: List[str]) -> Optional[List[Dict]]:
    """
    Check grammar and language inconsistencies in the provided text using the OpenAI API.
    Each page's text is processed separately to track page and line numbers.
    
    Args:
        pages_text (List[str]): List of text content for each page.
    
    Returns:
        Optional[List[Dict]]: A list of dictionaries containing grammar issues with 'page', 'line', 'issue', and 'suggestion' keys.
    """
    prompt = (
        "Analyze the following text for grammatical errors and language inconsistencies. "
        "For each issue, provide the line number, the specific grammatical issue, and a suggestion for improvement. "
        "Return the result as a JSON array of objects, where each object has 'line', 'issue', and 'suggestion' keys, "
        "like this: [{\"line\": 1, \"issue\": \"Subject-verb disagreement\", \"suggestion\": \"Change 'is' to 'are'\"}]. "
        "If no issues are found, return an empty array. Wrap the JSON in ```json and ``` markers."
    )
    
    async with aiohttp.ClientSession() as session_http:
        all_issues = []
        try:
            for page_num, page_text in enumerate(pages_text, start=1):
                if not page_text.strip():
                    continue  # Skip empty pages

                print(f"Checking grammar for page {page_num}...")
                response = await session_http.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {OPENAI_API_KEY}"},
                    json={
                        "model": "gpt-4o-mini",
                        "messages": [
                            {"role": "system", "content": prompt},
                            {"role": "user", "content": f"Text to analyze:\n{page_text}"}
                        ],
                        "max_tokens": MAX_RESPONSE_TOKENS
                    }
                )
                
                response_text = await response.text()
                print(f"Raw OpenAI API response for page {page_num}: {response_text}")

                if response.status != 200:
                    raise Exception(f"API error on page {page_num}: {response_text}")
                
                response_data = await response.json()
                print(f"Parsed OpenAI API response for page {page_num}: {response_data}")

                if 'choices' not in response_data or not response_data['choices']:
                    raise Exception(f"No choices in API response for page {page_num}")
                
                grammar_content = response_data['choices'][0]['message']['content'].strip()
                print(f"Extracted grammar content for page {page_num}: {grammar_content}")

                if not grammar_content:
                    print(f"Grammar content is empty for page {page_num}")
                    continue

                # Extract JSON content between ```json and ```
                json_match = re.search(r'```json\n([\s\S]*?)\n```', grammar_content)
                if json_match:
                    grammar_json = json_match.group(1).strip()
                    print(f"Extracted JSON content for page {page_num}: {grammar_json}")
                else:
                    print(f"No valid JSON block found for page {page_num}")
                    continue

                # Parse the extracted JSON
                try:
                    grammar_issues = json.loads(grammar_json)
                    if not isinstance(grammar_issues, list):
                        raise ValueError("Grammar issues data is not a list")
                    
                    # Add page number to each issue
                    for issue in grammar_issues:
                        issue['page'] = page_num
                        all_issues.append(issue)
                except json.JSONDecodeError as e:
                    print(f"JSON decode error for page {page_num}: {str(e)}")
                    continue
                except ValueError as e:
                    print(f"Value error for page {page_num}: {str(e)}")
                    continue

            return all_issues if all_issues else []
                
        except Exception as e:
            print(f"Error checking grammar: {str(e)}")
            return None

# Example usage (for testing)
if __name__ == "__main__":
    # Sample text for testing
    sample_pages = [
        "This is a sample text. The plaintiff have filed a case on May 10, 2025.\nThere is many errors here.",
        "On page two, we continues the discussion. The data are incorrect and needs correction."
    ]
    result = asyncio.run(check_grammar(sample_pages))
    print(f"Test result: {result}")