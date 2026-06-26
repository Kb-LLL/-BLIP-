from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from typing import Iterable, Sequence


TOKEN_PATTERN = re.compile(r"[a-z0-9]+(?:'[a-z]+)?")


def tokenize(text: str) -> list[str]:
    return TOKEN_PATTERN.findall(text.lower())


def ngrams(tokens: Sequence[str], n: int) -> Counter[tuple[str, ...]]:
    return Counter(tuple(tokens[index : index + n]) for index in range(len(tokens) - n + 1))


def _closest_reference_length(hypothesis_length: int, refs: list[list[str]]) -> int:
    return min(
        (len(ref) for ref in refs),
        key=lambda value: (abs(value - hypothesis_length), value),
    )


def corpus_bleu(
    hypotheses: Sequence[str],
    references: Sequence[Sequence[str]],
    max_order: int = 4,
) -> dict[str, float]:
    clipped = [0] * max_order
    totals = [0] * max_order
    hypothesis_length = 0
    reference_length = 0

    for hypothesis, ref_texts in zip(hypotheses, references):
        hyp = tokenize(hypothesis)
        refs = [tokenize(ref) for ref in ref_texts]
        hypothesis_length += len(hyp)
        reference_length += _closest_reference_length(len(hyp), refs)
        for order in range(1, max_order + 1):
            hyp_counts = ngrams(hyp, order)
            max_ref_counts: Counter = Counter()
            for ref in refs:
                ref_counts = ngrams(ref, order)
                for gram, count in ref_counts.items():
                    max_ref_counts[gram] = max(max_ref_counts[gram], count)
            clipped[order - 1] += sum(
                min(count, max_ref_counts[gram])
                for gram, count in hyp_counts.items()
            )
            totals[order - 1] += sum(hyp_counts.values())

    precisions = [
        (clipped[index] + 1.0) / (totals[index] + 1.0)
        for index in range(max_order)
    ]
    if hypothesis_length == 0:
        brevity_penalty = 0.0
    elif hypothesis_length > reference_length:
        brevity_penalty = 1.0
    else:
        brevity_penalty = math.exp(1 - reference_length / hypothesis_length)

    scores: dict[str, float] = {}
    for order in range(1, max_order + 1):
        geometric_mean = math.exp(
            sum(math.log(value) for value in precisions[:order]) / order
        )
        scores[f"BLEU-{order}"] = brevity_penalty * geometric_mean
    return scores


def _f1(overlap: int, predicted: int, reference: int) -> float:
    if overlap <= 0 or predicted <= 0 or reference <= 0:
        return 0.0
    precision = overlap / predicted
    recall = overlap / reference
    return 2 * precision * recall / (precision + recall)


def _lcs_length(left: Sequence[str], right: Sequence[str]) -> int:
    previous = [0] * (len(right) + 1)
    for left_token in left:
        current = [0]
        for index, right_token in enumerate(right, start=1):
            if left_token == right_token:
                current.append(previous[index - 1] + 1)
            else:
                current.append(max(previous[index], current[-1]))
        previous = current
    return previous[-1]


def rouge_scores(
    hypotheses: Sequence[str], references: Sequence[Sequence[str]]
) -> dict[str, float]:
    totals = {"ROUGE-1": 0.0, "ROUGE-2": 0.0, "ROUGE-L": 0.0}
    for hypothesis, ref_texts in zip(hypotheses, references):
        hyp = tokenize(hypothesis)
        best = {key: 0.0 for key in totals}
        for ref_text in ref_texts:
            ref = tokenize(ref_text)
            for order, key in ((1, "ROUGE-1"), (2, "ROUGE-2")):
                hyp_grams = ngrams(hyp, order)
                ref_grams = ngrams(ref, order)
                overlap = sum((hyp_grams & ref_grams).values())
                best[key] = max(
                    best[key],
                    _f1(overlap, sum(hyp_grams.values()), sum(ref_grams.values())),
                )
            lcs = _lcs_length(hyp, ref)
            best["ROUGE-L"] = max(best["ROUGE-L"], _f1(lcs, len(hyp), len(ref)))
        for key, value in best.items():
            totals[key] += value
    count = max(len(hypotheses), 1)
    return {key: value / count for key, value in totals.items()}


