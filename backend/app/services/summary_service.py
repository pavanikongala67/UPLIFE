
import json
import re


def clean_extracted_text(text: str) -> str:
    """Clean OCR text before summarization."""
    if not text:
        return ""

    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def extract_medicine_details(text: str) -> list:
    """Extract possible medicine names, strengths and instructions."""

    lines = [line.strip() for line in text.splitlines() if line.strip()]

    medicine_details = []
    seen = set()

    strength_pattern = re.compile(
        r"\b\d+(?:\.\d+)?\s*(?:mg|mcg|\u03bcg|ml|g|iu|units?)\b",
        re.IGNORECASE
    )

    frequency_pattern = re.compile(
        r"\b(once|twice|thrice|one|two|three)\s+(?:a\s+)?"
        r"(?:day|daily)\b|\b(od|bd|bid|tds|tid|qid|q\d+h)\b",
        re.IGNORECASE
    )

    duration_pattern = re.compile(
        r"\b(?:for\s+)?\d+\s*(?:days?|weeks?|months?)\b",
        re.IGNORECASE
    )

    food_pattern = re.compile(
        r"\b(before food|after food|with food|empty stomach|"
        r"before meals|after meals)\b",
        re.IGNORECASE
    )

    instruction_pattern = re.compile(
        r"^(take|to be taken|use|apply|consume|administer|"
        r"dosage|frequency|duration)\b",
        re.IGNORECASE
    )

    for index, line in enumerate(lines):
        lower_line = line.lower()

        if any(term in lower_line for term in [
            "sample prescription",
            "not valid for medical use",
            "demonstration document",
            "fictional sample",
            "do not use to obtain",
        ]):
            continue

        if instruction_pattern.search(line):
            continue

        strength = strength_pattern.search(line)

        if not strength:
            continue

        instruction_lines = []

        for next_line in lines[index + 1:index + 3]:
            if strength_pattern.search(next_line):
                break

            if instruction_pattern.search(next_line):
                instruction_lines.append(next_line)

        instruction_text = " ".join([line] + instruction_lines)

        frequency = frequency_pattern.search(instruction_text)
        duration = duration_pattern.search(instruction_text)
        food_instruction = food_pattern.search(instruction_text)

        medicine_name = line[:strength.start()].strip()
        medicine_name = re.sub(
            r"^[\d.)\-\s]+", "", medicine_name
        ).strip()

        if not medicine_name:
            continue

        key = medicine_name.lower()

        if key in seen:
            continue

        seen.add(key)

        medicine_details.append({
            "possible_medicine_name": medicine_name,
            "strength": strength.group(0),
            "frequency": frequency.group(0) if frequency else None,
            "duration": duration.group(0) if duration else None,
            "food_instruction": (
                food_instruction.group(0)
                if food_instruction else None
            ),
            "original_text": line,
            "verification_required": True,
        })

    return medicine_details


def summarize_prescription(text: str) -> dict:
    """Create a structured prescription summary."""

    cleaned_text = clean_extracted_text(text)
    medicine_details = extract_medicine_details(cleaned_text)

    return {
        "document_type": "prescription",
        "summary": (
            f"Prescription text was extracted successfully. "
            f"{len(medicine_details)} possible medicine entries were identified. "
            "Please verify medicine names, strengths and instructions "
            "against the original prescription."
        ),
        "medicine_count": len(medicine_details),
        "possible_medicine_details": medicine_details,
        "full_extracted_text": cleaned_text,
        "medical_notice": (
            "OCR results may contain errors. Do not use this extraction "
            "as a substitute for a valid prescription or clinician advice."
        ),
    }


def extract_reference_range(line: str, test_match_end: int):
    """
    Extract closed or one-sided reference ranges.

    Returns:
        reference_range: lower/upper dictionary or None
        operator: comparison type or None
        range_start: start position of the range in the line
    """

    # Closed ranges: 70-100, 70–100, 70 to 100
    closed_pattern = re.compile(
        r"(?<![\w.])"
        r"(\d+(?:\.\d+)?)\s*(?:-|–|—|to)\s*"
        r"(\d+(?:\.\d+)?)",
        re.IGNORECASE
    )

    # Upper limits: Upto 43, Up to 43, Less than 5, < 5
    upper_pattern = re.compile(
        r"\b(?:up\s*to|upto|less\s+than)\s*"
        r"[:=]?\s*(\d+(?:\.\d+)?)"
        r"|(?<![\w])<\s*(\d+(?:\.\d+)?)",
        re.IGNORECASE
    )

    # Lower limits: Greater than 10, More than 10, > 10
    lower_pattern = re.compile(
        r"\b(?:greater\s+than|more\s+than)\s*"
        r"[:=]?\s*(\d+(?:\.\d+)?)"
        r"|(?<![\w])>\s*(\d+(?:\.\d+)?)",
        re.IGNORECASE
    )

    candidates = []

    for match in closed_pattern.finditer(line):
        if match.start() >= test_match_end:
            candidates.append((match.start(), "closed", match))

    for match in upper_pattern.finditer(line):
        if match.start() >= test_match_end:
            candidates.append((match.start(), "upper", match))

    for match in lower_pattern.finditer(line):
        if match.start() >= test_match_end:
            candidates.append((match.start(), "lower", match))

    if not candidates:
        return None, None, None

    range_start, range_type, match = min(
        candidates, key=lambda item: item[0]
    )

    if range_type == "closed":
        lower = float(match.group(1))
        upper = float(match.group(2))

        if lower > upper:
            return None, None, None

        return {
            "lower": lower,
            "upper": upper
        }, "between", range_start

    if range_type == "upper":
        number = match.group(1) or match.group(2)

        operator = (
            "<" if "less" in match.group(0).lower()
            or match.group(0).lstrip().startswith("<")
            else "<="
        )

        return {
            "lower": None,
            "upper": float(number)
        }, operator, range_start

    number = match.group(1) or match.group(2)

    operator = (
        ">" if "greater" in match.group(0).lower()
        or match.group(0).lstrip().startswith(">")
        else ">="
    )

    return {
        "lower": float(number),
        "upper": None
    }, operator, range_start


