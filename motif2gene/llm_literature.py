#!/usr/bin/env python3
"""
Optional LLM-assisted literature analysis for Motif2Gene.

Supports multiple API styles:
- Auto fallback: Groq first, then OpenRouter
- Explicit Groq or OpenRouter
- Custom OpenAI-compatible API
- Custom generic endpoint (JSON with "text" or OpenAI-style "choices")

Environment variables (optional):
- GROQ_API_KEY / OPENROUTER_API_KEY
- M2G_GROQ_MODEL / M2G_OPENROUTER_MODEL
- M2G_LLM_ENDPOINT / M2G_LLM_MODEL / M2G_LLM_API_KEY
"""

from __future__ import annotations

import json
import os
import re
from typing import Optional, Tuple

import pandas as pd
import requests


def _load_summary_json(run_path: str) -> Optional[dict]:
    p = os.path.join(run_path, "run_summary.json")
    if not os.path.isfile(p):
        return None
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)


def _load_results_csv(run_path: str, csv_name: str = "TF_Closest_Genes_Report.csv") -> Optional[pd.DataFrame]:
    p = os.path.join(run_path, csv_name)
    if not os.path.isfile(p):
        return None
    df = pd.read_csv(p)
    return df if not df.empty else None


def _build_prompt(run_name: str, summary: Optional[dict], df: Optional[pd.DataFrame]) -> str:
    """Construct a compact prompt for downstream LLMs."""
    lines = []
    lines.append(
        "You are an expert molecular biologist and bioinformatics researcher. "
        "Given transcription-factor-to-gene associations from a Motif2Gene analysis, "
        "write a concise literature-backed interpretation of the results."
    )
    lines.append("")
    lines.append(f"Analysis name: {run_name}")

    if summary:
        lines.append("")
        lines.append("High-level summary statistics:")
        for k in [
            "total_input_regions",
            "aligned_regions",
            "alignment_pct",
            "regions_with_overlap",
            "gene_overlap_pct",
            "motifs_discovered",
            "tf_matches",
        ]:
            if k in summary and summary[k] is not None:
                lines.append(f"- {k}: {summary[k]}")
        if summary.get("top_genes"):
            lines.append(f"- top_genes: {', '.join(summary['top_genes'])}")

    if df is not None:
        # Limit to top 20 rows to keep the prompt manageable.
        lines.append("")
        if "Region_Count" in df.columns:
            lines.append("Top TF–gene associations by Region_Count (CSV snippet):")
            head = df.sort_values("Region_Count", ascending=False).head(20)
        elif "Hit_Count" in df.columns:
            lines.append("Top associations by Hit_Count (CSV snippet):")
            head = df.sort_values("Hit_Count", ascending=False).head(20)
        else:
            lines.append("Top associations (first 20 rows of CSV snippet):")
            head = df.head(20)
        lines.append(head.to_csv(index=False))

    lines.append("")
    lines.append(
        "TASK:\n"
        "1. Summarise which TFs and genes appear most important and why.\n"
        "2. Using your knowledge of the literature, describe known biological roles, "
        "pathways, or phenotypes connected to these TF–gene pairs.\n"
        "3. Call out interesting or surprising associations and possible hypotheses.\n"
        "4. Suggest 2–4 concrete follow-up experiments (e.g. ChIP-seq, reporter assays).\n"
        "5. Keep the tone suitable for a lab report: factual, concise, and well-structured.\n"
        "6. Format the answer as markdown with headings and bullet points.\n"
        "7. EVERY biological claim must include at least one inline numbered citation marker "
        "(e.g., [1], [2]) in the MAIN BODY text, immediately after the claim sentence.\n"
        "8. End with a '## References' section listing each citation in numbered format with "
        "as much metadata as available (authors/year/title/journal and PMID or DOI or URL).\n"
        "9. If evidence is uncertain, explicitly say so and still cite the closest supporting source."
    )
    return "\n".join(lines)


def _has_citations(text: str) -> bool:
    """Check inline citations in body (not only in references)."""
    if not text:
        return False
    body, refs_block = _split_body_and_references(text)
    inline = re.search(r"\[\d+\]", body) is not None
    refs = bool(refs_block.strip())
    return inline and refs


def _split_body_and_references(text: str) -> Tuple[str, str]:
    """Split markdown into body and references block."""
    if not text:
        return "", ""
    m = re.search(r"(?ims)^##\s*references\b(.*?)(?:\n##\s+|\Z)", text)
    if not m:
        return text, ""
    refs_start = m.start()
    refs_block = m.group(1) or ""
    return text[:refs_start], refs_block


