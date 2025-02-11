from phi.agent import Agent
from phi.model.groq import Groq
from dotenv import load_dotenv

load_dotenv()

agent = Agent(
    model=Groq(id="llama-3.3-70b-versatile")
)

def main():
    # Read the reference case from reference.txt
    with open("/home/vidhan/Desktop/Legal-AI/API/output_summaries/summary_1.txt", "r") as ref_file:
        reference_case = ref_file.read()

    # Legal case details
    case_details = '''
On February 5, 2025, Rahul Sharma and Vikram Patel, two neighbors in a residential complex in Mumbai, got into a heated argument over a parking dispute. The argument escalated quickly, and Rahul, in a fit of rage, grabbed a cricket bat from his balcony and struck Vikram on the head with full force. Vikram collapsed immediately, bleeding profusely.
Witnesses called the police and an ambulance. Vikram was rushed to the hospital in critical condition. The doctors diagnosed him with a severe skull fracture and internal bleeding, requiring immediate surgery.
The police arrested Rahul and charged him under Section 307 (attempt to murder) and Section 325 (voluntarily causing grievous hurt) of the IPC.
The prosecution argued that Rahul's act of striking Vikram on the head with a cricket bat demonstrated a clear intention to kill, as such a blow to a vital body part could reasonably be expected to cause death. They emphasized the severity of the injury and the life-threatening nature of the attack to support the charge under Section 307.
The defense, however, contended that while Rahul's actions were reprehensible, there was no premeditation or clear intention to kill. They argued that it was a heat-of-the-moment action resulting from the argument, and Rahul had no history of violence. They pushed for the charges to be reduced to Section 325 only.
The court, after considering the evidence and arguments, found Rahul guilty under Section 325 IPC for voluntarily causing grievous hurt, as the injury clearly fell under the definition of grievous hurt. However, the court acquitted him of the charge under Section 307, stating that while the act was severe, the prosecution couldn't establish beyond reasonable doubt that Rahul had the specific intention to kill Vikram.
Rahul was sentenced to 5 years of imprisonment and fined Rs. 50,000 under Section 325 IPC. The court also ordered him to pay compensation to Vikram for medical expenses and loss of income during recovery.
Questions:
What are the key differences between Section 307 and Section 325 of the IPC as illustrated in this case?
How did the court differentiate between "intention to kill" and "voluntarily causing grievous hurt" in its judgment?
What factors do you think influenced the court's decision to acquit Rahul of the Section 307 charge?
If Rahul had a history of violent behavior, how might this have affected the court's decision?
Discuss the importance of premeditation in determining charges under Section 307 IPC.
How does the concept of "heat of the moment" play into the legal interpretation of such cases?
What evidence would the prosecution need to successfully convict Rahul under Section 307 IPC?
Analyze the appropriateness of the sentence given to Rahul under Section 325 IPC.
How might the outcome of the case have differed if Vikram had succumbed to his injuries?
Discuss the role of compensation in such cases and its importance in the judicial process.
'''

    # Combine reference case with the legal case prompt
    full_prompt = f"{case_details}\n\n{reference_case}"

    # Get AI response
    agent.print_response(full_prompt)

# Run the example only if this file is executed directly
if __name__ == "__main__":
    main()