def meteor_score(
    hypotheses: Sequence[str], references: Sequence[Sequence[str]]
) -> float:
    """Dependency-free METEOR approximation with exact unigram matching."""
    total = 0.0
    for hypothesis, ref_texts in zip(hypotheses, references):
        hyp = tokenize(hypothesis)
        best = 0.0
        for ref_text in ref_texts:
            ref = tokenize(ref_text)
            overlap = sum((Counter(hyp) & Counter(ref)).values())
            if not overlap:
                continue
            precision = overlap / max(len(hyp), 1)
            recall = overlap / max(len(ref), 1)
            harmonic = (10 * precision * recall) / (recall + 9 * precision)

            matches = []
            used = set()
            for hyp_index, token in enumerate(hyp):
                for ref_index, ref_token in enumerate(ref):
                    if token == ref_token and ref_index not in used:
                        matches.append((hyp_index, ref_index))
                        used.add(ref_index)
                        break
            chunks = 0
            previous = None
            for match in matches:
                if previous is None or match != (previous[0] + 1, previous[1] + 1):
                    chunks += 1
                previous = match
            penalty = 0.5 * (chunks / overlap) ** 3
            best = max(best, harmonic * (1 - penalty))
        total += best
    return total / max(len(hypotheses), 1)


def cider_score(
    hypotheses: Sequence[str],
    references: Sequence[Sequence[str]],
    max_order: int = 4,
    sigma: float = 6.0,
) -> float:
    """CIDEr-D style TF-IDF n-gram cosine score scaled by 10."""
    document_frequency: list[Counter] = [Counter() for _ in range(max_order)]
    for ref_texts in references:
        for order in range(1, max_order + 1):
            unique = set()
            for ref_text in ref_texts:
                unique.update(ngrams(tokenize(ref_text), order).keys())
            document_frequency[order - 1].update(unique)

    document_count = max(len(references), 1)

    def vector(tokens: list[str], order: int) -> tuple[dict, float]:
        counts = ngrams(tokens, order)
        total = max(sum(counts.values()), 1)
        result = {}
        for gram, count in counts.items():
            df = max(document_frequency[order - 1][gram], 1)
            result[gram] = (count / total) * math.log(document_count / df)
        norm = math.sqrt(sum(value * value for value in result.values()))
        return result, norm

    image_scores = []
    for hypothesis, ref_texts in zip(hypotheses, references):
        hyp_tokens = tokenize(hypothesis)
        order_scores = []
        for order in range(1, max_order + 1):
            hyp_vector, hyp_norm = vector(hyp_tokens, order)
            similarities = []
            for ref_text in ref_texts:
                ref_tokens = tokenize(ref_text)
                ref_vector, ref_norm = vector(ref_tokens, order)
                dot = sum(
                    value * ref_vector.get(gram, 0.0)
                    for gram, value in hyp_vector.items()
                )
                cosine = dot / (hyp_norm * ref_norm) if hyp_norm and ref_norm else 0.0
                length_penalty = math.exp(
                    -((len(hyp_tokens) - len(ref_tokens)) ** 2) / (2 * sigma**2)
                )
                similarities.append(cosine * length_penalty)
            order_scores.append(sum(similarities) / max(len(similarities), 1))
        image_scores.append(10 * sum(order_scores) / max_order)
    return sum(image_scores) / max(len(image_scores), 1)


def compute_caption_metrics(
    hypotheses: Sequence[str], references: Sequence[Sequence[str]]
) -> dict[str, float]:
    if len(hypotheses) != len(references):
        raise ValueError("Hypotheses and references must have equal lengths.")
    if not hypotheses:
        return {
            "BLEU-1": 0.0,
            "BLEU-2": 0.0,
            "BLEU-3": 0.0,
            "BLEU-4": 0.0,
            "ROUGE-1": 0.0,
            "ROUGE-2": 0.0,
            "ROUGE-L": 0.0,
            "METEOR": 0.0,
            "CIDEr": 0.0,
        }
    scores = corpus_bleu(hypotheses, references)
    scores.update(rouge_scores(hypotheses, references))
    scores["METEOR"] = meteor_score(hypotheses, references)
    scores["CIDEr"] = cider_score(hypotheses, references)
    return {key: round(float(value), 6) for key, value in scores.items()}

