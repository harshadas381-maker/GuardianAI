from functools import lru_cache

import json
import os
import httpx



MAX_INPUT_LENGTH = 128
MAX_OUTPUT_TOKENS = 64
MAX_TEXT_LENGTH = 2000

MODEL_NAMES = {
    "marathi": "Helsinki-NLP/opus-mt-mr-en",
    "hindi": "Helsinki-NLP/opus-mt-hi-en",
    "bengali": "Helsinki-NLP/opus-mt-bn-en",
    "urdu": "Helsinki-NLP/opus-mt-ur-en",
}


@lru_cache(maxsize=4)
def _load_model(language: str):
    """Load and cache one local translation model on CPU."""
    import torch
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
    model_name = MODEL_NAMES[language]

    tokenizer = AutoTokenizer.from_pretrained(
        model_name,
        local_files_only=True,
    )
    model = AutoModelForSeq2SeqLM.from_pretrained(
        model_name,
        local_files_only=True,
    )

    model.to("cpu")
    model.eval()
    return tokenizer, model


def _translate(text: str, language: str) -> tuple[str, bool]:
    """Translate text locally. Never claim failure is success."""
    if not isinstance(text, str) or not text.strip():
        return text if isinstance(text, str) else "", False

    text = text.strip()
    if len(text) > MAX_TEXT_LENGTH:
        return text, False

    try:
        tokenizer, model = _load_model(language)
        inputs = tokenizer(
            text,
            return_tensors="pt",
            truncation=True,
            max_length=MAX_INPUT_LENGTH,
        )

        with torch.inference_mode():
            output = model.generate(
                **inputs,
                max_new_tokens=MAX_OUTPUT_TOKENS,
                num_beams=2,
            )

        translated = tokenizer.decode(
            output[0],
            skip_special_tokens=True,
        ).strip()

        if not translated:
            print(f"Local {language} translation returned empty output.")
            return text, False

        print(f"Local {language} translation output:", repr(translated))
        return translated, True

    except Exception as exc:
        print(f"Local {language} translation failed:", repr(exc))
        return text, False


def translate_marathi_to_english(text: str) -> tuple[str, bool]:
    """Translate Marathi through the private IndicTrans2 Gradio Space."""
    if not isinstance(text, str) or not text.strip():
        return text if isinstance(text, str) else "", False

    text = text.strip()
    if len(text) > MAX_TEXT_LENGTH:
        return text, False

    token = os.getenv("HF_TOKEN", "").strip()
    if not token:
        print("IndicTrans2 translation unavailable: HF_TOKEN is not configured.")
        return text, False

    base_url = "https://harshada14-guardianai-indictrans2.hf.space"
    endpoint = f"{base_url}/gradio_api/call/translate_marathi_to_english"
    headers = {"Authorization": f"Bearer {token}"}

    try:
        timeout = httpx.Timeout(240.0, connect=20.0)

        with httpx.Client(timeout=timeout, follow_redirects=True) as client:
            submit = client.post(
                endpoint,
                headers=headers,
                json={"data": [text]},
            )
            submit.raise_for_status()

            event_id = submit.json().get("event_id")
            if not event_id:
                print("IndicTrans2 API did not return an event ID.")
                return text, False

            result = None
            stream_url = f"{endpoint}/{event_id}"

            with client.stream("GET", stream_url, headers=headers) as response:
                response.raise_for_status()
                current_event = ""

                for line in response.iter_lines():
                    if line.startswith("event:"):
                        current_event = line[6:].strip()

                    elif line.startswith("data:"):
                        payload = line[5:].strip()

                        if current_event == "error":
                            raise RuntimeError("Gradio translation event failed.")

                        if current_event == "complete":
                            result = json.loads(payload)
                            break

            if isinstance(result, list) and result:
                result = result[0]

            if (
                isinstance(result, dict)
                and result.get("success") is True
                and isinstance(result.get("translated_text"), str)
                and result["translated_text"].strip()
            ):
                translated = result["translated_text"].strip()
                print("IndicTrans2 Marathi translation succeeded.")
                return translated, True

            print("IndicTrans2 returned an invalid or unsuccessful result.")
            return text, False

    except Exception as exc:
        print("IndicTrans2 Marathi translation failed:", type(exc).__name__)
        return text, False

def translate_hindi_to_english(text: str) -> tuple[str, bool]:
    return _translate(text, "hindi")


def translate_bengali_to_english(text: str) -> tuple[str, bool]:
    return _translate(text, "bengali")


def translate_urdu_to_english(text: str) -> tuple[str, bool]:
    return _translate(text, "urdu")
