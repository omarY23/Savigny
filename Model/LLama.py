from phi.agent import Agent
from phi.model.groq import Groq
from dotenv import load_dotenv

load_dotenv()

agent = Agent(
    model=Groq(id="llama-3.3-70b-versatile")
)

def main():
    # Read the reference case from reference.txt
    with open("summary_001.txt", "r") as ref_file:
        reference_case = ref_file.read()

    # Legal case details
    case_details = '''
Case Title: "Harassment Allegations in a Corporate Setting"
Background:
XYZ Pvt. Ltd., a leading IT firm in Bengaluru, has over 500 employees. The company has a POSH (Prevention of Sexual Harassment) policy in place, and an Internal Complaints Committee (ICC) has been constituted as per the POSH Act, 2013.

Incident:
Priya Sharma, a senior software developer, files a formal complaint under the POSH Act against her team leader, Rajesh Verma. According to Priya:

- Rajesh made inappropriate comments during team meetings, often using suggestive language.
- He frequently sent personal messages outside of work hours, with flirtatious undertones.
- After Priya ignored his messages, Rajesh gave her poor performance reviews, impacting her promotion.

Rajesh denies all allegations, claiming:

- His messages were strictly professional, related to project deadlines.
- The performance review was justified based on missed targets and team feedback.

The ICC starts its investigation, interviewing both parties and witnesses. Some colleagues support Priya’s claims, while others believe Rajesh’s actions were misinterpreted.

Task for you:
1. Identify the key legal issues under the POSH Act.
2. Recommend the ICC’s course of action based on POSH compliance.
3. Compare the situation with the reference case provided.

I am also attaching a reference cases for your perusal.
'''

    # Combine reference case with the legal case prompt
    full_prompt = f"{case_details}\n\n{reference_case}"

    # Get AI response
    agent.print_response(full_prompt)

# Run the example only if this file is executed directly
if __name__ == "__main__":
    main()
