from phi.agent import Agent
from phi.model.groq import Groq
from dotenv import load_dotenv
from spacy.symbols import agent

load_dotenv()

agent = Agent(
    model = Groq(id="llama-3.3-70b-versatile")
 )

def main():
    # 1. Define a "system" or "context" message (in reality, it's just text prepended to the user query).
    system_message = (
        "You are a legal assistant. Answer accordingly."
    )

    # 2. The user's actual question or prompt
    user_prompt = "Write two sentences about Section 498A of Indian Penal Code??"

    # 3. Combine the system message + user prompt
    full_prompt = system_message + user_prompt

    # 4. Print or retrieve the model's response
    #    Here, we're just calling print_response().
    #    Depending on your phi.agent setup, you might want to store or manipulate the result.
    agent.print_response(full_prompt)


# Run the example only if this file is executed directly
if __name__ == "__main__":
    main()
