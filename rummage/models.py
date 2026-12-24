"""The two small AI models, run on the processor with ONNX Runtime.

Reader   turns words into 384 numbers, so that "couch" lands near "sofa"   (MiniLM, Apache 2.0)
Looker   turns photos and words into the same 512 numbers                  (CLIP, MIT)
"""
import os
import threading

import numpy as np
import onnxruntime as ort
from PIL import Image, ImageOps
from tokenizers import Tokenizer

MODELS = os.environ.get('RUMMAGE_MODELS', os.path.join(os.path.dirname(__file__), '..', 'models'))


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


class Lazy:
    """Loads a model the first time it's needed. The free server has 512 MB in all, so it stays careful."""

    def __init__(self, path, threads=None):
        self.path, self.threads, self.lock, self._run = path, threads or int(os.environ.get('RUMMAGE_THREADS', '1')), threading.Lock(), None

    def __call__(self, feeds):
        with self.lock:
            if self._run is None:
                o = ort.SessionOptions()
                o.intra_op_num_threads, o.inter_op_num_threads = self.threads, 1
                o.enable_cpu_mem_arena = o.enable_mem_pattern = False
                self._run = ort.InferenceSession(os.path.join(MODELS, self.path), o, providers=['CPUExecutionProvider'])
                self.inputs = {i.name for i in self._run.get_inputs()}
        return self._run.run(None, {k: v for k, v in feeds.items() if k in self.inputs})


class Reader:
    def __init__(self, threads=None):
        self.model = Lazy('minilm/model_quantized.onnx', threads)
        self.tok = Tokenizer.from_file(os.path.join(MODELS, 'minilm/tokenizer.json'))
        self.tok.enable_truncation(96); self.tok.enable_padding()

    def __call__(self, texts):
        e = self.tok.encode_batch(list(texts))
        ids = np.array([x.ids for x in e], np.int64); mask = np.array([x.attention_mask for x in e], np.int64)
        out = self.model({'input_ids': ids, 'attention_mask': mask, 'token_type_ids': np.zeros_like(ids)})[0]
        return unit((out * mask[..., None]).sum(1) / mask.sum(1, keepdims=True)).astype(np.float32)


class Looker:
    MEAN = np.array([0.48145466, 0.4578275, 0.40821073], np.float32)
    STD = np.array([0.26862954, 0.26130258, 0.27577711], np.float32)

    def __init__(self, threads=None):
        self.see = Lazy('clip/vision_model_quantized.onnx', threads)
        self.read = Lazy('clip/text_model_quantized.onnx', threads)
        self.tok = Tokenizer.from_file(os.path.join(MODELS, 'clip/tokenizer.json'))
        self.tok.enable_truncation(77)

    def prepare(self, image):
        """The whole photo on a white square. Cropping would cut the shade off a tall lamp."""
        image = ImageOps.exif_transpose(image).convert('RGB')
        image.thumbnail((224, 224), Image.BICUBIC) if max(image.size) > 224 else None
        if max(image.size) < 224:
            k = 224 / max(image.size); image = image.resize((max(1, round(image.width * k)), max(1, round(image.height * k))), Image.BICUBIC)
        sheet = Image.new('RGB', (224, 224), 'white'); sheet.paste(image, ((224 - image.width) // 2, (224 - image.height) // 2))
        return ((np.asarray(sheet, np.float32) / 255 - self.MEAN) / self.STD).transpose(2, 0, 1)

    def photos(self, images):
        return unit(self.see({'pixel_values': np.stack([self.prepare(i) for i in images])})[0]).astype(np.float32)

    def words(self, text):
        ids = np.array([self.tok.encode(text).ids], np.int64)
        return unit(self.read({'input_ids': ids, 'attention_mask': np.ones_like(ids)})[0])[0].astype(np.float32)