def _extract_inline_citation_ids(text: str) -> set[int]:
    """Extract [n] citations from body only (exclude references section)."""
    body, _ = _split_body_and_references(text)
    return {int(x) for x in re.findall(r"\[(\d+)\]", body)}


def _extract_reference_block(text: str) -> str:
    _, refs = _split_body_and_references(text)
    return refs.strip()


def _parse_references(text: str) -> dict[int, str]:
    """
    Parse numbered references from a markdown references block.
    Supports: [1] ..., 1. ..., 1) ...
    """
    block = _extract_reference_block(text)
    if not block:
        return {}
    refs = {}
    for line in block.splitlines():
        line = line.strip()
        if not line:
            continue
        m = re.match(r"^(?:\[(\d+)\]|(\d+)[\.\)])\s*(.+)$", line)
        if m:
            idx = int(m.group(1) or m.group(2))
            refs[idx] = m.group(3).strip()
    return refs


def _extract_doi(ref_line: str) -> Optional[str]:
    m = re.search(r"\b(10\.\d{4,9}/[-._;()/:A-Za-z0-9]+)\b", ref_line)
    return m.group(1).rstrip(".,;") if m else None


def _extract_pmid(ref_line: str) -> Optional[str]:
    m = re.search(r"\bPMID[:\s]*([0-9]{5,9})\b", ref_line, flags=re.IGNORECASE)
    return m.group(1) if m else None


def _extract_url(ref_line: str) -> Optional[str]:
    m = re.search(r"(https?://[^\s\)\]]+)", ref_line)
    return m.group(1).rstrip(".,;") if m else None


def _verify_url_exists(url: str, timeout: int = 8) -> Tuple[bool, str]:
    try:
        r = requests.head(url, allow_redirects=True, timeout=timeout)
        if r.status_code < 400:
            return True, f"HTTP {r.status_code}"
        # Some sites reject HEAD.
        r = requests.get(url, allow_redirects=True, timeout=timeout)
        return (r.status_code < 400), f"HTTP {r.status_code}"
    except Exception as exc:
        return False, str(exc)


def _verify_doi_exists(doi: str, timeout: int = 8) -> Tuple[bool, str]:
    return _verify_url_exists(f"https://doi.org/{doi}", timeout=timeout)


def _verify_pmid_exists(pmid: str, timeout: int = 8) -> Tuple[bool, str]:
    # NCBI E-utilities endpoint; valid PMIDs return JSON with the UID.
    url = (
        "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"
        f"?db=pubmed&id={pmid}&retmode=json"
    )
    ok, msg = _verify_url_exists(url, timeout=timeout)
    if not ok:
        return False, msg
    try:
        data = requests.get(url, timeout=timeout).json()
        uids = data.get("result", {}).get("uids", [])
        return (str(pmid) in [str(u) for u in uids]), "PMID lookup"
    except Exception as exc:
        return False, str(exc)


def _run_citation_guardrail(text: str) -> Tuple[bool, str]:
    """
    Verify citation integrity and source resolvability.
    Returns (is_valid, markdown_report).
    """
    cited = _extract_inline_citation_ids(text)
    refs = _parse_references(text)

    report = []
    report.append("## Citation Verification")
    if not cited:
        report.append("- No inline citation markers detected.")
        return False, "\n".join(report)
    if not refs:
        report.append("- No parseable numbered references found.")
        return False, "\n".join(report)

    missing_ref_entries = sorted([i for i in cited if i not in refs])
    if missing_ref_entries:
        report.append(
            "- Missing reference entries for inline citations: "
            + ", ".join(f"[{i}]" for i in missing_ref_entries)
        )

    unresolved = []
    checked = 0
    for idx in sorted(cited):
        ref_line = refs.get(idx, "")
        if not ref_line:
            unresolved.append((idx, "missing_reference_entry"))
            continue
        checked += 1
        doi = _extract_doi(ref_line)
        pmid = _extract_pmid(ref_line)
        url = _extract_url(ref_line)

        ok = False
        detail = "no DOI/PMID/URL found"
        if doi:
            ok, detail = _verify_doi_exists(doi)
        elif pmid:
            ok, detail = _verify_pmid_exists(pmid)
        elif url:
            ok, detail = _verify_url_exists(url)

        if not ok:
            unresolved.append((idx, detail))

    report.append(f"- Inline citations detected: {len(cited)}")
    report.append(f"- Referenced entries parsed: {len(refs)}")
    report.append(f"- Citations checked: {checked}")
    if unresolved:
        report.append("- Unverified citations:")
        for idx, reason in unresolved:
            report.append(f"  - [{idx}]: {reason}")
    else:
        report.append("- All checked citations resolved successfully.")

    is_valid = (not missing_ref_entries) and (not unresolved)
    return is_valid, "\n".join(report)


