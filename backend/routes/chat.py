import os
from typing import Dict, List
from fastapi import APIRouter, HTTPException
from backend.models import ChatRequest, ChatResponse, NLUResult
from backend.services.embeddings import get_embeddings, combine_embeddings, process_chunk_data
from backend.services.qdrant import search_in_qdrant
from backend.services.utils import validate_image_base64
from backend.services.nlu import NLUPipeline
from backend.config import COLLECTION_NAME, GEMINI_API_KEY, QDRANT_API_KEY, QDRANT_URL, TOP_K
import google.generativeai as genai
from qdrant_client import QdrantClient


router = APIRouter(tags=["Chat"])

qdrant = QdrantClient(url=QDRANT_URL, api_key=QDRANT_API_KEY, timeout=120.0)
genai.configure(api_key=GEMINI_API_KEY)

gemini = genai.GenerativeModel("gemini-2.5-flash")
nlu_pipeline = NLUPipeline(gemini)


## Ghi nhớ hội dung cuộc hội thoại
conversation_history = {}


def get_conversation_history(session_id: str) -> List[Dict]:
    return conversation_history.get(session_id, [])


def add_to_conversation_history(session_id: str, role: str, content: str):
    if session_id not in conversation_history:
        conversation_history[session_id] = []

    conversation_history[session_id].append({"role": role, "content": content, "timestamp": os.time.time() if hasattr(os, "time") else 0})

    if len(conversation_history[session_id]) > 10:
        conversation_history[session_id] = conversation_history[session_id][-10:]


@router.post("/chat", response_model=ChatResponse, tags=["Chat"])
async def chat_endpoint(request: ChatRequest, session_id: str = "default"):
    user_query = request.message

    try:
        history = get_conversation_history(session_id)

        nlu_result = nlu_pipeline.analyze_user_input(user_query, history)

        content_emb = get_embeddings([user_query])
        query_vector = combine_embeddings(content_emb[0])

        results = qdrant.search(collection_name=COLLECTION_NAME, query_vector=query_vector.tolist(), limit=TOP_K, with_payload=True)

        context_parts = []
        valid_images = []

        for idx, r in enumerate(results):
            payload = r.payload or {}
            markdown_content, images = process_chunk_data(payload)

            context_part = f"### Tài liệu tham khảo #{idx + 1}\n"
            context_part += f"**Độ tương đồng:** {r.score:.2f}\n"
            context_part += markdown_content

            if images:
                context_part += "\n\n**Ảnh liên quan:**\n"
                for i, img_base64 in enumerate(images):
                    if validate_image_base64(img_base64):
                        img_ref = f"image_{idx}_{i}"
                        valid_images.append(img_base64)
                        context_part += f"![{img_ref}](attachment://{img_ref})\n"
                    else:
                        context_part += "⚠️ Ảnh không hợp lệ (bỏ qua)\n"

            context_parts.append(context_part)

        context = "\n---\n".join(context_parts)

        text_response = nlu_pipeline.generate_response(user_query, context, nlu_result, history)

        add_to_conversation_history(session_id, "user", user_query)
        add_to_conversation_history(session_id, "assistant", text_response)

        return {
            "response": text_response,
            "context": context,
            "nlu": NLUResult(
                intent=nlu_result["intent"],
                confidence=nlu_result["confidence"],
            ),
            "images": valid_images if valid_images else None,
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi xử lý yêu cầu: {str(e)}")
