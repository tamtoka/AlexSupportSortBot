import json
from dataclasses import dataclass
from pathlib import Path

from bot.http import post_json


CATEGORIES = ("payment", "technical", "refund", "other")
PROMPT = Path(__file__).resolve().parents[1] / "prompts" / "classify.txt"
FORMAT = {
    "type": "json_schema",
    "name": "support_category",
    "strict": True,
    "schema": {
        "type": "object",
        "properties": {
            "category": {"type": "string", "enum": list(CATEGORIES)},
            "confidence": {"type": "number", "minimum": 0, "maximum": 1},
        },
        "required": ["category", "confidence"],
        "additionalProperties": False,
    },
}


class ClassificationError(Exception):
    pass


@dataclass(frozen=True)
class Classification:
    category: str
    confidence: float


def parse_response(response):
    if response.get("status") != "completed":
        raise ClassificationError("Модель не завершила ответ")

    try:
        parts = [
            part["text"]
            for item in response["output"]
            if item["type"] == "message"
            for part in item["content"]
            if part["type"] == "output_text"
        ]
        result = json.loads("".join(parts))
    except (KeyError, TypeError, json.JSONDecodeError):
        raise ClassificationError("Модель вернула пустой или некорректный ответ") from None

    if not isinstance(result, dict) or result.keys() != {"category", "confidence"}:
        raise ClassificationError("Ответ не соответствует схеме")
    category = result["category"]
    confidence = result["confidence"]
    if category not in CATEGORIES or type(confidence) not in (int, float) or not 0 <= confidence <= 1:
        raise ClassificationError("Неверная категория или оценка модели")
    return Classification(category, float(confidence))


class Classifier:
    def __init__(self, key, model):
        self.key = key
        self.model = model
        self.prompt = PROMPT.read_text(encoding="utf-8")

    def classify(self, text):
        response = post_json(
            "https://api.openai.com/v1/responses",
            {
                "model": self.model,
                "instructions": self.prompt,
                "input": text,
                "text": {"format": FORMAT},
                "store": False,
                "max_output_tokens": 1024,
            },
            headers={"Authorization": f"Bearer {self.key}"},
            source="OpenAI",
            timeout=30,
        )
        return parse_response(response)
