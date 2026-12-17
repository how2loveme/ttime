import os

import requests

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
# OpenRouter 무료 모델 자동 라우터 (요청마다 사용 가능한 무료 모델 중 선택)
MODEL = "openrouter/free"


def chat_completion(prompt, temperature=0.3, timeout=45):
    """OpenRouter chat completion. API 키가 없거나 실패 시 None 반환."""
    api_key = os.environ.get('OPENROUTER_API_KEY')
    if not api_key:
        return None
    try:
        resp = requests.post(
            OPENROUTER_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://ttime.softworksapp.cloud",
                "X-Title": "ttime",
            },
            json={
                "model": MODEL,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": temperature,
            },
            timeout=timeout,
        )
        resp.raise_for_status()
        return resp.json()['choices'][0]['message']['content']
    except Exception:
        return None


def generate_order_script(data):
    """투표 데이터를 전화주문 스크립트로 변환. 실패/미설정 시 None."""
    import json
    prompt = (
        "당신은 팀 티타임 음료 전화주문 스크립트 작성자입니다.\n"
        "아래 JSON 데이터를 바탕으로 커피숍에 전화로 주문할 때 그대로 읽을 수 있는 "
        "자연스러운 한국어 스크립트를 작성하세요.\n\n"
        "규칙:\n"
        "- 음료별 총 수량과, 수량 중 일부에만 적용되는 옵션(댓글)을 사람이 말하듯 표현하세요.\n"
        "  (예: \"카페라떼 3잔, 그중 1잔은 저지방우유\")\n"
        "- 각 투표자의 댓글은 본인이 선택한 음료의 옵션으로 해석하세요.\n"
        "- 투표하지 않은 사람의 댓글은 '기타 요청사항'으로 분리하세요.\n"
        "- 예상 금액이 있으면 마지막에 포함하세요.\n"
        "- 마크다운 없이 plain text로, '■'로 섹션을 구분하세요.\n"
        "- 첫 줄은 \"[커피점] 날짜 티타임 주문\" 형식의 제목으로 시작하세요.\n\n"
        f"데이터:\n{json.dumps(data, ensure_ascii=False)}"
    )
    text = chat_completion(prompt)
    return text.strip() if text else None
