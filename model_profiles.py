"""Ollama model profiles shared by setup, chat and computer control."""

MODELS = {
    "cpu2b": "qwen3.5:2b",
    "cpu08b": "qwen3.5:0.8b",
    "4b": "qwen3.5:4b-q4_K_M",
    "9b": "qwen3.5:9b-q4_K_M",
    "3b": "qwen2.5:3b",
}
DEFAULT_MODEL = "cpu2b"
MODEL_LABELS = {
    "cpu2b": "Qwen 2B — без видеокарты, рекомендуется от 8 ГБ ОЗУ",
    "cpu08b": "Qwen 0.8B — мало ОЗУ, проще и быстрее",
    "4b": "Qwen 4B — видеокарта от 4 ГБ",
    "9b": "Qwen 9B — видеокарта от 10 ГБ",
    "3b": "Qwen 3B — прежняя модель, отдельная лицензия",
}
CPU_KEYS = frozenset(("cpu2b", "cpu08b"))

def inference_options(key, options):
    result = dict(options)
    if key in CPU_KEYS:
        result.update(num_gpu=0, num_ctx=4096)
    return result

def inference_timeout(key, default):
    return max(600, default) if key in CPU_KEYS else default

def vision_model_for(key):
    return "qwen2.5vl:3b" if key == "3b" else MODELS[key]
