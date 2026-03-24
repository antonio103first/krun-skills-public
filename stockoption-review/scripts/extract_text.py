#!/usr/bin/env python3
"""
extract_text.py
---------------
PDF, DOCX, XLSX, HWPX/HWP 파일에서 텍스트를 추출하여 stdout으로 출력한다.

사용법:
  python extract_text.py <file_path>
  python extract_text.py <file_path> --meta   # 파일 메타정보(수정일 등) 포함 출력

출력: 텍스트 문자열 (stdout)
오류: stderr로 출력, exit code 1
"""

import sys
import os
import json
import argparse
from pathlib import Path
from datetime import datetime


def extract_pdf(filepath: str) -> str:
    """pdfplumber로 PDF 텍스트 추출"""
    try:
        import pdfplumber
        text_parts = []
        with pdfplumber.open(filepath) as pdf:
            for i, page in enumerate(pdf.pages):
                page_text = page.extract_text()
                if page_text:
                    text_parts.append(f"[페이지 {i+1}]\n{page_text}")
        result = "\n\n".join(text_parts)
        if not result.strip():
            print(f"WARNING: PDF 텍스트 추출 결과가 비어있음 (스캔본일 수 있음): {filepath}", file=sys.stderr)
        return result
    except Exception as e:
        print(f"ERROR: PDF 추출 실패 - {e}", file=sys.stderr)
        return ""


def extract_docx(filepath: str) -> str:
    """python-docx로 DOCX 텍스트 추출 (표 포함)"""
    try:
        from docx import Document
        doc = Document(filepath)
        parts = []

        # 본문 단락
        for para in doc.paragraphs:
            if para.text.strip():
                parts.append(para.text)

        # 표
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells)
                if row_text.strip().replace("|", "").strip():
                    parts.append(row_text)

        return "\n".join(parts)
    except Exception as e:
        print(f"ERROR: DOCX 추출 실패 - {e}", file=sys.stderr)
        return ""


def extract_xlsx(filepath: str) -> str:
    """openpyxl로 XLSX 텍스트 추출"""
    try:
        import openpyxl
        wb = openpyxl.load_workbook(filepath, data_only=True, read_only=True)
        parts = []
        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            parts.append(f"[시트: {sheet_name}]")
            for row in ws.iter_rows(values_only=True):
                row_text = " | ".join(str(v) if v is not None else "" for v in row)
                if row_text.replace("|", "").strip():
                    parts.append(row_text)
        return "\n".join(parts)
    except Exception as e:
        print(f"ERROR: XLSX 추출 실패 - {e}", file=sys.stderr)
        return ""


def extract_hwpx(filepath: str) -> str:
    """HWPX (ZIP+XML) 텍스트 추출"""
    try:
        import zipfile
        import xml.etree.ElementTree as ET
        import re

        text_parts = []

        with zipfile.ZipFile(filepath, 'r') as zf:
            # HWPX 내부 콘텐츠 파일 탐색
            content_files = [
                name for name in zf.namelist()
                if name.startswith("Contents/") and name.endswith(".xml")
                and "section" in name.lower()
            ]
            # section 파일이 없으면 모든 xml 시도
            if not content_files:
                content_files = [
                    name for name in zf.namelist()
                    if name.endswith(".xml") and "preview" not in name.lower()
                ]

            for fname in sorted(content_files):
                try:
                    xml_bytes = zf.read(fname)
                    xml_str = xml_bytes.decode("utf-8", errors="replace")

                    # 네임스페이스 제거 후 파싱
                    xml_str_clean = re.sub(r'\s+xmlns[^=]*="[^"]*"', '', xml_str)
                    xml_str_clean = re.sub(r'<[^>]+:', '<', xml_str_clean)
                    xml_str_clean = re.sub(r'</[^>]+:', '</', xml_str_clean)

                    try:
                        root = ET.fromstring(xml_str_clean)
                        texts = []
                        for elem in root.iter():
                            if elem.text and elem.text.strip():
                                texts.append(elem.text.strip())
                            if elem.tail and elem.tail.strip():
                                texts.append(elem.tail.strip())
                        if texts:
                            text_parts.append(f"[{fname}]\n" + "\n".join(texts))
                    except ET.ParseError:
                        # XML 파싱 실패 시 텍스트 패턴 직접 추출
                        raw_texts = re.findall(r'>([^<]{2,})<', xml_str)
                        filtered = [t.strip() for t in raw_texts if t.strip() and not t.strip().startswith('{')]
                        if filtered:
                            text_parts.append(f"[{fname} - raw]\n" + "\n".join(filtered))
                except Exception as inner_e:
                    print(f"WARNING: {fname} 처리 실패: {inner_e}", file=sys.stderr)

        result = "\n\n".join(text_parts)
        if not result.strip():
            print(f"WARNING: HWPX 텍스트 추출 결과가 비어있음: {filepath}", file=sys.stderr)
        return result

    except zipfile.BadZipFile:
        print(f"ERROR: HWPX 파일이 유효한 ZIP이 아님 (구버전 HWP일 수 있음): {filepath}", file=sys.stderr)
        return ""
    except Exception as e:
        print(f"ERROR: HWPX 추출 실패 - {e}", file=sys.stderr)
        return ""


def get_file_meta(filepath: str) -> dict:
    """파일 메타정보 반환"""
    stat = os.stat(filepath)
    return {
        "filename": os.path.basename(filepath),
        "filepath": filepath,
        "size_bytes": stat.st_size,
        "modified": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
        "extension": Path(filepath).suffix.lower()
    }


def extract_text(filepath: str) -> str:
    """파일 형식에 따라 적절한 추출 함수를 호출"""
    ext = Path(filepath).suffix.lower()

    if not os.path.exists(filepath):
        print(f"ERROR: 파일이 존재하지 않음: {filepath}", file=sys.stderr)
        return ""

    if ext == ".pdf":
        return extract_pdf(filepath)
    elif ext == ".docx":
        return extract_docx(filepath)
    elif ext in (".xlsx", ".xls"):
        return extract_xlsx(filepath)
    elif ext in (".hwpx", ".hwp"):
        return extract_hwpx(filepath)
    else:
        print(f"WARNING: 지원하지 않는 파일 형식: {ext}", file=sys.stderr)
        return ""


def main():
    parser = argparse.ArgumentParser(description="문서 파일에서 텍스트 추출")
    parser.add_argument("filepath", help="추출할 파일 경로")
    parser.add_argument("--meta", action="store_true", help="파일 메타정보를 JSON 헤더로 포함")
    parser.add_argument("--json", action="store_true", help="결과를 JSON 형식으로 출력")
    args = parser.parse_args()

    filepath = args.filepath
    text = extract_text(filepath)
    meta = get_file_meta(filepath) if os.path.exists(filepath) else {}

    if args.json:
        result = {
            "meta": meta,
            "text": text,
            "char_count": len(text),
            "extracted": bool(text.strip())
        }
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif args.meta:
        print(f"=== 파일 정보 ===")
        for k, v in meta.items():
            print(f"{k}: {v}")
        print(f"추출 문자 수: {len(text)}")
        print(f"\n=== 추출 텍스트 ===")
        print(text)
    else:
        print(text)


if __name__ == "__main__":
    main()
