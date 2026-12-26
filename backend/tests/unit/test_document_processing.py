from __future__ import annotations

from pathlib import Path

import pytest

from app.ai.document_processing.extractor import (
    SkillGapItem,
    classify_requirement_priority,
    compute_skill_gap,
    extract_job_skill_requirements,
    extract_skills_from_text,
)
from app.ai.document_processing.parser import (
    FileValidationError,
    LocalFileStorage,
    extract_text_from_pdf,
    sanitize_filename,
    validate_pdf_upload,
)


def build_minimal_pdf(text: str) -> bytes:
    """Build a minimal valid single-page PDF containing the given ASCII text."""
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode("latin-1")

    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n"
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\n"
            b"endobj\n"
        ),
        b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        (
            f"5 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode("ascii")
            + stream
            + b"\nendstream\nendobj\n"
        ),
    ]

    buffer = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = [0]
    for obj in objects:
        offsets.append(len(buffer))
        buffer.extend(obj)

    xref_pos = len(buffer)
    buffer.extend(f"xref\n0 {len(offsets)}\n".encode("ascii"))
    buffer.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        buffer.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    buffer.extend(
        (
            f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\n"
            f"startxref\n{xref_pos}\n%%EOF\n"
        ).encode("ascii")
    )
    return bytes(buffer)


def test_sanitize_filename_strips_paths_and_unsafe_chars() -> None:
    assert sanitize_filename("../../etc/passwd.pdf") == "passwd.pdf"
    assert sanitize_filename("C:\\Users\\Alice\\my<>resume?.pdf") == "my_resume_.pdf"
    assert sanitize_filename(None) == "resume.pdf"


def test_validate_pdf_upload_accepts_valid_pdf() -> None:
    data = build_minimal_pdf("Python FastAPI PostgreSQL")
    safe_name = validate_pdf_upload(
        filename="../alice_resume.pdf",
        content_type="application/pdf",
        data=data,
        max_size_bytes=1024 * 1024,
    )
    assert safe_name == "alice_resume.pdf"


def test_validate_pdf_upload_rejects_invalid_inputs() -> None:
    with pytest.raises(FileValidationError) as empty_exc:
        validate_pdf_upload(
            filename="resume.pdf",
            content_type="application/pdf",
            data=b"",
            max_size_bytes=1024,
        )
    assert empty_exc.value.status_code == 400

    with pytest.raises(FileValidationError) as big_exc:
        validate_pdf_upload(
            filename="resume.pdf",
            content_type="application/pdf",
            data=b"%PDF-1.4" + b"x" * 100,
            max_size_bytes=20,
        )
    assert big_exc.value.status_code == 413

    with pytest.raises(FileValidationError) as ext_exc:
        validate_pdf_upload(
            filename="notes.txt",
            content_type="text/plain",
            data=b"%PDF-1.4 fake",
            max_size_bytes=1024,
        )
    assert ext_exc.value.status_code == 415

    with pytest.raises(FileValidationError) as header_exc:
        validate_pdf_upload(
            filename="fake.pdf",
            content_type="application/pdf",
            data=b"not actually a pdf",
            max_size_bytes=1024,
        )
    assert header_exc.value.status_code == 415


def test_extract_text_from_pdf_handles_valid_empty_and_corrupt() -> None:
    valid_pdf = build_minimal_pdf("Experienced in Python, FastAPI, and PostgreSQL.")
    text, status = extract_text_from_pdf(valid_pdf)
    assert status == "completed"
    assert text is not None
    assert "PostgreSQL" in text

    empty_pdf = build_minimal_pdf("")
    empty_text, empty_status = extract_text_from_pdf(empty_pdf)
    assert empty_status == "empty"
    assert empty_text is None

    bad_text, bad_status = extract_text_from_pdf(b"%PDF-1.4 broken bytes")
    assert bad_status == "failed"
    assert bad_text is None


def test_local_file_storage_and_traversal_guard(tmp_path: Path) -> None:
    storage = LocalFileStorage(tmp_path)
    saved = storage.save_bytes("resumes/u1/test.pdf", b"%PDF-1.4 hello")
    assert saved.exists()
    assert storage.read_bytes("resumes/u1/test.pdf") == b"%PDF-1.4 hello"

    with pytest.raises(ValueError, match="traversal"):
        storage.save_bytes("../../outside.pdf", b"bad")

    storage.delete("resumes/u1/test.pdf")
    assert not saved.exists()


def test_extract_skills_handles_aliases_and_avoids_false_positives() -> None:
    text = (
        "Built REST APIs using Python, FastAPI, postgres, NextJS, Node.js, and C++.\n"
        "Also good at teamwork and willing to go the extra mile with MySQL."
    )
    skills = extract_skills_from_text(text)
    normalized = {s.normalized_name for s in skills}

    assert {
        "python",
        "fastapi",
        "postgresql",
        "next.js",
        "node.js",
        "c++",
        "rest api",
        "mysql",
    }.issubset(normalized)
    # Must not falsely match "go" from prose or "sql" solely inside "MySQL".
    assert "go" not in normalized
    assert "sql" not in normalized

    # Explicit Go language mention should match.
    go_skills = {s.normalized_name for s in extract_skills_from_text("Production Go services.")}
    assert "go" in go_skills


def test_job_skill_requirements_and_gap_calculation() -> None:
    jd_text = (
        "Requirements: Python, FastAPI, PostgreSQL\n"
        "Docker and Kubernetes are preferred (nice to have)."
    )
    reqs = extract_job_skill_requirements(jd_text)
    by_norm = {r.normalized_name: r for r in reqs}

    assert by_norm["python"].requirement_type == "required"
    assert by_norm["postgresql"].requirement_type == "required"
    assert by_norm["docker"].requirement_type == "preferred"
    assert by_norm["kubernetes"].requirement_type == "preferred"

    assert classify_requirement_priority("Bonus: Redis experience") == ("preferred", "low")
    assert classify_requirement_priority("Strong Python skills required") == ("required", "high")

    gap = compute_skill_gap(
        candidate_normalized_skills={"python", "fastapi", "docker"},
        requirements=[
            SkillGapItem("Python", "python", "required", "high"),
            SkillGapItem("FastAPI", "fastapi", "required", "high"),
            SkillGapItem("PostgreSQL", "postgresql", "required", "high"),
            SkillGapItem("Docker", "docker", "preferred", "low"),
            SkillGapItem("Kubernetes", "kubernetes", "preferred", "low"),
        ],
    )
    assert [s.normalized_name for s in gap.matched_skills] == ["python", "fastapi", "docker"]
    assert [s.normalized_name for s in gap.missing_required_skills] == ["postgresql"]
    assert [s.normalized_name for s in gap.missing_preferred_skills] == ["kubernetes"]
    # Required match rate = 2 / 3 = 66.7% (preferred skills don't inflate required coverage).
    assert gap.match_percentage == 66.7
