from transformers import MarianMTModel, MarianTokenizer

model_name = "Helsinki-NLP/opus-mt-en-hi"

print("Downloading/loading Opus-MT English->Hindi model...")
tokenizer = MarianTokenizer.from_pretrained(model_name)
model = MarianMTModel.from_pretrained(model_name)

test_sentence = "My dear father, I am proud of you."

inputs = tokenizer(test_sentence, return_tensors="pt", padding=True)
translated = model.generate(**inputs)
result = tokenizer.decode(translated[0], skip_special_tokens=True)

print(f"\nEnglish: {test_sentence}")
print(f"Hindi: {result}")