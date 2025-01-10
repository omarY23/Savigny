from LegalBert import load_model_and_tokenizer
import torch
from torch.nn.functional import softmax

# Define label mapping for classification
label_mapping = {
    0: "Confidentiality",
    1: "Liability",
    2: "Payment Terms",
    3: "Termination",
    4: "Other",
}

# Classification function
def process_text(model, tokenizer, text):
    # Tokenize the input text
    inputs = tokenizer(text, return_tensors="pt", truncation=True, padding=True, max_length=512)

    # Perform inference
    outputs = model(**inputs)
    logits = outputs.logits

    # Convert logits to probabilities
    probs = softmax(logits, dim=-1)

    # Get the predicted class
    predicted_class = torch.argmax(probs).item()

    # Get the human-readable label
    predicted_label = label_mapping[predicted_class]

    return predicted_class, predicted_label, probs

# Question Answering function
def answer_question(model, tokenizer, question, context):
    # Tokenize the question and context
    inputs = tokenizer(question, context, return_tensors="pt", truncation=True, padding=True)

    # Perform inference
    outputs = model(**inputs)
    start_scores = outputs.start_logits
    end_scores = outputs.end_logits

    # Find the start and end tokens with the highest scores
    start_index = start_scores.argmax()
    end_index = end_scores.argmax()

    # Decode the answer
    answer = tokenizer.decode(inputs['input_ids'][0][start_index:end_index + 1])

    return answer

# Main function to test both functionalities
def main():
    # Load the classification model
    classification_model, classification_tokenizer = load_model_and_tokenizer(task="classification")

    # # Example input for classification
    # text = "The documents cannot be shared to the public without my permission"
    # predicted_class, predicted_label, probs = process_text(classification_model, classification_tokenizer, text)
    # print(f"Classification Task:")
    # print(f"Input Text: {text}")
    # print(f"Probabilities: {probs}")
    # print(f"Predicted Class: {predicted_class}")
    # print(f"Predicted Label: {predicted_label}")
    # print("\n")

    # Load the QA model
    qa_model, qa_tokenizer = load_model_and_tokenizer(task="qa")

    # Example input for QA
    context = """
    In most jurisdictions, verbal abuse can be considered a form of harassment and may lead to civil or criminal consequences.
    Laws vary by country and state, but repeated abusive behavior directed at an individual may result in restraining orders
    or charges for harassment.
    """
    question = "What is the law related to abusing someone?"
    answer = answer_question(qa_model, qa_tokenizer, question, context)
    print(f"Question Answering Task:")
    print(f"Question: {question}")
    print(f"Answer: {answer}")


if __name__ == "__main__":
    main()
