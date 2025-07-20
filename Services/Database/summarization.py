import aiohttp
import asyncio
from typing import Optional

# Configuration (to be set as environment variables in production)
OPENAI_API_KEY = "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"
MAX_RESPONSE_TOKENS = 1000  # Adjust based on desired summary length

async def summarize_text(response_text: str, prompt: str = "Provide a concise summary of the following legal document text. Dont miss any important points otherwise the purpose of the summary will be defeated.") -> Optional[str]:
    """
    Summarize the provided text using the OpenAI API with gpt-4o-mini model.
    
    Args:
        response_text (str): The raw text to summarize (e.g., extracted from a PDF).
        prompt (str): The system prompt to guide the summarization (default provided).
    
    Returns:
        Optional[str]: The summarized text or None if an error occurs.
    """
    async with aiohttp.ClientSession() as session_http:
        try:
            response = await session_http.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {OPENAI_API_KEY}"},
                json={
                    "model": "gpt-4o-mini",
                    "messages": [
                        {"role": "system", "content": prompt},
                        {"role": "user", "content": f"Raw response text:\n{response_text}"}
                    ],
                    "max_tokens": MAX_RESPONSE_TOKENS
                }
            )
            response_data = await response.json()
            if response.status != 200:
                raise Exception(f"API error: {response_data.get('error', 'Unknown error')}")
            
            summary = response_data['choices'][0]['message']['content'].strip()
            return summary
        except Exception as e:
            print(f"Error summarizing text: {str(e)}")
            return None

# Example usage (for testing)
if __name__ == "__main__":
    # Sample text for testing
    sample_text = "This is a legal document outlining the terms of a contract between Party A and Party B. The contract was signed on May 10, 2025. Key obligations include payment of $10,000 within 30 days and delivery of goods by June 10, 2025. Breach of contract will result in penalties. Additional clauses cover confidentiality and dispute resolution."
    asyncio.run(summarize_text(sample_text))