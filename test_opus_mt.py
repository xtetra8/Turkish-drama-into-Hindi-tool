from transformers import MarianMTModel, MarianTokenizer

model_name = "Helsinki-NLP/opus-mt-tc-big-tr-en"

print("Downloading/loading Opus-MT Turkish->English model (first run downloads ~300MB)...")
tokenizer = MarianTokenizer.from_pretrained(model_name)
model = MarianMTModel.from_pretrained(model_name)

test_sentence = "Canım babam, seninle gurur duyuyorum."

inputs = tokenizer(test_sentence, return_tensors="pt", padding=True)
translated = model.generate(**inputs)
result = tokenizer.decode(translated[0], skip_special_tokens=True)

print(f"\nTurkish: {test_sentence}")
print(f"English: {result}")