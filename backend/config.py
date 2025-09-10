import os
import torch
from dotenv import load_dotenv

load_dotenv()

COLLECTION_NAME = "cocacola_vietname_data"
EMBEDDING_MODEL_NAME = "AITeamVN/Vietnamese_Embedding"
MAX_LENGTH = 512
TOP_K = 5
MIN_SIMILARITY_SCORE = 0.5

DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")

QDRANT_URL = os.getenv("QDRANT_URL")
QDRANT_API_KEY = os.getenv("QDRANT_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
