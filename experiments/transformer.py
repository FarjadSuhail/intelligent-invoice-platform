from sentence_transformers import SentenceTransformer

model = SentenceTransformer(
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
)

transformer = model[0].auto_model
config = transformer.config

print("Model type:", config.model_type)
print("Vocabulary size:", config.vocab_size)
print("Hidden dimension:", config.hidden_size)
print("Transformer layers:", config.num_hidden_layers)
print("Attention heads per layer:", config.num_attention_heads)
print("FFN intermediate size:", config.intermediate_size)
print("Maximum position embeddings:", config.max_position_embeddings)

print("SentenceTransformer input limit:", model.max_seq_length)
print("Sentence embedding dimension:", model.get_embedding_dimension())
print("Total parameters:", sum(p.numel() for p in model.parameters()))



text = "The invoice has been paid. " * 100

tokenizer = model.tokenizer

original_tokens = tokenizer(
    text,
    truncation=False,
    add_special_tokens=True,
)["input_ids"]

processed_tokens = model.tokenize([text])["input_ids"]

embedding = model.encode(text)

print("Original token count:", len(original_tokens))
print("Processed token count:", processed_tokens.shape[1])
print("Embedding shape:", embedding.shape)