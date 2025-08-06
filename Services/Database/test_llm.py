import vertexai
from vertexai.generative_models import GenerativeModel

# Initialize Vertex AI
vertexai.init(project="perfect-jetty-464912-v0", location="your-region")

# Load the model
# You can also use "gemini-1.5-pro-001" for more complex tasks
model = GenerativeModel("gemini-1.5-flash-001")

# Send a prompt and get the response
prompt = "What are the top 3 benefits of using a Large Language Model?"
response = model.generate_content(prompt)

# Print the result
print(response.text)