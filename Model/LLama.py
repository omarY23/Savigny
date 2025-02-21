from phi.agent import Agent
from phi.model.groq import Groq
from dotenv import load_dotenv

load_dotenv()

agent = Agent(
    model=Groq(id="llama-3.3-70b-versatile")
)

# Directly define case_details at the top level
case_details = '''
    Case Title: TechInnovate Inc. v. GlobalSoft Ltd., Appeal No. 412 of 2024
    Background:
    TechInnovate Inc. and GlobalSoft Ltd. are major shareholders in FutureTech Solutions, a public limited company. Their shareholders' agreement includes a right of first refusal (ROFR) clause, requiring any shareholder wishing to sell their shares to first offer them to the other shareholder. When GlobalSoft attempted to sell its shares to a third party without offering them to TechInnovate, a dispute arose.
    Key Legal Provisions:   
    Section 58 of the Companies Act, 2013 (free transferability of shares in public companies)
    Articles of Association of FutureTech Solutions
    Shareholders' Agreement between TechInnovate and GlobalSoft
    Questions:
    Is the ROFR clause in the shareholders' agreement valid and enforceable for a public limited company? Explain your reasoning based on relevant legal provisions.
    How does the principle of free transferability of shares, as outlined in Section 58 of the Companies Act, 2013, apply to this case? Discuss potential conflicts with the ROFR clause.
    If the ROFR clause was incorporated into FutureTech Solutions' Articles of Association, would it change the legal position? Why or why not?
    What arguments might TechInnovate present to support the enforceability of the ROFR clause? Consider both contractual and corporate law perspectives.
    If the court rules that the ROFR clause is unenforceable, what implications might this have for shareholder agreements in public companies more broadly?
    Discuss the potential balance between protecting minority shareholder rights and maintaining the principle of free transferability of shares in public companies.
    How might the court's decision in this case impact future corporate governance practices in India, particularly regarding shareholder agreements in public companies?
'''

# Combine reference case with the legal case prompt
full_prompt = {case_details}

# # Get AI response
# agent.print_response(full_prompt)
