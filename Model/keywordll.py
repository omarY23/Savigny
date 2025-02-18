# from groq import Groq
# from dotenv import load_dotenv 


# load_dotenv()


# client = Groq()

# # Define the text input (Replace this with your actual legal text)
# legal_text = """
# A relevant case in India for this scenario is "M/s DLF Universal Ltd. v. M/s Ridhi Sidhi Developers & Ors." [(2007) 10 SCC 240].

# Case Overview:
# In this case, DLF Universal Ltd. entered into a contract with Ridhi Sidhi Developers for construction work. However, the project faced delays, and the contractor cited various reasons, including cost escalations and unforeseen circumstances. The developer (DLF) sought legal action for breach of contract, arguing that the contractor was bound by the original terms.

# Key Legal Principles from the Case:
# Binding Nature of Contracts – A contract must be performed as agreed unless legally excused (Sections 37 & 73 of the Indian Contract Act, 1872).
# Force Majeure and Impossibility of Performance – If a contract includes a force majeure clause covering specific contingencies, delays may be excused. However, general economic hardship does not automatically qualify.
# Breach & Remedies – If a contractor unreasonably delays a project without contractual justification, the aggrieved party may seek damages or contract termination.
# Specific Performance – The court may order a party to complete its contractual obligations if monetary compensation is inadequate.
# Relevance to Your Scenario:
# If XYZ Construction Co. has a force majeure clause covering supply disruptions, they may have a defense.
# If not, they could be held liable for breach of contract and required to compensate John for losses.
# The court may consider whether the delay was genuinely unforeseeable or merely an economic inconvenience.
# """

# # Create a prompt for keyword extraction
# prompt = f"""
# Extract all legal keywords from the following text:

# "{legal_text}"

# Provide only a comma-separated list of keywords.
# """

# # Make the API call to generate the legal keywords
# completion = client.chat.completions.create(
#     model="qwen-2.5-32b",
#     messages=[{"role": "system", "content": "You are a legal expert extracting keywords."},
#               {"role": "user", "content": prompt}],
#     temperature=0.3,  # Lower temp for more deterministic results
#     max_completion_tokens=500,
#     top_p=0.9,
#     stream=False,  # Change to True if you want streaming output
#     stop=None,
# )

# # Print the extracted legal keywords
# print(completion.choices[0].message.content)



# from groq import Groq
# from dotenv import load_dotenv 


# load_dotenv()

# client = Groq()

# # Define the text input (Replace this with your actual legal text)
# legal_text = """
# A relevant case in India for this scenario is "M/s DLF Universal Ltd. v. M/s Ridhi Sidhi Developers & Ors." [(2007) 10 SCC 240].

# Case Overview:
# In this case, DLF Universal Ltd. entered into a contract with Ridhi Sidhi Developers for construction work. However, the project faced delays, and the contractor cited various reasons, including cost escalations and unforeseen circumstances. The developer (DLF) sought legal action for breach of contract, arguing that the contractor was bound by the original terms.

# Key Legal Principles from the Case:
# Binding Nature of Contracts – A contract must be performed as agreed unless legally excused (Sections 37 & 73 of the Indian Contract Act, 1872).
# Force Majeure and Impossibility of Performance – If a contract includes a force majeure clause covering specific contingencies, delays may be excused. However, general economic hardship does not automatically qualify.
# Breach & Remedies – If a contractor unreasonably delays a project without contractual justification, the aggrieved party may seek damages or contract termination.
# Specific Performance – The court may order a party to complete its contractual obligations if monetary compensation is inadequate.
# Relevance to Your Scenario:
# If XYZ Construction Co. has a force majeure clause covering supply disruptions, they may have a defense.
# If not, they could be held liable for breach of contract and required to compensate John for losses.
# The court may consider whether the delay was genuinely unforeseeable or merely an economic inconvenience.
# """

# # Create a prompt for keyword extraction
# prompt = f"""
# Extract all legal keywords from the following text:

# "{legal_text}"

# Provide only a comma-separated list of keywords.
# """

# # Make the API call to generate the legal keywords
# completion = client.chat.completions.create(
#     model="deepseek-r1-distill-qwen-32b",
#     messages=[{"role": "system", "content": "You are a legal expert extracting keywords."},
#               {"role": "user", "content": prompt}],
#     temperature=0.3,  # Lower temp for more deterministic results
#     max_completion_tokens=500,
#     top_p=0.9,
#     stream=False,  # Change to True if you want streaming output
#     stop=None,
# )

# # Print the extracted legal keywords
# print(completion.choices[0].message.content)


