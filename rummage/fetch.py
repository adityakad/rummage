"""Download the two AI models (177 MB) into models/ and check that they're exactly the ones used here.

    python -m rummage.fetch
"""
import hashlib
import os
import urllib.request

from .models import MODELS

CLIP = 'https://huggingface.co/Xenova/clip-vit-base-patch32/resolve/6b7c523703ae26e39be4b03774966f8571c7f523'
MINI = 'https://huggingface.co/Xenova/all-MiniLM-L6-v2/resolve/751bff37182d3f1213fa05d7196b954e230abad9'
FILES = {
    'clip/text_model_quantized.onnx': (f'{CLIP}/onnx/text_model_quantized.onnx', '73baab855d406190da9faa498cfedf65f15cf309f4cc7385b7b032e6d08e5c3a'),
    'clip/vision_model_quantized.onnx': (f'{CLIP}/onnx/vision_model_quantized.onnx', '583fd1110a514667812fee7d684952aaf82a99b959760c8d7dca7e0ab9839299'),
    'clip/tokenizer.json': (f'{CLIP}/tokenizer.json', 'f7f3b7af117d467b58374797691a6438d3e6b9e9cef800dfd5dced7f697a90cd'),
    'minilm/model_quantized.onnx': (f'{MINI}/onnx/model_quantized.onnx', 'afdb6f1a0e45b715d0bb9b11772f032c399babd23bfc31fed1c170afc848bdb1'),
    'minilm/tokenizer.json': (f'{MINI}/tokenizer.json', 'da0e79933b9ed51798a3ae27893d3c5fa4a201126cef75586296df9b4d2c62a0'),
}


def good(path, want):
    if not os.path.exists(path): return False
    with open(path, 'rb') as f: return hashlib.file_digest(f, 'sha256').hexdigest() == want if hasattr(hashlib, 'file_digest') else hashlib.sha256(f.read()).hexdigest() == want


def main():
    for name, (url, want) in FILES.items():
        path = os.path.join(MODELS, name)
        if good(path, want): print('have', name); continue
        os.makedirs(os.path.dirname(path), exist_ok=True); print('getting', name, flush=True)
        urllib.request.urlretrieve(url, path + '.part')
        if not good(path + '.part', want): os.remove(path + '.part'); raise SystemExit(f'{name} is not the file I expected, so I deleted it.')
        os.replace(path + '.part', path)


if __name__ == '__main__': main()
