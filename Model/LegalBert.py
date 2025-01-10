from transformers import AutoModelForSequenceClassification, AutoModelForQuestionAnswering, AutoTokenizer


def load_model_and_tokenizer(task="classification"):
    model_name = "nlpaueb/legal-bert-base-uncased"
    tokenizer = AutoTokenizer.from_pretrained(model_name)

    if task == "classification":
        model = AutoModelForSequenceClassification.from_pretrained(model_name, num_labels=5)
    elif task == "qa":
        model = AutoModelForQuestionAnswering.from_pretrained(model_name)
    else:
        raise ValueError("Invalid task. Choose 'classification' or 'qa'.")

    print(f"Model and tokenizer loaded successfully for {task}!")
    return model, tokenizer
