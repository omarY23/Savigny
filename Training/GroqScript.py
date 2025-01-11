from groq import Client
from dotenv import load_dotenv
import os

# Load environment variables (e.g., GROQ_API_KEY)
load_dotenv()

client = Client(api_key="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")

# Submit the fine-tuning job
job = client.submit_(
    script_path="fine_tune_llama_groq.py",
    resources="gpu",
    job_name="llama-employmentlaw-finetune"
)

# Monitor the job
status = client.get_job_status(job["id"])
print(f"Job Status: {status}")