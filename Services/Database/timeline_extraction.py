import aiohttp
import asyncio
import json
import re
from typing import Optional, List, Dict

# Configuration (to be set as environment variables in production)
OPENAI_API_KEY = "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"
MAX_RESPONSE_TOKENS = 1000  # Adjust for longer responses if needed

async def extract_timeline(response_text: str) -> Optional[List[Dict]]:
    """
    Extract important dates and associated events from the provided text using the OpenAI API.
    
    Args:
        response_text (str): The raw text to analyze (e.g., extracted from a PDF).
    
    Returns:
        Optional[List[Dict]]: A list of dictionaries containing 'date' and 'event' pairs, or None if an error occurs.
    """
    prompt = (
        "Extract all important dates and their associated events from the following legal document text. "
        "Return the result strictly as a JSON array of objects, where each object has 'date' and 'event' keys, "
        "like this: [{\"date\": \"MM/DD/YYYY\", \"event\": \"description\"}]. "
        "Format dates as MM/DD/YYYY where possible, and ensure events are concise. Ignore irrelevant text. "
        "Wrap the JSON in ```json and ``` markers."
    )
    
    async with aiohttp.ClientSession() as session_http:
        try:
            # Log the request details
            print(f"Sending request to OpenAI API with text: {response_text[:100]}...")
            response = await session_http.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {OPENAI_API_KEY}"},
                json={
                    "model": "gpt-4o-mini-2024-07-18",
                    "messages": [
                        {"role": "system", "content": prompt},
                        {"role": "user", "content": f"Raw response text:\n{response_text}"}
                    ],
                    "max_tokens": MAX_RESPONSE_TOKENS
                }
            )
            
            # Log the raw response
            response_text = await response.text()
            print(f"Raw OpenAI API response: {response_text}")

            if response.status != 200:
                raise Exception(f"API error: {response_text}")
            
            response_data = await response.json()
            print(f"Parsed OpenAI API response: {response_data}")

            if 'choices' not in response_data or not response_data['choices']:
                raise Exception("No choices in API response")
            
            timeline = response_data['choices'][0]['message']['content'].strip()
            print(f"Extracted timeline content: {timeline}")

            if not timeline:
                print("Timeline content is empty")
                return []

            # Extract JSON content between ```json and ```
            json_match = re.search(r'```json\n([\s\S]*?)\n```', timeline)
            if json_match:
                timeline_content = json_match.group(1).strip()
                print(f"Extracted JSON content: {timeline_content}")
            else:
                print("No valid JSON block found")
                return []

            # Attempt to parse the extracted JSON
            try:
                timeline_data = json.loads(timeline_content)
                if not isinstance(timeline_data, list):
                    raise ValueError("Timeline data is not a list")
                return timeline_data
            except json.JSONDecodeError as e:
                print(f"JSON decode error: {str(e)}")
                return []
            except ValueError as e:
                print(f"Value error: {str(e)}")
                return []
                
        except Exception as e:
            print(f"Error extracting timeline: {str(e)}")
            return None

# Example usage (for testing)
if __name__ == "__main__":
    # Sample text for testing
    sample_text = (
        "This contract was signed on 05/10/2025. Payment of $10,000 is due by 06/10/2025. "
        "Delivery of goods is scheduled for 07/15/2025. A review meeting is set for 08/01/2025. "
        "Breach penalties apply after 09/01/2025."
    )
    result = asyncio.run(extract_timeline(sample_text))
    print(f"Test result: {result}")