import os

import requests

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
# OPENROUTER_MODEL env로 모델 교체 가능 (기본: DeepSeek V3.2)
MODEL = os.environ.get('OPENROUTER_MODEL', 'deepseek/deepseek-v3.2')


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
        "당신은 팀 티타임 음료를 커피숍에 전화로 주문하는 사람입니다. "
        "주문받는 직원에게 실제로 말하듯 자연스러운 한국어 통화체로 주문 스크립트를 작성하세요.\n\n"
        "규칙:\n"
        "- 데이터의 coffee_shop 값을 넣어 "
        "\"안녕하세요, ○○이죠? 전화주문하겠습니다.\" 형식으로 시작하세요.\n"
        "- 메뉴를 수량과 함께 한 줄에 하나씩, 각 음료마다 줄바꿈해서 쓰세요.\n"
        "  형식: \"메뉴명 N잔,\" — 마지막 항목 뒤 쉼표는 빼고 줄을 마무리하세요.\n"
        "  예:\n"
        "  아이스 카페라떼 3잔,\n"
        "  아이스 아메리카노 1잔은 저지방우유로 해주시고,\n"
        "  핫 라떼 1잔\n"
        "- 메뉴명의 \"H-\" 접두사는 핫(따뜻한 것), \"I-\" 접두사는 아이스로 바꿔 읽으세요. "
        "접두사가 없으면 메뉴명 그대로 읽으세요.\n"
        "- 각 투표자의 댓글(options)은 본인이 선택한 음료의 옵션/요청으로 해석해 "
        "해당 음료 주문에 반영하세요.\n"
        "- 투표하지 않은 사람의 댓글(extra_comments)은 주문 말미에 "
        "\"그리고 ~도 부탁드려요\" 형태의 기타 요청으로 포함하세요.\n"
        "- 마크다운/제목/불릿 없이 사람이 말하는 어조의 plain text로만 작성하고, "
        "데이터의 total_drinks 값을 넣어 \"이상으로 총 N잔입니다. 감사합니다.\"로 끝내세요.\n\n"
        f"데이터:\n{json.dumps(data, ensure_ascii=False)}"
    )
    text = chat_completion(prompt)
    return text.strip() if text else None
