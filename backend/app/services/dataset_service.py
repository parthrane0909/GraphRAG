"""Dataset pipeline: scientific_papers[pubmed] + PubMedQA[pqa_labeled] matching.

Faithful to documented requirements with a *documented, recorded* source resolution:

- Documented dataset `alexaapo/scientific_papers[pubmed]` is tried first; if it is not resolvable
  on the Hub (it currently is not), we fall back to the schema-identical mirror
  `armanc/scientific_papers[pubmed]`. The requested name, resolved name, and fallback usage are
  recorded in the dataset audit. Nothing is silent.
- `scientific_papers` does NOT provide PubMed IDs, titles, or dates. We never fabricate them.
  We *recover* a PubMed ID for an abstract only by matching its normalized text against PubMedQA
  (`pubid` + provided context); otherwise `pmid` is null. `article_id` is always a stable,
  non-fabricated identifier (recovered PubMed ID if found, else `pubmed-<sha1[:16]>`).
- PubMedQA filtering retains only questions whose PubMed ID appears in the selected 5,000
  abstracts. Actual matching count is reported; the dataset is never silently expanded.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from app.core.config import get_settings
from app.core.exceptions import DatasetError
from app.core.logging import get_logger
from app.models.article import Article

logger = get_logger(__name__)

# Schema-identical mirror used only if the documented source cannot be resolved.
SCIENTIFIC_PAPERS_FALLBACKS = ["armanc/scientific_papers"]
PUBMEDQA_ALIASES = {"pubmed_qa": "qiaojin/PubMedQA", "pubmedqa": "qiaojin/PubMedQA"}

_WS = re.compile(r"\s+")
_NONALNUM = re.compile(r"[^a-z0-9 ]")


def normalize_text(s: str | None) -> str:
    """Conservative normalization for matching: lowercase, collapse ws, strip punctuation."""
    s = _WS.sub(" ", (s or "").lower()).strip()
    return _NONALNUM.sub("", s)


def stable_article_id(text: str, prefix: str = "pubmed") -> str:
    """Stable, non-fabricated id for sources without identifiers. `pubmed-<sha1[:16]>`."""
    return f"{prefix}-" + hashlib.sha1(normalize_text(text).encode("utf-8")).hexdigest()[:16]


def _parse_pubmedqa_context(ctx: object) -> list[str]:
    """PubMedQA `context` may be a dict, a JSON string, or a repr string."""
    if isinstance(ctx, dict):
        contexts = ctx.get("contexts", [])
        return [str(c) for c in contexts] if isinstance(contexts, list) else []
    if isinstance(ctx, str):
        for loader in (json.loads, _safe_literal):
            try:
                parsed = loader(ctx)
                if isinstance(parsed, dict):
                    contexts = parsed.get("contexts", [])
                    return [str(c) for c in contexts] if isinstance(contexts, list) else []
            except Exception:  # noqa: BLE001
                continue
    return []


def _safe_literal(s: str) -> object:
    import ast

    return ast.literal_eval(s)


@dataclass
class QARecord:
    """PubMedQA record (gold)."""

    question_id: str
    question: str
    gold_article_id: str  # PubMed ID
    gold_chunk_ids: list[str] = field(default_factory=list)  # filled after chunking
    reference_answer: str = ""  # PubMedQA long answer
    final_decision: str | None = None
    context_abstracts: list[str] = field(default_factory=list)
    source_dataset: str = ""


@dataclass
class DatasetAudit:
    requested_scientific_dataset: str
    resolved_scientific_dataset: str
    scientific_fallback_used: bool
    scientific_subset: str
    total_source_records: int | None
    selected_abstract_count: int
    matching_qa_record_count: int
    missing_article_identifiers: int
    missing_metadata: dict[str, int]
    usable_evaluation_records: int
    random_seed: int
    sample_size_requested: int
    pubmedqa_dataset: str
    pubmedqa_resolved: str
    pubmedqa_subset: str
    pubmedqa_total_records: int | None
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return dict(self.__dict__)


class DatasetService:
    def __init__(self) -> None:
        self._settings = get_settings()

    # ---------- loading ----------
    def _load_scientific_stream(self, dataset: str, subset: str):
        from datasets import load_dataset

        try:
            return load_dataset(dataset, subset, split="train", streaming=True)
        except Exception as exc:  # noqa: BLE001
            raise DatasetError(f"Failed to load {dataset}[{subset}]", detail=str(exc)) from exc

    def _resolve_scientific(self, dataset: str, subset: str):
        """Try documented source, then recorded schema-identical mirrors."""
        try:
            stream = self._load_scientific_stream(dataset, subset)
            # probe one record to confirm the config exists
            it = iter(stream)
            next(it)
            return self._load_scientific_stream(dataset, subset), dataset, False
        except DatasetError:
            pass
        for fb in SCIENTIFIC_PAPERS_FALLBACKS:
            if fb == dataset:
                continue
            try:
                stream = self._load_scientific_stream(fb, subset)
                it = iter(stream)
                next(it)
                logger.warning("Scientific dataset '%s' unresolved; using mirror '%s'", dataset, fb)
                return self._load_scientific_stream(fb, subset), fb, True
            except DatasetError:
                continue
        raise DatasetError(f"Could not resolve scientific dataset '{dataset}[{subset}]'")

    def load_pubmedqa(self, dataset: str, subset: str) -> list[dict]:
        from datasets import load_dataset

        repo = PUBMEDQA_ALIASES.get(dataset, dataset)
        try:
            ds = load_dataset(repo, subset, split="train")
        except Exception as exc:  # noqa: BLE001
            raise DatasetError(f"Failed to load {repo}[{subset}]", detail=str(exc)) from exc
        return [dict(r) for r in ds]

    # ---------- main pipeline ----------
    def prepare(
        self,
        *,
        dataset: str | None = None,
        subset: str | None = None,
        sample_size: int | None = None,
        seed: int | None = None,
        pubmedqa_dataset: str | None = None,
        pubmedqa_subset: str | None = None,
        output_dir: Path | None = None,
    ) -> tuple[list[Article], list[QARecord], DatasetAudit]:
        s = self._settings
        dataset = dataset or s.scientific_papers_dataset
        subset = subset or s.scientific_papers_subset
        sample_size = sample_size if sample_size is not None else s.dataset_sample_size
        seed = seed if seed is not None else s.random_seed
        pubmedqa_dataset = pubmedqa_dataset or s.pubmedqa_dataset
        pubmedqa_subset = pubmedqa_subset or s.pubmedqa_subset
        output_dir = output_dir or (s.data_dir / "processed")

        logger.info("Loading PubMedQA %s[%s]", pubmedqa_dataset, pubmedqa_subset)
        qa_raw = self.load_pubmedqa(pubmedqa_dataset, pubmedqa_subset)
        qa_index = _build_qa_index(qa_raw, PUBMEDQA_ALIASES.get(pubmedqa_dataset, pubmedqa_dataset))

        logger.info("Loading scientific abstracts %s[%s]", dataset, subset)
        stream, resolved, fallback_used = self._resolve_scientific(dataset, subset)
        total_source_records = _num_examples(stream, subset)

        # Reproducible streaming shuffle sample (fixed seed). No silent expansion.
        shuffled = stream.shuffle(seed=seed, buffer_size=max(10_000, sample_size * 2))
        sampled = list(shuffled.take(sample_size))

        articles: list[Article] = []
        pmid_recovered = 0
        missing_id = 0
        for rec in sampled:
            abstract = str(rec.get("abstract", "") or "")
            article_text = str(rec.get("article", "") or "")
            match_key = normalize_text(abstract)[:200]
            pmid = qa_index.key_to_pmid.get(match_key)
            if pmid is None:
                # also match against provided id fields if a source has them
                for id_field in ("article_id", "pmid", "pubid", "id", "pubmed_id"):
                    if rec.get(id_field):
                        pmid = str(rec[id_field])
                        break
            if pmid:
                pmid_recovered += 1
                article_id = pmid
            else:
                article_id = stable_article_id(abstract or article_text or json.dumps(rec, sort_keys=True, default=str))
                missing_id += 1
            articles.append(
                Article(
                    article_id=article_id,
                    title=_clean_title(rec.get("title")),
                    pub_date=_clean_date(rec.get("pub_date") or rec.get("publication_date") or rec.get("date")),
                    abstract=abstract,
                    section_names=_section_names(rec.get("section_names")),
                    source_dataset=resolved,
                    source_id_raw=str(rec.get("article_id") or rec.get("id") or "") or None,
                    pmid=pmid,
                    metadata={"has_article_body": bool(article_text)},
                )
            )

        selected_pmids = {a.pmid for a in articles if a.pmid} | {a.article_id for a in articles}
        matching = _filter_matching_qa(qa_raw, qa_index, selected_pmids, pubmedqa_dataset)

        missing_metadata = {
            "title": sum(1 for a in articles if not a.title),
            "pub_date": sum(1 for a in articles if not a.pub_date),
            "pmid": sum(1 for a in articles if not a.pmid),
            "abstract": sum(1 for a in articles if not a.abstract.strip()),
        }
        audit = DatasetAudit(
            requested_scientific_dataset=dataset,
            resolved_scientific_dataset=resolved,
            scientific_fallback_used=fallback_used,
            scientific_subset=subset,
            total_source_records=total_source_records,
            selected_abstract_count=len(articles),
            matching_qa_record_count=len(matching),
            missing_article_identifiers=missing_id,
            missing_metadata=missing_metadata,
            usable_evaluation_records=len(matching),
            random_seed=seed,
            sample_size_requested=sample_size,
            pubmedqa_dataset=pubmedqa_dataset,
            pubmedqa_resolved=PUBMEDQA_ALIASES.get(pubmedqa_dataset, pubmedqa_dataset),
            pubmedqa_subset=pubmedqa_subset,
            pubmedqa_total_records=len(qa_raw),
            notes=[
                "scientific_papers[pubmed] provides no PubMed ID, title, or publication date; "
                "these are left null (never fabricated).",
                "PubMed IDs are recovered by normalized abstract-text matching against PubMedQA; "
                "otherwise a stable 'pubmed-<sha1[:16]>' id is assigned.",
                "Matching QA = PubMedQA records whose pubid is in the selected 5000 (recovered). "
                "Actual count reported; dataset not silently expanded.",
                "Documented source 'alexaapo/scientific_papers' is not resolvable on the Hub; "
                f"resolved to '{resolved}' (schema-identical mirror)." if fallback_used else "Resolved documented source.",
            ],
        )

        output_dir.mkdir(parents=True, exist_ok=True)
        _save_dataset_config(output_dir, dataset, subset, sample_size, seed, resolved, pubmedqa_dataset, pubmedqa_subset)
        _save_audit(output_dir, audit)
        # persist selected abstracts (reproducibility)
        with (output_dir / "selected_abstracts.jsonl").open("w", encoding="utf-8") as f:
            for a in articles:
                f.write(json.dumps(a.model_dump(), ensure_ascii=False) + "\n")
        with (output_dir / "matching_pubmedqa.jsonl").open("w", encoding="utf-8") as f:
            for q in matching:
                f.write(json.dumps(q.__dict__, ensure_ascii=False) + "\n")

        logger.info(
            "Dataset ready: %d abstracts, %d matching QA (matching=%d), pmid_recovered=%d",
            len(articles), len(matching), len(matching), pmid_recovered,
        )
        return articles, matching, audit


# ---------- helpers ----------

def _num_examples(stream, subset: str) -> int | None:
    try:
        info = stream.info
        if info and info.splits and subset in info.splits:
            return info.splits[subset].num_examples
        if info and info.splits and "train" in info.splits:
            return info.splits["train"].num_examples
    except Exception:  # noqa: BLE001
        return None
    return None


def _clean_title(v: object) -> str | None:
    s = str(v).strip() if v is not None else ""
    return s or None


def _clean_date(v: object) -> str | None:
    s = str(v).strip() if v is not None else ""
    return s or None


def _section_names(v: object) -> list[str]:
    if isinstance(v, list):
        return [str(x) for x in v]
    if isinstance(v, str):
        return [x for x in re.split(r"[\n;]", v) if x.strip()]
    return []


class _QAIndex:
    def __init__(self) -> None:
        self.key_to_pmid: dict[str, str] = {}


def _build_qa_index(qa_raw: list[dict], source: str) -> _QAIndex:
    idx = _QAIndex()
    for ex in qa_raw:
        pid = str(ex.get("pubid") or ex.get("question_id") or ex.get("id") or "").strip()
        if not pid:
            continue
        contexts = _parse_pubmedqa_context(ex.get("context"))
        norm = normalize_text(" ".join(contexts))[:200]
        if norm:
            idx.key_to_pmid.setdefault(norm, pid)
    return idx


def _filter_matching_qa(qa_raw: list[dict], idx: _QAIndex, selected_pmids: set[str], source: str) -> list[QARecord]:
    matching: list[QARecord] = []
    for ex in qa_raw:
        pid = str(ex.get("pubid") or ex.get("question_id") or ex.get("id") or "").strip()
        if not pid or pid not in selected_pmids:
            continue
        contexts = _parse_pubmedqa_context(ex.get("context"))
        matching.append(
            QARecord(
                question_id=pid + ":" + stable_article_id(str(ex.get("question", "")) + pid, prefix="q"),
                question=str(ex.get("question", "")),
                gold_article_id=pid,
                reference_answer=str(ex.get("long_answer", "") or ""),
                final_decision=(str(ex.get("final_decision")) if ex.get("final_decision") is not None else None),
                context_abstracts=contexts,
                source_dataset=source,
            )
        )
    return matching


def _save_dataset_config(output_dir: Path, dataset: str, subset: str, sample_size: int, seed: int,
                         resolved: str, pq_dataset: str, pq_subset: str) -> None:
    cfg = {
        "scientific_papers_dataset": dataset,
        "scientific_papers_subset": subset,
        "scientific_papers_resolved": resolved,
        "pubmedqa_dataset": pq_dataset,
        "pubmedqa_subset": pq_subset,
        "sample_size": sample_size,
        "random_seed": seed,
        "sampling": "reproducible streaming shuffle(seed) + take(sample_size)",
        "embedding_model": "sentence-transformers/all-MiniLM-L6-v2",
        "embedding_dimension": 384,
    }
    (output_dir / "dataset_config.json").write_text(json.dumps(cfg, indent=2), encoding="utf-8")


def _save_audit(output_dir: Path, audit: DatasetAudit) -> None:
    (output_dir / "dataset_audit.json").write_text(json.dumps(audit.to_dict(), indent=2), encoding="utf-8")


def get_dataset_service() -> DatasetService:
    return DatasetService()
