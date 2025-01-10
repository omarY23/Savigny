from Model.LLama import agent  # Import the initialized agent from LLama.py
from datasets import load_dataset
from transformers import TrainingArguments, Trainer

# Extract the underlying model and tokenizer from the agent
model = agent.model
tokenizer = agent.tokenizer

# Load dataset
dataset_path = "employmentlaw.json"  # Path to your JSON file
dataset = load_dataset("json", data_files={"train": dataset_path, "validation": dataset_path})

# Tokenize dataset
def tokenize_function(examples):
    return tokenizer(
        examples["prompt"],
        text_pair=examples["completion"],
        truncation=True,
        padding="max_length",
        max_length=512,
    )

tokenized_dataset = dataset.map(tokenize_function, batched=True)

# Define fine-tuning arguments
training_args = TrainingArguments(
    output_dir="./fine_tuned_llama_employmentlaw",
    evaluation_strategy="epoch",
    learning_rate=2e-5,
    per_device_train_batch_size=4,
    num_train_epochs=3,
    weight_decay=0.01,
    save_steps=10_000,
    save_total_limit=2,
    fp16=True,  # Use mixed precision if supported
    logging_dir="./logs",
)

# Fine-tune using Hugging Face Trainer
trainer = Trainer(
    model=model,  # Use the model extracted from the agent
    args=training_args,
    train_dataset=tokenized_dataset["train"],
    eval_dataset=tokenized_dataset["validation"],
    tokenizer=tokenizer,
)

# Fine-tune the model
trainer.train()

# Save the fine-tuned model
model.save_pretrained("./fine_tuned_llama_employmentlaw")
tokenizer.save_pretrained("./fine_tuned_llama_employmentlaw")

print("Fine-tuning completed and model saved.")
