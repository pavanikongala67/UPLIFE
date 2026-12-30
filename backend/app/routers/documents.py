
import json
import uuid
from pathlib import Path

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    UploadFile,
)
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Document
from ..security import current_user
from ..services.ocr_service import extract_document_text
from ..services.summary_service import (
    summarize_document,
    summarize_all_documents,
)


router = APIRouter(
    prefix="/api/documents",
    tags=["Document Analysis"]
)

UPLOAD_DIR = (
    Path(__file__).resolve().parents[2]
    / "uploads"
    / "documents"
)

ALLOWED_TYPES = {
    ".pdf": "application/pdf",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}

MAX_FILE_SIZE = 10 * 1024 * 1024
MAX_FILES = 10


def validate_file_signature(extension: str, content: bytes, filename: str):
    """Validate the actual file signature before processing."""

    valid = True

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

    if not valid:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid {extension.upper()} file: {filename}"
        )


@router.post("/upload")
async def upload_documents(
    document_type: str = Form(...),
    files: list[UploadFile] = File(...),
    user=Depends(current_user),
    db: Session = Depends(get_db),
):
    if document_type not in ["prescription", "medical_report"]:
        raise HTTPException(
            status_code=400,
            detail="Document type must be prescription or medical_report"
        )

    if not files or len(files) > MAX_FILES:
        raise HTTPException(
            status_code=400,
            detail=f"Upload between 1 and {MAX_FILES} files"
        )

    user_dir = UPLOAD_DIR / f"user_{user.id}"
    user_dir.mkdir(parents=True, exist_ok=True)

    uploaded_documents = []
    saved_paths = []

    try:
        for file in files:

            original_name = Path(file.filename or "").name

            if not original_name:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid filename"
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
                    detail=f"Invalid file content type: {original_name}"
                )

            content = await file.read(MAX_FILE_SIZE + 1)

            if not content:
                raise HTTPException(
                    status_code=400,
                    detail=f"File is empty: {original_name}"
                )

            if len(content) > MAX_FILE_SIZE:
                raise HTTPException(
                    status_code=413,
                    detail=f"File exceeds 10 MB: {original_name}"
                )

            # Validate the actual file signature.
            validate_file_signature(
                extension,
                content,
                original_name
            )

            # Save using a unique server-generated filename.
            stored_name = f"{uuid.uuid4().hex}{extension}"
            file_path = user_dir / stored_name

            file_path.write_bytes(content)
            saved_paths.append(file_path)

            # Extract text using OCR.
            extracted_text = extract_document_text(
                str(file_path)
            )

            # Generate individual document summary.
            summary_data = summarize_document(
                document_type,
                extracted_text
            )

            document = Document(
                user_id=user.id,
                document_type=document_type,
                original_filename=original_name,
                stored_filename=stored_name,
                file_path=str(file_path),
                mime_type=ALLOWED_TYPES[extension],
                file_size=len(content),
                extracted_text=extracted_text,
                summary=json.dumps(summary_data),
            )

            db.add(document)
            uploaded_documents.append(document)

        db.commit()

        for document in uploaded_documents:
            db.refresh(document)

        return {
            "message": "Documents uploaded and analyzed successfully",
            "total_uploaded": len(uploaded_documents),
            "documents": [
                {
                    "id": document.id,
                    "document_type": document.document_type,
                    "filename": document.original_filename,
                    "file_size": document.file_size,
                    "extracted_text": document.extracted_text,
                    "summary": (
                        json.loads(document.summary)
                        if document.summary else None
                    ),
                    "created_at": document.created_at,
                }
                for document in uploaded_documents
            ],
        }

    except Exception:
        db.rollback()

        # Remove files saved during a failed upload.
        for path in saved_paths:
            if path.exists():
                path.unlink()

        raise

    finally:
        for file in files:
            await file.close()


@router.get("/combined-summary")
def get_combined_summary(
    user=Depends(current_user),
    db: Session = Depends(get_db),
):
    documents = (
        db.query(Document)
        .filter(Document.user_id == user.id)
        .order_by(Document.created_at.desc())
        .all()
    )

    if not documents:
        raise HTTPException(
            status_code=404,
            detail="No documents found. Please upload documents first."
        )

    return summarize_all_documents(documents)


@router.get("/history")
def get_document_history(
    document_type: str | None = None,
    user=Depends(current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Document).filter(
        Document.user_id == user.id
    )

    if document_type:
        if document_type not in ["prescription", "medical_report"]:
            raise HTTPException(
                status_code=400,
                detail="Invalid document type"
            )

        query = query.filter(
            Document.document_type == document_type
        )

    documents = (
        query.order_by(Document.created_at.desc()).all()
    )

    return {
        "total_documents": len(documents),
        "documents": [
            {
                "id": document.id,
                "document_type": document.document_type,
                "filename": document.original_filename,
                "file_size": document.file_size,
                "summary": (
                    json.loads(document.summary)
                    if document.summary else None
                ),
                "uploaded_at": document.created_at,
            }
            for document in documents
        ],
    }


@router.get("/{document_id}")
def get_document_by_id(
    document_id: int,
    user=Depends(current_user),
    db: Session = Depends(get_db),
):
    document = (
        db.query(Document)
        .filter(
            Document.id == document_id,
            Document.user_id == user.id
        )
        .first()
    )

    if not document:
        raise HTTPException(
            status_code=404,
            detail="Document not found"
        )

    return {
        "id": document.id,
        "document_type": document.document_type,
        "filename": document.original_filename,
        "file_size": document.file_size,
        "mime_type": document.mime_type,
        "extracted_text": document.extracted_text,
        "summary": (
            json.loads(document.summary)
            if document.summary else None
        ),
        "uploaded_at": document.created_at,
    }
