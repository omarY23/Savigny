import gradio as gr
from LLama import  agent  # Import the `agent` object from your llama.py file
import LLama

# Define a function to get responses from the LLaMA model
def get_response(user_prompt):
    # Define the system/context message
    system_message = "You are a legal assistant. Answer accordingly."

    # Combine the system message with the user input
    full_prompt = f"{system_message} {user_prompt}"

    # Get the response from the model
    response = agent.run(full_prompt)  # Replace this with the actual method to get the response
    response_content = response.content
    return response_content


# Create a Gradio interface
iface = gr.Interface(
    fn=get_response,  # The function to call for predictions
    inputs="text",  # Input field type (user enters a prompt as text)
    outputs="text",  # Output field type (the model's response as text)
    title="Legal Assistant",
    description="Ask legal questions and get responses from a LLaMA model fine-tuned for legal assistance.",
)

# Launch the Gradio interface
if __name__ == "__main__":
    iface.launch()