def _save_citation_verification(run_path: str, report_md: str) -> str:
    """Persist citation verification report in the run folder."""
    p = os.path.join(run_path, "citation_verification.md")
    with open(p, "w", encoding="utf-8") as f:
        f.write(report_md)
    return p

def _extract_text_from_response(resp_json: dict) -> str:
    """Try a few common response formats to extract the generated text."""
    if isinstance(resp_json, dict):
        if "text" in resp_json and isinstance(resp_json["text"], str):
            return resp_json["text"]
        # Some servers use an OpenAI-style shape.
        choices = resp_json.get("choices")
        if isinstance(choices, list) and choices:
            choice = choices[0]
            if isinstance(choice, dict):
                if "text" in choice:
                    return str(choice["text"])
                msg = choice.get("message") or {}
                if isinstance(msg, dict) and "content" in msg:
                    content = msg["content"]
                    if isinstance(content, str):
                        return content
                    if isinstance(content, list):
                        parts = []
                        for item in content:
                            if isinstance(item, dict) and item.get("type") == "text":
                                parts.append(str(item.get("text", "")))
                        if parts:
                            return "\n".join(parts)
                    return str(content)
    raise ValueError("LLM response JSON did not contain a 'text' field or choices[0].text/content")


def _call_generic_endpoint(
    endpoint: str,
    prompt: str,
    *,
    api_key: Optional[str] = None,
    model: Optional[str] = None,
    max_tokens: int = 2048,
    temperature: float = 0.2,
    timeout: int = 60,
) -> str:
    """Call a generic endpoint expecting {"prompt": "..."} style payload."""
    if not endpoint:
        raise ValueError("LLM endpoint URL is required.")

    payload = {
        "prompt": prompt,
        "max_tokens": max_tokens,
        "temperature": temperature,
    }
    if model:
        payload["model"] = model

    headers = {}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    resp = requests.post(endpoint, json=payload, headers=headers, timeout=timeout)
    if resp.status_code != 200:
        raise RuntimeError(f"LLM endpoint returned {resp.status_code}: {resp.text[:200]}")

    try:
        data = resp.json()
    except Exception as exc:  # pragma: no cover - defensive
        raise RuntimeError(f"Failed to parse LLM JSON response: {exc}") from exc

    return _extract_text_from_response(data)


def _call_openai_compatible(
    base_url: str,
    prompt: str,
    *,
    api_key: str,
    model: str,
    max_tokens: int = 2048,
    temperature: float = 0.2,
    timeout: int = 60,
    extra_headers: Optional[dict] = None,
) -> str:
    """Call OpenAI-compatible /chat/completions endpoint."""
    if not base_url:
        raise ValueError("Base URL is required for OpenAI-compatible provider.")
    if not api_key:
        raise ValueError("API key is required for OpenAI-compatible provider.")
    if not model:
        raise ValueError("Model is required for OpenAI-compatible provider.")

    url = base_url.rstrip("/") + "/chat/completions"
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    if extra_headers:
        headers.update(extra_headers)

    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    resp = requests.post(url, json=payload, headers=headers, timeout=timeout)
    if resp.status_code != 200:
        raise RuntimeError(f"LLM endpoint returned {resp.status_code}: {resp.text[:400]}")
    try:
        data = resp.json()
    except Exception as exc:  # pragma: no cover - defensive
        raise RuntimeError(f"Failed to parse LLM JSON response: {exc}") from exc
    return _extract_text_from_response(data)


