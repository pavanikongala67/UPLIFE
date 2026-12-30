
import re
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from ..security import current_user
from ..services.ocr_service import extract_document_text
from ..services.summary_service import extract_medicine_details


router = APIRouter(
    prefix="/api/medicine-verification",
    tags=["Medicine Verification"]
)

UPLOAD_DIR = (
    Path(__file__).resolve().parents[2]
    / "uploads"
    / "medicine_verification"
)

ALLOWED_TYPES = {
    ".pdf": "application/pdf",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}

MAX_FILE_SIZE = 10 * 1024 * 1024
MAX_MEDICINE_IMAGES = 10


def validate_signature(extension: str, content: bytes):
    """Check the actual uploaded file format."""

    if extension == ".pdf":
        valid = content.startswith(b"%PDF-")
    elif extension in [".jpg", ".jpeg"]:
        valid = content.startswith(b"\xff\xd8\xff")
    elif extension == ".png":
        valid = content.startswith(b"\x89PNG\r\n\x1a\n")
    elif extension == ".webp":
        valid = (
            len(content) >= 12
            and content[:4] == b"RIFF"
            and content[8:12] == b"WEBP"
        )
    else:
        valid = False

    if not valid:
        raise HTTPException(
            status_code=400,
            detail="File content does not match its extension."
        )


def normalize_name(value: str) -> str:
    """Normalize text for cautious name comparison."""

    return re.sub(r"[^a-z0-9]", "", value.lower())


def extract_manufacturer(text: str):
    """Extract a manufacturer line when clearly labelled."""

    for line in text.splitlines():
        if re.search(
            r"\b(mfg\.?\s*by|manufactured\s*by|manufacturer)\b",
            line,
            re.IGNORECASE
        ):
            return line.strip()

    return None


def extract_packet_candidates(
    text: str,
    prescribed_medicines: list
) -> list:
    """Match prescription medicine names and strengths across OCR lines."""

    results = []
    normalized_text = normalize_name(text)

    for medicine in prescribed_medicines:
        name = medicine["possible_medicine_name"]
        strength = medicine["strength"]

        normalized_medicine = normalize_name(name)
        normalized_strength = normalize_name(strength)

        name_found = normalized_medicine in normalized_text
        strength_found = normalized_strength in normalized_text

        if name_found and strength_found:
            results.append({
                "possible_product_name": name,
                "strength": strength,
                "original_text": text,
                "manufacturer": extract_manufacturer(text),
                "verification_required": True,
            })

    return results


async def read_and_extract(
    file: UploadFile,
    user_dir: Path,
    saved_paths: list
):
    """Validate a file, temporarily save it and run OCR."""

    original_name = Path(file.filename or "").name

    if not original_name:
        raise HTTPException(
            status_code=400,
            detail="Invalid filename."
        )

    extension = Path(original_name).suffix.lower()

    if extension not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format: {original_name}"
        )

    if file.content_type != ALLOWED_TYPES[extension]:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid content type: {original_name}"
        )

    content = await file.read(MAX_FILE_SIZE + 1)

    if not content:
        raise HTTPException(
            status_code=400,
            detail=f"Empty file: {original_name}"
        )

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds 10 MB: {original_name}"
        )

    validate_signature(extension, content)

    stored_name = f"{uuid.uuid4().hex}{extension}"
    file_path = user_dir / stored_name

    file_path.write_bytes(content)
    saved_paths.append(file_path)

    extracted_text = extract_document_text(str(file_path))

    return {
        "filename": original_name,
        "extracted_text": extracted_text,
    }


