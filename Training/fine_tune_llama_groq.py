from dotenv import load_dotenv
from phi.agent import Agent
from phi.model.groq import Groq
from datasets import Dataset
from transformers import AutoTokenizer, TrainingArguments, Trainer
from peft import get_peft_model, LoraConfig, TaskType
import os

# Load environment variables (e.g., GROQ_API_KEY)
load_dotenv()

# Initialize Groq agent and model
agent = Agent(model=Groq(id="llama-3.3-70b-versatile"))  # Replace with your Groq model ID

# Extract the underlying model
model = agent.model  # Direct access to the model from the Agent

# Initialize the tokenizer explicitly
tokenizer = AutoTokenizer.from_pretrained("llama-3.3-70b-versatile")  # Use the same model ID

# Apply LoRA configuration
lora_config = LoraConfig(
    task_type=TaskType.CAUSAL_LM,  # For causal language modeling
    inference_mode=False,
    r=4,  # Low-rank parameter
    lora_alpha=32,
    lora_dropout=0.1,
)
model = get_peft_model(model, lora_config)

# Load and preprocess the dataset
text_file_path = "../Data/Large_text_corpus.txt"  # Path to the text file
if not os.path.exists(text_file_path):
    raise FileNotFoundError(f"Dataset file not found at {text_file_path}")

# Prepare the dataset
with open(text_file_path, 'r', encoding='utf-8') as f:
    lines = f.readlines()

data = {"text": [line.strip() for line in lines if line.strip()]}
raw_dataset = Dataset.from_dict(data)

# Tokenize the dataset
def tokenize_function(examples):
    return tokenizer(
        examples["text"],
        truncation=True,
        padding="max_length",
        max_length=512,
    )

tokenized_dataset = raw_dataset.map(tokenize_function, batched=True)

# Split the dataset into training and validation
split = tokenized_dataset.train_test_split(test_size=0.1)
train_dataset = split["train"]
validation_dataset = split["test"]

# Define fine-tuning arguments
output_dir = "../FineTuned/fine_tuned_llama_lora_labor_law"
os.makedirs(output_dir, exist_ok=True)

training_args = TrainingArguments(
    output_dir=output_dir,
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
    model=model,  # Use the model with LoRA applied
    args=training_args,
    train_dataset=train_dataset,
    eval_dataset=validation_dataset,
    tokenizer=tokenizer,
)

# Fine-tune the model
trainer.train()

# Save the fine-tuned model
model.save_pretrained(output_dir)
tokenizer.save_pretrained(output_dir)

print("LoRA fine-tuning completed and model saved.")
