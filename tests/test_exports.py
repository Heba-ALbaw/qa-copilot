from io import BytesIO

from openpyxl import load_workbook

from backend.app.services.export_service import create_excel, create_pdf


def test_test_case_excel_has_separate_category_sheets_and_filters():
    payload = {
        "items": [
            {
                "id": "TC-001", "title": "Valid login", "type": "positive",
                "preconditions": "A registered user exists", "steps": ["Open login", "Submit valid credentials"],
                "expected_result": "User is authenticated", "priority": "High", "severity": "Major",
                "requirement_reference": "REQ-001",
            },
            {
                "id": "TC-002", "title": "Invalid password", "type": "negative",
                "preconditions": "A registered user exists", "steps": ["Open login", "Submit invalid password"],
                "expected_result": "An error is displayed", "priority": "Medium", "severity": "Major",
                "requirement_reference": "REQ-002",
            },
        ]
    }
    workbook = load_workbook(BytesIO(create_excel("test_cases", payload)))
    assert "Overview" in workbook.sheetnames
    assert "All Test Cases" in workbook.sheetnames
    assert "Positive" in workbook.sheetnames
    assert "Negative" in workbook.sheetnames
    assert workbook["All Test Cases"].auto_filter.ref == "A1:I3"
    assert workbook["All Test Cases"]["A1"].font.bold is True


def test_pdf_export_returns_a_valid_pdf_header():
    payload = {"executive_summary": "A concise overview", "functional_summary": "The user workflows", "technical_summary": "The technical constraints"}
    content = create_pdf("summary", payload, "Requirements Summary")
    assert content.startswith(b"%PDF")
    assert len(content) > 1000
