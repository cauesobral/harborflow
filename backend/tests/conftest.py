import os

# Usado quando MONGODB_URI não está definida: o MongoDB do compose.yaml
os.environ.setdefault("MONGODB_URI", "mongodb://localhost:27017")
os.environ["MONGODB_BANCO"] = "siga_teste"
