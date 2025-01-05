from transformers import AutoModelForSequenceClassification, AutoTokenizer
# Specify the model name
model_name = "nlpaueb/legal-bert-base-uncased"

# Load tokenizer and model
tokenizer = AutoTokenizer.from_pretrained(model_name)
model = AutoModelForSequenceClassification.from_pretrained(model_name, num_labels=5)  # Change num_labels based on your task
