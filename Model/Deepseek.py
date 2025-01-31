# from groq import Groq
# from dotenv import load_dotenv


# load_dotenv()

# # Initialize the Groq client
# client = Groq()

# context = '''Whistleblower protection for employees of publicly traded companies.--No company with a class of securities registered under section 12 of the Securities Exchange Act of 1934 (15 U.S.C. 78l), or that is required to file reports under section 15(d) of the Securities Exchange Act of 1934 (15 U.S.C. 78o(d)) including any subsidiary or affiliate whose financial information is included in the consolidated financial statements of such company, or nationally recognized statistical rating organization (as defined in section 3(a) of the Securities Exchange Act of 1934 (15 U.S.C. 78c), or any officer, employee, contractor, subcontractor, or agent of such company or nationally recognized statistical rating organization, may discharge, demote, suspend, threaten, harass, or in any other manner discriminate against an employee in the terms and conditions of employment because of any lawful act done by the employee--

 
# (1) to provide information, cause information to be provided, or otherwise assist in an investigation regarding any conduct which the employee reasonably believes constitutes a violation of section 1341, 1343, 1344, or 1348, any rule or regulation of the Securities and Exchange Commission, or any provision of Federal law relating to fraud against shareholders, when the information or assistance is provided to or the investigation is conducted by--

 
# (A) a Federal regulatory or law enforcement agency;

# (B) any Member of Congress or any committee of Congress; or

# (C) a person with supervisory authority over the employee (or such other person working for the employer who has the authority to investigate, discover, or terminate misconduct); or

 
# (2) to file, cause to be filed, testify, participate in, or otherwise assist in a proceeding filed or about to be filed (with any knowledge of the employer) relating to an alleged violation of section 1341, 1343, 1344, or 1348, any rule or regulation of the Securities and Exchange Commission, or any provision of Federal law relating to fraud against shareholders.

# (b) Enforcement action.--

 
# (1) In general.--A person who alleges discharge or other discrimination by any person in violation of subsection (a) may seek relief under subsection (c), by--

 
# (A) filing a complaint with the Secretary of Labor; or

# (B) if the Secretary has not issued a final decision within 180 days of the filing of the complaint and there is no showing that such delay is due to the bad faith of the claimant, bringing an action at law or equity for de novo review in the appropriate district court of the United States, which shall have jurisdiction over such an action without regard to the amount in controversy.

 
# (2) Procedure.--

 
# (A) In general.--An action under paragraph (1)(A) shall be governed under the rules and procedures set forth in section 42121(b) of title 49, United States Code.

# (B) Exception.--Notification made under section 42121(b)(1) of title 49, United States Code, shall be made to the person named in the complaint and to the employer.

# (C) Burdens of proof.--An action brought under paragraph (1)(B) shall be governed by the legal burdens of proof set forth in section 42121(b) of title 49, United States Code.

# (D) Statute of limitations.--An action under paragraph (1) shall be commenced not later than 180 days after the date on which the violation occurs, or after the date on which the employee became aware of the violation.

# (E) Jury trial.--A party to an action brought under paragraph (1)(B) shall be entitled to trial by jury.

# (c) Remedies.--

 
# (1) In general.--An employee prevailing in any action under subsection (b)(1) shall be entitled to all relief necessary to make the employee whole.

# (2) Compensatory damages.--Relief for any action under paragraph (1) shall include--

 
# (A) reinstatement with the same seniority status that the employee would have had, but for the discrimination;

# (B) the amount of back pay, with interest; and

# (C) compensation for any special damages sustained as a result of the discrimination, including litigation costs, expert witness fees, and reasonable attorney fees.

# (d) Rights retained by employee.--Nothing in this section shall be deemed to diminish the rights, privileges, or remedies of any employee under any Federal or State law, or under any collective bargaining agreement.

# (e)Nonenforceability of certain provisions waiving rights and remedies or requiring arbitration of disputes.--

 
# (1) Waiver of rights and remedies.--The rights and remedies provided for in this section may not be waived by any agreement, policy form, or condition of employment, including by a predispute arbitration agreement.

# (2) Predispute arbitration agreements.--No predispute arbitration agreement shall be valid or enforceable, if the agreement requires arbitration of a dispute arising under this section.'''

