import os
import time
from typing import Optional

import requests
from dotenv import load_dotenv


# Load environment variables
load_dotenv()

HF_API_TOKEN = os.getenv("HF_API_TOKEN", "")
HF_API_URL = os.getenv(
    "HF_API_URL",
    "https://api-inference.huggingface.co/models/BioMistral/BioMistral-7B",
)


class HuggingFaceInferenceError(Exception):
    pass


def generate_text(
    prompt: str,
    *,
    max_new_tokens: int = 512,
    temperature: float = 0.2,
    top_p: float = 0.95,
    retry: int = 3,
    timeout: int = 120,
    api_url: Optional[str] = None,
) -> str:
    """Call Hugging Face text generation Inference API and return generated text.

    Requires env var HF_API_TOKEN. You may override the API URL via HF_API_URL or parameter.
    """
    url = api_url or HF_API_URL
    headers = {
        "Authorization": f"Bearer {HF_API_TOKEN}",
        "Content-Type": "application/json",
    }

    payload = {
        "inputs": prompt,
        "parameters": {
            "max_new_tokens": max_new_tokens,
            "temperature": temperature,
            "top_p": top_p,
            "return_full_text": False,
        },
        "options": {
            # Wait for the model to load if it's not ready
            "wait_for_model": True
        },
    }

    last_err_text = None
    for attempt in range(1, retry + 1):
        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=timeout)
        except requests.RequestException as req_err:
            last_err_text = str(req_err)
            if attempt == retry:
                raise HuggingFaceInferenceError(f"Request failed: {last_err_text}")
            time.sleep(2 * attempt)
            continue

        if resp.status_code == 200:
            data = resp.json()
            # API may return list of dicts or dict with 'generated_text'
            if isinstance(data, list) and data:
                item = data[0]
                if isinstance(item, dict) and "generated_text" in item:
                    return item["generated_text"].strip()
            elif isinstance(data, dict) and "generated_text" in data:
                return data["generated_text"].strip()
            # Some pipelines return {'error': ...}
            last_err_text = str(data)
        elif resp.status_code in (503, 504):
            # Model loading or gateway timeout; retry
            last_err_text = resp.text
            if attempt < retry:
                time.sleep(2 * attempt)
                continue
        else:
            # Other error statuses; do not retry unless attempts remain
            last_err_text = resp.text
            if attempt < retry:
                time.sleep(2 * attempt)
                continue

    raise HuggingFaceInferenceError(
        f"Inference API failed after {retry} attempts: {last_err_text}"
    )


