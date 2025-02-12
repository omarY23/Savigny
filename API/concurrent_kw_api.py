import asyncio
import concurrent.futures
import subprocess

# Define the list of keywords to search
keywords = ["POSH ACT", "IPR", "Contract Act", "Company Law"]

# API token and data directory
API_TOKEN = "c70d8a5e1fb662801474d381cb6d5bb7084f5f0b"
DATA_DIR = "data/"  # Directory to store results


def run_ikapi(keyword):
    """Runs the ikapi.py script for a given keyword using subprocess."""
    command = ["python", "ikapi.py", "-s", API_TOKEN, "-q", keyword, "-D", DATA_DIR]
    try:
        result = subprocess.run(command, capture_output=True, text=True, check=True)
        print(f"✅ API call completed for: {keyword}\n")
        return result.stdout  # Return command output
    except subprocess.CalledProcessError as e:
        print(f"❌ Error processing {keyword}: {e}")
        return None


async def main():
    """Runs multiple ikapi.py calls in parallel using ProcessPoolExecutor."""
    loop = asyncio.get_running_loop()

    # Use ProcessPoolExecutor to run API calls in parallel
    with concurrent.futures.ProcessPoolExecutor() as executor:
        tasks = [loop.run_in_executor(executor, run_ikapi, keyword) for keyword in keywords]
        results = await asyncio.gather(*tasks)  # Execute all tasks in parallel

    # Print or process the results
    for keyword, output in zip(keywords, results):
        print(f"🔹 Result for {keyword}:\n{output}\n")


# Run the async function
if __name__ == "__main__":
    asyncio.run(main())
