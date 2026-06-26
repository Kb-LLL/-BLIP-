from __future__ import annotations

import os
import re
import sys
from collections import Counter
from pathlib import Path

from src.common import PROJECT_ROOT, resolve_local_model_path


STOPWORDS = {
    "一个",
    "一名",
    "一位",
    "正在",
    "这个",
    "那个",
    "旁边",
    "里面",
    "上面",
    "下面",
    "有",
    "在",
    "的",
    "了",
    "和",
    "与",
}


class ChineseKeywordExtractor:
    def __init__(
        self,
        model_name: str = (
            "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
        ),
        top_n: int = 5,
    ) -> None:
        self.model_name = model_name
        self.top_n = top_n
        self.model = None
        self.backend_name = "jieba-frequency-fallback"
        self.last_error: str | None = None

    def _local_model_path(self) -> str:
        return resolve_local_model_path(self.model_name)

    def load(self) -> None:
        if self.model is not None:
            return
        os.environ.setdefault("USE_TF", "0")
        blocked_modules = ("torchcodec", "torchcodec.decoders")
        inserted = []
        for module_name in blocked_modules:
            if module_name not in sys.modules:
                sys.modules[module_name] = None
                inserted.append(module_name)
        try:
            from keybert import KeyBERT
            from sentence_transformers import SentenceTransformer
        finally:
            for module_name in inserted:
                sys.modules.pop(module_name, None)

        model_path = self._local_model_path()
        sentence_model = SentenceTransformer(
            model_path,
            device="cpu",
            local_files_only=True,
        )
        self.model = KeyBERT(model=sentence_model)
        self.backend_name = "KeyBERT + multilingual MiniLM"
        self.last_error = None

    @staticmethod
    def _candidates(text: str) -> list[str]:
        try:
            import jieba.analyse

            words = jieba.analyse.extract_tags(text, topK=20, withWeight=False)
        except ImportError:
            words = re.findall(r"[\u4e00-\u9fff]{2,6}", text)
        return list(
            dict.fromkeys(
                word.strip()
                for word in words
                if len(word.strip()) >= 2 and word.strip() not in STOPWORDS
            )
        )

    def extract(self, text: str) -> list[str]:
        candidates = self._candidates(text)
        if not candidates:
            return []
        try:
            import jieba
            from sklearn.feature_extraction.text import CountVectorizer

            self.load()
            vectorizer = CountVectorizer(
                tokenizer=jieba.lcut,
                token_pattern=None,
                lowercase=False,
                vocabulary=candidates,
            )
            ranked = self.model.extract_keywords(
                text,
                vectorizer=vectorizer,
                top_n=min(self.top_n, len(candidates)),
                use_mmr=True,
                diversity=0.35,
            )
            return [word for word, _ in ranked]
        except Exception as exc:
            self.last_error = str(exc)
            self.backend_name = "jieba-frequency-fallback"
            counts = Counter(candidates)
            return [word for word, _ in counts.most_common(self.top_n)]