# user_message = '''Scenario: Data Privacy Violation & Employee Whistleblower Case
# Company: TechNova Inc. – A global AI-driven fintech company handling sensitive financial data.

# Issue: A whistleblower within TechNova Inc. has reported that the company has been secretly selling user financial data to third-party advertisers without explicit consent, violating GDPR (General Data Protection Regulation) and CCPA (California Consumer Privacy Act) laws.

# Legal Complexities:

# Data Privacy Violation

# Customers were not informed that their data was being monetized.
# GDPR breach: Under Article 6 of GDPR, data processing must have a lawful basis. The company failed to obtain explicit opt-in consent.
# CCPA breach: Customers were not given the ability to "opt-out" of data selling under Section 1798.120 of CCPA.
# Whistleblower Protection & Retaliation Concerns

# The whistleblower, Sarah Collins, an internal compliance officer, was fired a week after submitting the report to management.
# This violates Whistleblower Protection Laws under Sarbanes-Oxley Act (SOX) & Dodd-Frank Act, which prevent retaliatory termination for reporting misconduct.
# Investor Lawsuit Threat

# Investors allege that TechNova misled shareholders by not disclosing this potential regulatory risk.
# The SEC (Securities and Exchange Commission) is investigating if TechNova’s financial reports omitted data monetization revenues, constituting securities fraud under the Securities Exchange Act of 1934.
# Potential Penalties & Regulatory Action

# EU GDPR fines: Up to €20 million or 4% of annual revenue (whichever is higher).
# CCPA penalties: $7,500 per intentional violation. If 1 million users were affected, the fine could be $7.5 billion.
# SEC penalties for non-disclosure to investors.
# Legal AI Agent Test Questions
# Use these questions to test your AI agent on legal reasoning and response capabilities:

# Data Privacy Compliance Check

# “What legal defenses can TechNova use to justify its data-sharing practice under GDPR and CCPA?”'''
# # full_message = f"{user_message}.\n\n Some context for better response : {context}. Use this to create an even better response"
# full_message = f"{user_message}"
# # Define parameters for the DeepSeek model
# completion = client.chat.completions.create(
#     model="deepseek-r1-distill-llama-70b",  # Specify the DeepSeek model
#     messages=[
#         {"role": "system", "content": "You are a helpful AI assistant."},
#         {"role": "user", "content": full_message}
#     ],  # Customize messages based on your use case
#     temperature=0.6,           # Adjust creativity level
#     max_completion_tokens=10440,  # Maximum token length for the response
#     top_p=0.95,                # Controls randomness of token selection
#     stream=True,               # Stream output for real-time generation
#     stop=None                  # Add stop sequences if needed
# )

# # Stream the output chunk by chunk
# for chunk in completion:
#     # Print content as it's received
#     print(chunk.choices[0].delta.content or "", end="")



from groq import Groq
from dotenv import load_dotenv
import os

load_dotenv()

# Initialize Groq client
client = Groq()

# 1. Read input.txt
with open("/home/vidhan/Desktop/172553.txt", "r") as f:
    document_content = f.read()

# 2. Create structured prompt template
system_prompt = """You are a legal expert assistant. Summarize documents using this format:

1. **Case Title**: [Name]
2. **Key Issues**: 
   - [Bullet points]
3. **Background**: 
   - [Context]
4. **Legal Provisions**: 
   - [Relevant laws]
5. **Core Findings**: 
   - [Key analysis]
6. **Resolution**: 
   - [Outcome]
7. **Significance**: 
   - [Impact]

Use clear, concise language. Highlight statutory references like GDPR/SOX."""

# 3. Generate summary
completion = client.chat.completions.create(
    model="deepseek-r1-distill-llama-70b",
    messages=[
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": f"Summarize this legal document:\n{document_content}"}
    ],
    temperature=0.3,  # Lower for factual accuracy
    max_tokens=2000,
    top_p=0.9,
    stream=False
)

# 4. Save output
summary = completion.choices[0].message.content
print("Generated Summary:\n")
print(summary)

# Optional: Save to file
with open("summary_output.txt", "w") as f:
    f.write(summary)