@router.post("/compare")
async def compare_medicines(
    prescription_file: UploadFile = File(...),
    medicine_images: list[UploadFile] = File(...),
    user=Depends(current_user),
):
    """
    Upload one prescription and multiple medicine packet images.
    Compare OCR-extracted medicine names and strengths.
    """

    if not medicine_images:
        raise HTTPException(
            status_code=400,
            detail="Upload at least one medicine packet image."
        )

    if len(medicine_images) > MAX_MEDICINE_IMAGES:
        raise HTTPException(
            status_code=400,
            detail=f"Upload at most {MAX_MEDICINE_IMAGES} medicine images."
        )

    user_dir = UPLOAD_DIR / f"user_{user.id}"
    user_dir.mkdir(parents=True, exist_ok=True)

    saved_paths = []

    try:
        prescription_result = await read_and_extract(
            prescription_file,
            user_dir,
            saved_paths
        )

        prescription_text = prescription_result["extracted_text"]

        prescribed_medicines = extract_medicine_details(
            prescription_text
        )

        if not prescribed_medicines:
            raise HTTPException(
                status_code=422,
                detail=(
                    "No possible medicine entries could be extracted "
                    "from the prescription. Check the image and try again."
                )
            )

        packet_results = []

        for image_file in medicine_images:
            packet_result = await read_and_extract(
                image_file,
                user_dir,
                saved_paths
            )

            packet_text = packet_result["extracted_text"]

            packet_results.append({
                "filename": packet_result["filename"],
                "extracted_text": packet_text,
                "possible_medicines": extract_packet_candidates(
    packet_text,
    prescribed_medicines
),
            })

        purchased_candidates = []

        for packet in packet_results:
            for candidate in packet["possible_medicines"]:
                purchased_candidates.append(candidate)

        comparison = []

        for prescribed in prescribed_medicines:
            prescribed_name = normalize_name(
                prescribed["possible_medicine_name"]
            )
            prescribed_strength = normalize_name(
                prescribed["strength"]
            )

            exact_match = None
            possible_alternatives = []

            for purchased in purchased_candidates:
                purchased_name = normalize_name(
                    purchased["possible_product_name"]
                )
                purchased_strength = normalize_name(
                    purchased["strength"]
                )

                if (
                    prescribed_name == purchased_name
                    and prescribed_strength == purchased_strength
                ):
                    exact_match = purchased
                    break

                

            if exact_match:
                status = "possible_name_and_strength_match"
                message = (
                    "The extracted name and strength appear to match. "
                    "Verify the packet against the prescription."
                )
            elif possible_alternatives:
                status = "possible_alternative_requires_review"
                message = (
                    "A different product with the same extracted strength "
                    "was found. Its active ingredients and suitability "
                    "must be checked by a pharmacist or prescriber."
                )
            else:
                status = "not_found"
                message = (
                    "No matching product was identified in the uploaded "
                    "packet images. Check the images and medicine supply."
                )

            comparison.append({
                "prescribed_medicine": prescribed,
                "status": status,
                "matched_packet": exact_match,
                "possible_alternatives": possible_alternatives,
                "message": message,
                "verification_required": True,
            })

        missing_count = sum(
            1 for item in comparison
            if item["status"] == "not_found"
        )

        alternative_count = sum(
            1 for item in comparison
            if item["status"] == "possible_alternative_requires_review"
        )

        return {
            "message": "Medicine verification analysis completed.",
            "prescription_filename": prescription_result["filename"],
            "prescription_extracted_text": prescription_text,
            "prescribed_medicine_count": len(prescribed_medicines),
            "uploaded_packet_count": len(packet_results),
            "packet_results": packet_results,
            "comparison": comparison,
            "missing_medicine_count": missing_count,
            "possible_alternative_count": alternative_count,
            "medical_notice": (
                "This is an OCR-based preliminary comparison. "
                "It does not confirm medicine identity, active ingredients, "
                "manufacturer authenticity or therapeutic equivalence. "
                "Do not substitute a medicine based only on this result. "
                "A pharmacist or prescriber must verify every substitution."
            ),
        }

    except HTTPException:
        raise

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Medicine verification failed: {str(error)}"
        )

    finally:
        for path in saved_paths:
            if path.exists():
                path.unlink()

        await prescription_file.close()

        for image_file in medicine_images:
            await image_file.close()
