import os
import json
from pathlib import Path
from typing import List, Dict
from transformers import AutoModel, AutoTokenizer
import torch
import numpy as np
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct, OptimizersConfigDiff
from tqdm import tqdm
import re
import uuid
from dotenv import load_dotenv

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(CURRENT_DIR)

load_dotenv()

CHUNKED_DATA_DIR = "chunked_json"
EMBEDDING_MODEL_NAME = "AITeamVN/Vietnamese_Embedding"
BATCH_SIZE = 16
MAX_LENGTH = 512
TITLE_WEIGHT = 2.0
COLLECTION_NAME = "cocacola_vietname_data"

qdrant_client = QdrantClient(url=os.getenv("QDRANT_URL"), api_key=os.getenv("QDRANT_API_KEY"), timeout=120.0)

print(f"Loading embedding model: {EMBEDDING_MODEL_NAME}")
tokenizer = AutoTokenizer.from_pretrained(EMBEDDING_MODEL_NAME)
model = AutoModel.from_pretrained(EMBEDDING_MODEL_NAME)
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
print(f"Using device: {device}")
model.to(device)
model.eval()


def clean_text(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"[#*_`]", "", text)
    return text


def mean_pooling(model_output, attention_mask):
    token_embeddings = model_output[0]
    input_mask_expanded = attention_mask.unsqueeze(-1).expand(token_embeddings.size()).float()
    return torch.sum(token_embeddings * input_mask_expanded, 1) / torch.clamp(input_mask_expanded.sum(1), min=1e-9)


def get_embeddings(texts: List[str]) -> np.ndarray:
    try:
        valid_texts = [text if text.strip() else "empty content" for text in texts]
        inputs = tokenizer(valid_texts, padding=True, truncation=True, max_length=MAX_LENGTH, return_tensors="pt", return_attention_mask=True).to(device)
        with torch.no_grad():
            outputs = model(**inputs)
        embeddings = mean_pooling(outputs, inputs["attention_mask"])
        embeddings = torch.nn.functional.normalize(embeddings, p=2, dim=1)
        return embeddings.cpu().numpy()
    except Exception as e:
        print(f"Error generating embeddings: {e}")
        return np.zeros((len(texts), model.config.hidden_size))


def combine_embeddings(title_embedding: np.ndarray, content_embedding: np.ndarray, title_weight: float = 1.0) -> np.ndarray:
    combined = (title_embedding * title_weight + content_embedding) / (title_weight + 1)
    norm = np.linalg.norm(combined)
    if norm > 0:
        combined = combined / norm
    return combined