def extract_test_details(text: str) -> list:
    """Extract possible test names, values and reference ranges."""

    lines = [line.strip() for line in text.splitlines() if line.strip()]

    test_details = []

    test_keywords = [
        "alkaline phosphatase",
        "blood sugar",
        "haemoglobin",
        "hemoglobin",
        "vitamin b12",
        "vitamin d",
        "triglyceride",
        "cholesterol",
        "bilirubin",
        "creatinine",
        "platelet",
        "thyroid",
        "glucose",
        "potassium",
        "calcium",
        "albumin",
        "sodium",
        "urea",
        "sgpt",
        "sgot",
        "hba1c",
        "rbc",
        "wbc",
        "tsh",
        "t3",
        "t4",
        "alt",
        "ast",
    ]

    number_pattern = re.compile(r"[-+]?\d+(?:\.\d+)?")

    for line in lines:
        matches = []

        for keyword in test_keywords:
            pattern = re.compile(
                r"\b" + re.escape(keyword) + r"\b",
                re.IGNORECASE
            )

            match = pattern.search(line)

            if match:
                matches.append(match)

        if not matches:
            continue

        test_match = min(
            matches,
            key=lambda item: (item.start(), -len(item.group(0)))
        )

        test_name = test_match.group(0)

        reference_range, range_operator, range_start = (
            extract_reference_range(line, test_match.end())
        )

        value = None

        if range_start is not None:
            value_text = line[test_match.end():range_start]
        else:
            value_text = line[test_match.end():]

        values = number_pattern.findall(value_text)

        if values:
            value = float(values[-1] if range_start is not None else values[0])

        status = "not_assessed"

        if value is not None and reference_range is not None:
            lower = reference_range["lower"]
            upper = reference_range["upper"]

            if range_operator == "between":
                if value < lower or value > upper:
                    status = "outside_provided_range"
                else:
                    status = "within_provided_range"

            elif range_operator == "<=":
                status = (
                    "outside_provided_range"
                    if value > upper else "within_provided_range"
                )

            elif range_operator == "<":
                status = (
                    "outside_provided_range"
                    if value >= upper else "within_provided_range"
                )

            elif range_operator == ">=":
                status = (
                    "outside_provided_range"
                    if value < lower else "within_provided_range"
                )

            elif range_operator == ">":
                status = (
                    "outside_provided_range"
                    if value <= lower else "within_provided_range"
                )

        test_details.append({
            "original_text": line,
            "possible_test_name": test_name,
            "value": value,
            "reference_range": reference_range,
            "reference_range_operator": range_operator,
            "status": status,
            "verification_required": True,
        })

    return test_details


def summarize_medical_report(text: str) -> dict:
    """Create a structured medical report summary."""

    cleaned_text = clean_extracted_text(text)
    test_details = extract_test_details(cleaned_text)

    abnormal_count = sum(
        1 for item in test_details
        if item["status"] == "outside_provided_range"
    )

    value_word = "value" if abnormal_count == 1 else "values"
    verb = "is" if abnormal_count == 1 else "are"

    return {
        "document_type": "medical_report",
        "summary": (
            f"Medical report text was extracted successfully. "
            f"{len(test_details)} possible test entries were identified. "
            f"{abnormal_count} {value_word} {verb} outside their "
            "provided reference ranges. "
            "Please verify all values against the original report."
        ),
        "test_count": len(test_details),
        "possible_test_details": test_details,
        "full_extracted_text": cleaned_text,
        "medical_notice": (
            "This is an OCR-based extraction, not a medical diagnosis. "
            "OCR may misread values, units or reference ranges. "
            "Values must be checked against the original report. "
            "Values without a clearly identified reference range "
            "are not classified as normal or abnormal."
        ),
    }


def summarize_document(document_type: str, text: str) -> dict:
    """Choose the appropriate document summary."""

    if document_type == "prescription":
        return summarize_prescription(text)

    if document_type == "medical_report":
        return summarize_medical_report(text)

    raise ValueError("Unsupported document type")


def summarize_all_documents(documents: list) -> dict:
    """Generate a combined overview of all uploaded documents."""

    total_documents = len(documents)

    prescription_count = 0
    medical_report_count = 0

    document_details = []

    for document in documents:
        if document.document_type == "prescription":
            prescription_count += 1
        elif document.document_type == "medical_report":
            medical_report_count += 1

        document_details.append({
            "document_id": document.id,
            "filename": document.original_filename,
            "document_type": document.document_type,
            "summary": (
                json.loads(document.summary)
                if document.summary else None
            ),
            "extracted_text": document.extracted_text,
            "uploaded_at": document.created_at,
        })

    return {
        "total_documents": total_documents,
        "prescription_count": prescription_count,
        "medical_report_count": medical_report_count,
        "combined_summary": (
            f"You have uploaded {total_documents} documents: "
            f"{prescription_count} prescriptions and "
            f"{medical_report_count} medical reports. "
            "Review the individual summaries and extracted information "
            "below. OCR results should be checked against the original documents."
        ),
        "documents": document_details,
    }