def call_llm(
    prompt: str,
    *,
    provider: str = "auto",
    endpoint: Optional[str] = None,
    model: Optional[str] = None,
    api_key: Optional[str] = None,
    max_tokens: int = 2048,
    temperature: float = 0.2,
    timeout: int = 60,
) -> str:
    """
    Call selected provider.

    provider:
    - auto: Groq first, OpenRouter fallback
    - groq
    - openrouter
    - openai_compatible
    - generic
    """
    provider = (provider or "auto").strip().lower()

    # Explicit provider paths
    if provider == "generic":
        ep = endpoint or os.environ.get("M2G_LLM_ENDPOINT", "")
        return _call_generic_endpoint(
            ep,
            prompt,
            api_key=api_key or os.environ.get("M2G_LLM_API_KEY", ""),
            model=model or os.environ.get("M2G_LLM_MODEL", ""),
            max_tokens=max_tokens,
            temperature=temperature,
            timeout=timeout,
        )

    if provider == "openai_compatible":
        base_url = endpoint or os.environ.get("M2G_LLM_ENDPOINT", "")
        return _call_openai_compatible(
            base_url,
            prompt,
            api_key=api_key or os.environ.get("M2G_LLM_API_KEY", ""),
            model=model or os.environ.get("M2G_LLM_MODEL", ""),
            max_tokens=max_tokens,
            temperature=temperature,
            timeout=timeout,
        )

    if provider == "groq":
        return _call_openai_compatible(
            "https://api.groq.com/openai/v1",
            prompt,
            api_key=api_key or os.environ.get("GROQ_API_KEY", ""),
            model=model or os.environ.get("M2G_GROQ_MODEL", "llama-3.1-8b-instant"),
            max_tokens=max_tokens,
            temperature=temperature,
            timeout=timeout,
        )

    if provider == "openrouter":
        return _call_openai_compatible(
            "https://openrouter.ai/api/v1",
            prompt,
            api_key=api_key or os.environ.get("OPENROUTER_API_KEY", ""),
            model=model or os.environ.get("M2G_OPENROUTER_MODEL", "meta-llama/llama-3.1-8b-instruct:free"),
            max_tokens=max_tokens,
            temperature=temperature,
            timeout=timeout,
            extra_headers={
                "HTTP-Referer": os.environ.get("M2G_OPENROUTER_REFERER", "http://localhost"),
                "X-Title": "Motif2Gene",
            },
        )

    if provider != "auto":
        raise ValueError(f"Unsupported provider: {provider}")

    # Auto path: Groq first, then OpenRouter fallback.
    errs = []
    try:
        return _call_openai_compatible(
            "https://api.groq.com/openai/v1",
            prompt,
            api_key=api_key or os.environ.get("GROQ_API_KEY", ""),
            model=model or os.environ.get("M2G_GROQ_MODEL", "llama-3.1-8b-instant"),
            max_tokens=max_tokens,
            temperature=temperature,
            timeout=timeout,
        )
    except Exception as exc:
        errs.append(f"Groq failed: {exc}")

    try:
        return _call_openai_compatible(
            "https://openrouter.ai/api/v1",
            prompt,
            api_key=api_key or os.environ.get("OPENROUTER_API_KEY", ""),
            model=model or os.environ.get("M2G_OPENROUTER_MODEL", "meta-llama/llama-3.1-8b-instruct:free"),
            max_tokens=max_tokens,
            temperature=temperature,
            timeout=timeout,
            extra_headers={
                "HTTP-Referer": os.environ.get("M2G_OPENROUTER_REFERER", "http://localhost"),
                "X-Title": "Motif2Gene",
            },
        )
    except Exception as exc:
        errs.append(f"OpenRouter failed: {exc}")

    raise RuntimeError("Auto provider fallback failed. " + " | ".join(errs))


