
import json
from pathlib import Path

from app.database import Session
from app.models import Document
from app.services.ocr_service import extract_document_text
from app.services.summary_service import summarize_document


def backfill_documents():
    db = Session()

    try:
        documents = (
            db.query(Document)
            .filter(
                (Document.summary.is_(None))
                | (Document.extracted_text.is_(None))
            )
            .order_by(Document.id)
            .all()
        )

        updated = 0

        for document in documents:
            file_path = Path(document.file_path)

            if not file_path.exists():
                print(f"SKIPPED ID {document.id}: File not found")
                continue

            if not document.extracted_text:
                document.extracted_text = extract_document_text(
                    str(file_path)
                )

            if not document.summary:
                summary_data = summarize_document(
                    document.document_type,
                    document.extracted_text
                )
                document.summary = json.dumps(summary_data)

            updated += 1
            print(f"UPDATED ID {document.id}: {document.original_filename}")

        db.commit()
        print(f"\nBackfill completed. Updated {updated} documents.")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    backfill_documents()
