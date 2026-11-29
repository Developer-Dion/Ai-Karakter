from openai import OpenAI
import config

# api_key bebas diisi karena LM Studio lokal tidak memeriksanya
_client = OpenAI(base_url=config.LMSTUDIO_URL, api_key="lm-studio")


def tanya_llm(messages, temperature=0.8, max_tokens=None):
    """Kirim daftar pesan ke LM Studio, kembalikan teks balasan."""
    max_tokens = max_tokens or config.MAX_TOKEN_BALASAN
    resp = _client.chat.completions.create(
        model=config.LMSTUDIO_MODEL,
        messages=messages,
        temperature=temperature,
        max_tokens=max_tokens,
    )
    return resp.choices[0].message.content.strip()