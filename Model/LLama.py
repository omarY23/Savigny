from phi.agent import Agent
from phi.model.groq import Groq
from dotenv import load_dotenv
from spacy.symbols import agent

load_dotenv()

agent = Agent(
    model = Groq(id="llama-3.3-70b-versatile")
 )

agent.print_response("How much fine do I have to pay if I do not wear a helmet In India")