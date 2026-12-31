from pathlib import Path
import os
import shutil

import pymupdf as fitz
import pytesseract
from PIL import Image


# Detect the Tesseract executable automatically.
# Supports both Windows and Linux (Render).
tesseract_path = (
    os.getenv("TESSERACT_CMD")
    or shutil.which("tesseract")
)

if not tesseract_path:
    windows_path = Path(
        r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    )

    if windows_path.exists():
        tesseract_path = str(windows_path)

if tesseract_path:
    pytesseract.pytesseract.tesseract_cmd = tesseract_path


def extract_text_from_image(file_path: str) -> str:
    """
    Extract text from prescription or medical report images.
    """
    image = Image.open(file_path)
    image = image.convert("RGB")

    extracted_text = pytesseract.image_to_string(
        image,
        lang="eng"
    )

    return extracted_text.strip()


def extract_text_from_pdf(file_path: str) -> str:
    """
    Extract text from PDF documents.
    Uses OCR when a PDF page has no selectable text.
    """
    extracted_pages = []

    with fitz.open(file_path) as pdf:
        for page in pdf:
            text = page.get_text().strip()

            if not text:
                pix = page.get_pixmap(dpi=200)

                image = Image.frombytes(
                    "RGB",
                    [pix.width, pix.height],
                    pix.samples
                )

                text = pytesseract.image_to_string(
                    image,
                    lang="eng"
                ).strip()

            if text:
                extracted_pages.append(text)

    return "\n\n".join(extracted_pages)


def extract_document_text(file_path: str) -> str:
    """
    Automatically identify PDF or image and extract its text.
    """
    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(
            f"Document not found: {file_path}"
        )

    extension = path.suffix.lower()

    if extension == ".pdf":
        return extract_text_from_pdf(str(path))

    if extension in [".jpg", ".jpeg", ".png", ".webp"]:
        return extract_text_from_image(str(path))

    raise ValueError("Unsupported document format")