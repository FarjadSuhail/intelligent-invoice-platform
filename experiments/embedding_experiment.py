from sentence_transformers import SentenceTransformer

# model = SentenceTransformer(
#     "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
# )

model = SentenceTransformer(
    "intfloat/multilingual-e5-base"
)

sentences = [
    "The invoice has not been paid.",
    "The payment is still outstanding.",
    "The invoice has been paid.",
    "Die Rechnung wurde noch nicht bezahlt.",
    "The weather in Berlin is sunny.",
]

# embeddings = model.encode(sentences)
embeddings = model.encode(
    [f"query: {sentence}" for sentence in sentences],
    normalize_embeddings=True,
)

print("Shape:", embeddings.shape)

similarities = model.similarity(embeddings, embeddings)
print("Similarity matrix:")
print(similarities)

print("A vs B:", similarities[0, 1].item())
print("A vs C:", similarities[0, 2].item())
print("A vs D:", similarities[0, 3].item())
print("A vs E:", similarities[0, 4].item())