def generate_literature_report(
    run_path: str,
    endpoint: Optional[str] = None,
    *,
    run_name: str,
    provider: str = "auto",
    api_key: Optional[str] = None,
    model: Optional[str] = None,
    max_tokens: int = 2048,
    temperature: float = 0.2,
) -> Tuple[str, str]:
    """
    Build a prompt from Motif2Gene outputs, call the LLM, and save markdown.

    Returns (markdown_text, path_to_literature_report_md).
    """
    summary = _load_summary_json(run_path)
    df = _load_results_csv(run_path, "TF_Closest_Genes_Report.csv")
    prompt = _build_prompt(run_name, summary, df)
    text = call_llm(
        prompt,
        provider=provider,
        endpoint=endpoint,
        model=model,
        api_key=api_key,
        max_tokens=max_tokens,
        temperature=temperature,
    )

    # Retry once with stricter wording if citations are missing.
    if not _has_citations(text):
        strict_prompt = (
            prompt
            + "\n\nIMPORTANT RETRY INSTRUCTION:\n"
            + "Your previous answer lacked proper citations. Regenerate the full report and "
            + "include inline [n] citations for claims plus a final '## References' section."
        )
        text_retry = call_llm(
            strict_prompt,
            provider=provider,
            endpoint=endpoint,
            model=model,
            api_key=api_key,
            max_tokens=max_tokens,
            temperature=temperature,
        )
        if _has_citations(text_retry):
            text = text_retry
        else:
            text = (
                text_retry
                + "\n\n---\n\n"
                + "## Citation Quality Warning\n"
                + "This LLM output does not contain properly formatted inline citations "
                + "and/or a references section. Treat claims as unverified."
            )

    # Verify citations exist and are resolvable.
    verify_enabled = os.environ.get("M2G_VERIFY_CITATIONS", "true").strip().lower() != "false"
    hard_fail = os.environ.get("M2G_CITATION_HARD_FAIL", "true").strip().lower() != "false"
    verify_report_final = ""
    if verify_enabled:
        valid, verify_report = _run_citation_guardrail(text)
        if not valid:
            # One correction retry with explicit repair instructions.
            repair_prompt = (
                prompt
                + "\n\nCITATION REPAIR REQUIRED:\n"
                + "Your references must be verifiable. Ensure every inline citation [n] has a matching "
                + "numbered reference entry and each entry includes DOI, PMID, or URL.\n\n"
                + "Current verification report:\n"
                + verify_report
            )
            repaired = call_llm(
                repair_prompt,
                provider=provider,
                endpoint=endpoint,
                model=model,
                api_key=api_key,
                max_tokens=max_tokens,
                temperature=temperature,
            )
            text = repaired
            valid2, verify_report2 = _run_citation_guardrail(text)
            verify_report_final = verify_report2
            if valid2:
                pass
            else:
                if hard_fail:
                    _save_citation_verification(run_path, verify_report2)
                    raise RuntimeError(
                        "Citation verification failed after repair attempt.\n\n"
                        + verify_report2
                    )
                verify_report_final = (
                    verify_report2
                    + "\n\n> Citation guardrail warning: one or more citations could not be verified."
                )
        else:
            verify_report_final = verify_report

    if verify_enabled and verify_report_final:
        _save_citation_verification(run_path, verify_report_final)

    out_path = os.path.join(run_path, "literature_report.md")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(text)
    return text, out_path


def generate_literature_report_for_csv(
    run_path: str,
    *,
    run_name: str,
    csv_name: str,
    out_name: str,
    endpoint: Optional[str] = None,
    provider: str = "auto",
    api_key: Optional[str] = None,
    model: Optional[str] = None,
    max_tokens: int = 2048,
    temperature: float = 0.2,
    verify_citations: bool = True,
    hard_fail: bool = True,
) -> Tuple[str, str]:
    """
    Generate literature report using a specified CSV file in the run directory.
    """
    summary = _load_summary_json(run_path)
    df = _load_results_csv(run_path, csv_name)
    prompt = _build_prompt(run_name, summary, df)
    text = call_llm(
        prompt,
        provider=provider,
        endpoint=endpoint,
        model=model,
        api_key=api_key,
        max_tokens=max_tokens,
        temperature=temperature,
    )
    # Keep parity with main literature path when requested.
    if verify_citations and not _has_citations(text):
        strict_prompt = (
            prompt
            + "\n\nIMPORTANT RETRY INSTRUCTION:\n"
            + "Your previous answer lacked proper citations. Regenerate the full report and "
            + "include inline [n] citations for claims plus a final '## References' section."
        )
        text_retry = call_llm(
            strict_prompt,
            provider=provider,
            endpoint=endpoint,
            model=model,
            api_key=api_key,
            max_tokens=max_tokens,
            temperature=temperature,
        )
        if _has_citations(text_retry):
            text = text_retry
        elif hard_fail:
            raise RuntimeError("Citation guardrail failed: missing inline citations/references.")

    if verify_citations:
        valid, verify_report = _run_citation_guardrail(text)
        verify_name = out_name.replace(".md", "_citation_verification.md")
        verify_path = os.path.join(run_path, verify_name)
        with open(verify_path, "w", encoding="utf-8") as f:
            f.write(verify_report)
        if (not valid) and hard_fail:
            raise RuntimeError(
                f"Citation verification failed for {out_name}. See {verify_name}."
            )

    out_path = os.path.join(run_path, out_name)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(text)
    return text, out_path


def load_existing_literature_report(run_path: str) -> Optional[str]:
    """Return existing literature_report.md text if present, else None."""
    p = os.path.join(run_path, "literature_report.md")
    if not os.path.isfile(p):
        return None
    with open(p, "r", encoding="utf-8") as f:
        return f.read()


def load_citation_verification(run_path: str) -> Optional[str]:
    """Return citation_verification.md text if present, else None."""
    p = os.path.join(run_path, "citation_verification.md")
    if not os.path.isfile(p):
        return None
    with open(p, "r", encoding="utf-8") as f:
        return f.read()