def process_json_file(json_file_path: str) -> List[PointStruct]:
    try:
        with open(json_file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not data:
            print(f"Empty file: {json_file_path}")
            return []

        points = []
        for chunk in data:
            title = chunk.get("title", "")
            content = chunk.get("content", "")
            if not content.strip():
                continue

            chunk_id = chunk.get("id", "")
            source_file = chunk.get("source_file", "")
            source_url = chunk.get("source_url", "")
            chunk_index = chunk.get("metadata", {}).get("chunk_index")  # optional

            clean_title = clean_text(title)
            clean_content = clean_text(content)

            title_embedding = get_embeddings([clean_title])[0]
            content_embedding = get_embeddings([clean_content])[0]
            combined_embedding = combine_embeddings(title_embedding, content_embedding, TITLE_WEIGHT)

            point_id = str(uuid.uuid4())
            payload = {
                "title": title,
                "content": content,
                "source_file": str(source_file),
                "source_url": source_url,
                "chunk_id": chunk_id,
            }
            if chunk_index is not None:
                payload["chunk_index"] = chunk_index

            point = PointStruct(id=point_id, vector=combined_embedding.tolist(), payload=payload)
            points.append(point)

        return points

    except Exception as e:
        print(f"Error processing file {json_file_path}: {e}")
        return []


def process_in_batches(all_points: List[PointStruct], batch_size: int = 100):
    total_batches = (len(all_points) + batch_size - 1) // batch_size
    for i in tqdm(range(total_batches), desc="Uploading to Qdrant"):
        start_idx = i * batch_size
        end_idx = min(start_idx + batch_size, len(all_points))
        batch_points = all_points[start_idx:end_idx]
        try:
            qdrant_client.upsert(collection_name=COLLECTION_NAME, points=batch_points, wait=True)
        except Exception as e:
            print(f"Error uploading batch {i+1}/{total_batches}: {e}")
            if len(batch_points) > 1:
                print(f"Retrying with smaller batch size...")
                for point in batch_points:
                    try:
                        qdrant_client.upsert(collection_name=COLLECTION_NAME, points=[point], wait=True)
                    except Exception as inner_e:
                        print(f"Error uploading single point: {inner_e}")
        if (i + 1) % 10 == 0 or i == total_batches - 1:
            try:
                collection_info = qdrant_client.get_collection(COLLECTION_NAME)
                print(f"Collection info - Points: {collection_info.points_count}, " f"Indexed vectors: {collection_info.indexed_vectors_count}")
            except:
                pass


def create_collection(collection_name: str, vector_size: int = 1024):
    try:
        collections = qdrant_client.get_collections()
        collection_names = [c.name for c in collections.collections]
        if collection_name in collection_names:
            confirm = input(f"Collection '{collection_name}' already exists. Delete and recreate? (y/n): ")
            if confirm.lower() == "y":
                qdrant_client.delete_collection(collection_name=collection_name)
            else:
                print(f"Continuing with existing collection: {collection_name}")
                try:
                    qdrant_client.update_collection(collection_name=collection_name, optimizer_config=OptimizersConfigDiff(indexing_threshold=0))
                    print(f"Updated indexing_threshold=0 for collection: {collection_name}")
                except Exception as opt_e:
                    print(f"Cannot update optimizer config: {opt_e}")
                return
        print(f"Creating new collection: {collection_name}")
        qdrant_client.create_collection(collection_name=collection_name, vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE), optimizer_config=OptimizersConfigDiff(indexing_threshold=0))
        print(f"Created collection with indexing_threshold=0: {collection_name}")
    except Exception as e:
        print(f"❌ Error creating collection: {e}")
        try:
            print(f"Trying to create collection without optimizer_config...")
            qdrant_client.create_collection(collection_name=collection_name, vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE))
            qdrant_client.update_collection(collection_name=collection_name, optimizer_config=OptimizersConfigDiff(indexing_threshold=0))
            print(f"Created collection and updated indexing_threshold=0: {collection_name}")
        except Exception as e2:
            print(f"Error creating collection (attempt 2): {e2}")


def process_all_files(data_dirs: List[str] = [CHUNKED_DATA_DIR], collection_name: str = COLLECTION_NAME):
    create_collection(collection_name)

    json_files = []
    for data_dir in data_dirs:
        dir_path = Path(data_dir)
        if not dir_path.exists():
            print(f"⚠️ Folder {data_dir} không tồn tại, bỏ qua")
            continue
        json_files.extend([f for f in dir_path.glob("*.json") if f.name not in ["all_chunks.json", "stats.json"]])
    print(f"🔍 Found {len(json_files)} JSON files to process")
    all_points = []
    chunk_count = 0
    for json_file in tqdm(json_files, desc="Processing files"):
        points = process_json_file(json_file)
        all_points.extend(points)
        chunk_count += len(points)
        if len(all_points) >= 1000:
            process_in_batches(all_points)
            print(f"Uploaded {len(all_points)} points")
            all_points = []
    if all_points:
        process_in_batches(all_points)
    print(f"Complete! Total {chunk_count} chunks uploaded to collection '{collection_name}'")
    try:
        collection_info = qdrant_client.get_collection(collection_name)
        print(f"Final collection stats:")
        print(f"  - Total points: {collection_info.points_count}")
        print(f"  - Indexed vectors: {collection_info.indexed_vectors_count}")
        print(f"  - Vector size: {collection_info.config.params.vectors.size}")
        print(f"  - Distance metric: {collection_info.config.params.vectors.distance}")
    except Exception as e:
        print(f"Could not retrieve collection stats: {e}")


if __name__ == "__main__":
    print("Starting embedding process and upload to Qdrant")
    print(f"Processing directory: {CHUNKED_DATA_DIR}")
    print(f"Using model: {EMBEDDING_MODEL_NAME}")
    print(f"Collection name: {COLLECTION_NAME}")
    process_all_files(data_dirs=["chunked_json", "price_data", "product_details"])
