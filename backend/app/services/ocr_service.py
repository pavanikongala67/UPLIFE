
from pathlib import Path

import fitz
import pytesseract
from PIL import Image


# Tesseract installation path on Windows
pytesseract.pytesseract.tesseract_cmd = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)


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
        raise FileNotFoundError(f"Document not found: {file_path}")

    extension = path.suffix.lower()

    if extension == ".pdf":
        return extract_text_from_pdf(str(path))

    if extension in [".jpg", ".jpeg", ".png", ".webp"]:
        return extract_text_from_image(str(path))

    raise ValueError("Unsupported document format")
