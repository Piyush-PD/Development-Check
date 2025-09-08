import os
from typing import Optional
import contextlib
import sys


def extract_pdf_text(file_path: str, max_chars: int = 10000) -> Optional[str]:
    """
    Extract text from a PDF using Unstructured. Returns a clipped string to avoid
    overly long prompts. If extraction fails, returns None.
    """
    try:
        from unstructured.partition.pdf import partition_pdf
    except Exception:
        # Unstructured not installed or no PDF support
        return None

    if not file_path or not os.path.exists(file_path):
        return None

    try:
        # Suppress noisy PDF parser warnings by redirecting stderr
        with open(os.devnull, 'w') as devnull, contextlib.redirect_stderr(devnull):
            try:
                # Prefer a faster strategy and explicit language to reduce warnings
                elements = partition_pdf(
                    filename=file_path,
                    strategy="fast",  # fall back below if unsupported
                    languages=["eng"],  # OCR language hint
                )
            except TypeError:
                # Older versions may not support these kwargs
                elements = partition_pdf(filename=file_path)
        text = "\n".join(el.text for el in elements if getattr(el, "text", None))
        if not text:
            return None
        # Clip to max_chars to keep prompts manageable
        return text[:max_chars]
    except Exception:
        return None
