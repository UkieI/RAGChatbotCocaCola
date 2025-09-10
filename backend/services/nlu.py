from typing import Dict, Any, List, Optional, Tuple
import json
import re


class NLUPipeline:
    def __init__(self, llm_model):
        self.llm = llm_model

    def analyze_user_input(self, text: str, conversation_history: Optional[List] = None) -> Dict[str, Any]:

        history_context = ""
        if conversation_history:
            history_context = "Lịch sử hội thoại gần đây:\n"
            for i, msg in enumerate(conversation_history[-3:]):
                history_context += f"- {msg.get('role', 'user')}: {msg.get('content', '')}\n"
            history_context += "\n"

        nlu_prompt = f"""
                    Bạn là một chuyên gia phân tích ngôn ngữ tự nhiên cho hệ thống AI hỗ trợ bán hàng Coca-Cola Việt Nam.

                    {history_context}

                    Tin nhắn cần phân tích: "{text}"

                    Hãy phân tích và trả về kết quả theo định dạng JSON chính xác sau:

                    {{
                        "intent": "tên_intent",
                        "confidence": số_từ_0_đến_1,
                        "entities": {{
                            "product": "tên_sản_phẩm_nếu_có",
                            "quantity": "số_lượng_nếu_có", 
                            "city": "tên_thành_phố_nếu_có",
                            "price_range": "khoảng_giá_nếu_có",
                            "time": "thời_gian_nếu_có",ml_model.pkl
                            "contact_info": "thông_tin_liên_lạc_nếu_có"
                        }},
                    }}

                    **Danh sách Intent có thể:**
                    - "order": Muốn đặt hàng, mua sản phẩm
                    - "check_inventory": Kiểm tra tồn kho, hàng còn không
                    - "product_info": Hỏi thông tin sản phẩm, giá cả, tính năng
                    - "promotion": Hỏi về khuyến mãi, ưu đãi, giảm giá
                    - "delivery": Hỏi về giao hàng, vận chuyển, thời gian
                    - "complaint": Phàn nàn, khiếu nại, không hài lòng
                    - "support": Cần hỗ trợ kỹ thuật, giải đáp thắc mắc
                    - "greeting": Chào hỏi, làm quen
                    - "goodbye": Chào tạm biệt, kết thúc cuộc trò chuyện
                    - "payment": Hỏi về thanh toán, phương thức trả tiền
                    - "cancel_order": Hủy đơn hàng
                    - "track_order": Theo dõi đơn hàng
                    - "feedback": Góp ý, đánh giá
                    - "other": Các ý định khác

                    **Sản phẩm Coca-Cola phổ biến:**
                    - Coca Cola, Coke (các loại: Classic, Zero, Light)
                    - Sprite, 7Up
                    - Fanta (cam, nho, dứa)
                    - Nutriboost (sữa có gas)
                    - Nước suối Dasani
                    - Schweppes
                    - Aquarius

                    **Thành phố chính:**
                    - Hà Nội, Thành phố Hồ Chí Minh, Đà Nẵng, Cần Thơ, Hải Phòng, Nha Trang, Huế, Vũng Tàu

                    CHỈ trả về JSON, không có text khác.
                    """
        try:
            result_text = self.llm.generate_content(nlu_prompt).text.strip()
            json_match = re.search(r"\{[\s\S]*\}", result_text)
            return json.loads(json_match.group())
        except Exception as e:
            print(f"Error in LLM NLU analysis: {e}")
            return

    def generate_response(self, user_query: str, context: str, nlu_result: Dict, conversation_history: Optional[List] = None) -> Tuple[str, Optional[Dict]]:
        entities = nlu_result.get("entities", {})

        adaptive_prompt = f"""
            Bạn là AI Agent thông minh của Coca-Cola Việt Nam. Hãy trả lời một cách
            "tone": "nhiệt tình và vui vẻ",
            "style": "hỗ trợ năng động",
            "guidelines":
            - Thể hiện sự vui mừng khi được hỗ trợ
            - Sử dụng emoji và ngôn ngữ tích cực
            - Cung cấp thông tin chi tiết và hữu ích
            - Gợi ý thêm sản phẩm/dịch vụ phù hợp
      
            **Câu hỏi:** {user_query}

            **Thông tin tham khảo:**
            {context}

            **Entities được nhận diện:**
            {json.dumps(entities, ensure_ascii=False, indent=2)}


            **Định dạng trả lời:**
            1. Câu trả lời chính (thích ứng với sentiment)
            Trả lời:
        """

        try:
            response = self.llm.generate_content(adaptive_prompt)
            raw_output = response.text.strip()
            return raw_output

        except Exception as e:
            print(f"Error in adaptive response generation: {e}")
            return "Xin lỗi, tôi đang gặp sự cố kỹ thuật. Vui lòng thử lại sau.", None
