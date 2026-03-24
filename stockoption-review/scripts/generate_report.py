#!/usr/bin/env python3
"""
generate_report.py
------------------
파싱된 스톡옵션 데이터(JSON)를 받아 Markdown 보고서를 생성한다.

사용법:
  python generate_report.py --data <json_file> --output <output_path>
  python generate_report.py --data <json_file>  # stdout 출력

JSON 입력 스키마:
{
  "company_name": "회사명",
  "report_date": "2026-03-15",
  "source_files": ["파일1", "파일2"],

  "krun_investment_price": 10000,       # 케이런 투자단가 (원/주)
  "krun_investment_date": "2023-05-01", # 케이런 투자일
  "latest_investment_price": 15000,     # 최근 투자단가 (케이런 포함)
  "latest_investment_date": "2024-10-01",

  "registered_shares": 100000,          # 등기 발행주식 총수
  "registry_date": "2025-12-01",        # 등기 기준일

  "so_limit_pct": 10.0,                 # 계약서 발행한도 (%)
  "so_limit_shares": 10000,             # 계약서 발행한도 (주) - 위 % 또는 이 값 중 하나

  "issued_so": [                        # 기발행 스톡옵션 목록
    {
      "grant_date": "2024-01-15",
      "quantity": 1000,
      "exercise_price": 12000,
      "note": "1차 부여"
    }
  ],

  "new_so_quantity": 500,               # 금번 발행 수량
  "new_so_exercise_price": 18000,       # 금번 행사가격

  "compliance_notes": "계약서 특이사항"  # (선택) 계약서 특이 조항
}
"""

import sys
import json
import argparse
from pathlib import Path
from datetime import datetime


def fmt_number(n, suffix=""):
    """숫자 포맷팅 (천 단위 콤마)"""
    if n is None:
        return "정보 없음 ⚠️"
    try:
        return f"{int(n):,}{suffix}"
    except (ValueError, TypeError):
        return str(n)


def fmt_pct(n, decimals=2):
    """퍼센트 포맷팅"""
    if n is None:
        return "정보 없음 ⚠️"
    try:
        return f"{float(n):.{decimals}f}%"
    except (ValueError, TypeError):
        return str(n)


def check_mark(condition):
    """조건 결과 → 이모지"""
    if condition is None:
        return "확인 불가 ⚠️"
    return "✅ 이상 없음" if condition else "❌ **위반 가능성**"


def warn_mark(condition, threshold_label=""):
    """경고 수준 체크 (조건 True = 양호)"""
    if condition is None:
        return "확인 불가 ⚠️"
    return "✅ 양호" if condition else f"⚠️ **주의** {threshold_label}"


def generate_report(data: dict) -> str:
    """데이터 딕셔너리를 받아 Markdown 문자열 생성"""

    today = data.get("report_date", datetime.now().strftime("%Y-%m-%d"))
    company = data.get("company_name", "미상")
    source_files = data.get("source_files", [])

    krun_price = data.get("krun_investment_price")
    krun_date = data.get("krun_investment_date", "정보 없음 ⚠️")
    latest_price = data.get("latest_investment_price", krun_price)
    latest_date = data.get("latest_investment_date", krun_date)

    reg_shares = data.get("registered_shares")
    reg_date = data.get("registry_date", "정보 없음 ⚠️")

    so_limit_pct = data.get("so_limit_pct")
    so_limit_shares = data.get("so_limit_shares")

    # 발행한도(주) 계산: 비율이 있고 주식수가 있으면 환산
    if so_limit_shares is None and so_limit_pct is not None and reg_shares is not None:
        so_limit_shares = int(reg_shares * so_limit_pct / 100)

    issued_so = data.get("issued_so", [])
    issued_total = sum(item.get("quantity", 0) for item in issued_so)

    new_qty = data.get("new_so_quantity")
    new_price = data.get("new_so_exercise_price")

    # 발행 후 누계
    post_total = (issued_total + (new_qty or 0)) if new_qty is not None else None

    # 잔여 한도
    remaining = (so_limit_shares - issued_total) if so_limit_shares is not None else None
    remaining_after = (so_limit_shares - post_total) if (so_limit_shares is not None and post_total is not None) else None

    # 기발행 발행비율
    issued_vs_limit_pct = None       # 기발행 / 발행한도 (한도 소진율)
    issued_vs_reg_pct = None         # 기발행 / 등기 발행주식수 (총 발행주식 대비)
    if issued_total > 0:
        if so_limit_shares:
            issued_vs_limit_pct = issued_total / so_limit_shares * 100
        if reg_shares:
            issued_vs_reg_pct = issued_total / reg_shares * 100

    # 금번 발행 후 누계 비율
    post_vs_limit_pct = None         # 누계 / 발행한도
    post_vs_reg_pct = None           # 누계 / 등기 발행주식수
    if post_total is not None:
        if so_limit_shares:
            post_vs_limit_pct = post_total / so_limit_shares * 100
        if reg_shares:
            post_vs_reg_pct = post_total / reg_shares * 100

    # 희석 비율
    dilution_pct = None
    if post_total is not None and reg_shares is not None:
        dilution_pct = post_total / (reg_shares + post_total) * 100

    # 비율 계산
    ratio_krun = None
    if new_price is not None and krun_price is not None:
        ratio_krun = new_price / krun_price * 100

    ratio_latest = None
    if new_price is not None and latest_price is not None:
        ratio_latest = new_price / latest_price * 100

    # ── 준수 체크 ──
    check_limit = None
    if post_total is not None and so_limit_shares is not None:
        check_limit = (post_total <= so_limit_shares)

    check_krun = None
    if new_price is not None and krun_price is not None:
        check_krun = (new_price >= krun_price)

    check_latest = None
    if new_price is not None and latest_price is not None:
        check_latest = (new_price >= latest_price)

    check_dilution = None
    if dilution_pct is not None:
        check_dilution = (dilution_pct <= 20.0)

    compliance_notes = data.get("compliance_notes", "")

    # ── 보고서 생성 ──
    lines = []

    lines.append(f"# {company} 스톡옵션 발행 검토 보고서")
    lines.append(f"**작성일:** {today}  ")
    lines.append(f"**검토자:** 케이런벤처스 투자팀  ")
    if source_files:
        lines.append(f"**참조 문서:** {', '.join(source_files)}  ")
    lines.append("")
    lines.append("---")
    lines.append("")

    # 1. 기본 정보
    lines.append("## 1. 기본 정보")
    lines.append("")
    lines.append("| 항목 | 내용 |")
    lines.append("|------|------|")
    lines.append(f"| 회사명 | {company} |")
    lines.append(f"| 케이런 투자단가 | {fmt_number(krun_price, '원/주')} |")
    lines.append(f"| 케이런 투자일 | {krun_date} |")

    if latest_price != krun_price or latest_date != krun_date:
        lines.append(f"| 최근 투자단가 | {fmt_number(latest_price, '원/주')} |")
        lines.append(f"| 최근 투자일 | {latest_date} |")

    lines.append(f"| 등기 발행주식 총수 | {fmt_number(reg_shares, '주')} |")
    lines.append(f"| 등기 기준일 | {reg_date} |")
    lines.append("")
    lines.append("---")
    lines.append("")

    # 2. 발행한도 현황
    lines.append("## 2. 스톡옵션 발행한도 현황")
    lines.append("")
    lines.append("| 항목 | 수량(주) | 한도 소진율 | 총 발행주식 대비 |")
    lines.append("|------|---------|-----------|--------------|")

    # 계약서상 발행한도 행
    limit_note_shares = fmt_pct(so_limit_pct) if so_limit_pct else "-"
    lines.append(f"| 계약서상 발행한도 | {fmt_number(so_limit_shares)} | 100.00% | {limit_note_shares} |")

    # 기발행 합계 행 (발행비율 핵심 추가)
    issued_limit_str = fmt_pct(issued_vs_limit_pct) if issued_vs_limit_pct is not None else "-"
    issued_reg_str   = fmt_pct(issued_vs_reg_pct)   if issued_vs_reg_pct   is not None else "-"
    lines.append(f"| 기발행 스톡옵션 합계 | {fmt_number(issued_total)} | {issued_limit_str} | {issued_reg_str} |")

    # 금번 발행 예정 행
    lines.append(f"| 금번 발행 예정 | {fmt_number(new_qty)} | - | - |")

    # 발행 후 누계 행
    post_limit_str = fmt_pct(post_vs_limit_pct) if post_vs_limit_pct is not None else "-"
    post_reg_str   = fmt_pct(post_vs_reg_pct)   if post_vs_reg_pct   is not None else "-"
    lines.append(f"| **발행 후 누계** | **{fmt_number(post_total)}** | **{post_limit_str}** | **{post_reg_str}** |")

    # 잔여 한도 행
    remaining_limit_str = fmt_pct(100 - post_vs_limit_pct) if post_vs_limit_pct is not None else "-"
    lines.append(f"| **잔여 한도 (발행 후)** | **{fmt_number(remaining_after)}** | **{remaining_limit_str}** | - |")
    lines.append("")
    lines.append("---")
    lines.append("")

    # 3. 기발행 내역
    lines.append("## 3. 기발행 스톡옵션 내역")
    lines.append("")
    if issued_so:
        lines.append("| 부여일 | 수량(주) | 행사가격(원/주) | 비고 |")
        lines.append("|--------|---------|--------------|------|")
        for item in issued_so:
            grant_date = item.get("grant_date", "-")
            qty = fmt_number(item.get("quantity"))
            price = fmt_number(item.get("exercise_price"))
            note = item.get("note", "")
            lines.append(f"| {grant_date} | {qty} | {price} | {note} |")
        lines.append(f"| **합계** | **{fmt_number(issued_total)}** | - | |")
    else:
        lines.append("> 기발행 스톡옵션 내역 없음 (또는 정보 없음 ⚠️)")
    lines.append("")
    lines.append("---")
    lines.append("")

    # 4. 금번 발행
    lines.append("## 4. 금번 발행 스톡옵션")
    lines.append("")
    lines.append("| 항목 | 내용 |")
    lines.append("|------|------|")
    lines.append(f"| 발행 수량 | {fmt_number(new_qty, '주')} |")
    lines.append(f"| 행사가격 | {fmt_number(new_price, '원/주')} |")
    lines.append(f"| 발행 후 SO 누계 | {fmt_number(post_total, '주')} |")
    lines.append(f"| 발행 후 희석 비율 | {fmt_pct(dilution_pct)} |")
    lines.append(f"| 행사가격 / 케이런 투자단가 | {fmt_pct(ratio_krun)} |")
    if latest_price != krun_price:
        lines.append(f"| 행사가격 / 최근 투자단가 | {fmt_pct(ratio_latest)} |")
    lines.append("")
    lines.append("---")
    lines.append("")

    # 5. 준수 체크
    lines.append("## 5. 계약 준수 체크")
    lines.append("")
    lines.append("| 체크 항목 | 판정 | 세부 내용 |")
    lines.append("|-----------|------|---------|")

    limit_detail = ""
    if post_total is not None and so_limit_shares is not None:
        limit_detail = f"{fmt_number(post_total)}주 / 한도 {fmt_number(so_limit_shares)}주"
    lines.append(f"| 발행한도 초과 여부 | {check_mark(check_limit)} | {limit_detail} |")

    krun_detail = ""
    if new_price is not None and krun_price is not None:
        krun_detail = f"행사가격 {fmt_number(new_price)}원 vs 케이런 투자단가 {fmt_number(krun_price)}원"
    lines.append(f"| 행사가격 ≥ 케이런 투자단가 | {check_mark(check_krun)} | {krun_detail} |")

    if latest_price != krun_price:
        latest_detail = f"행사가격 {fmt_number(new_price)}원 vs 최근 투자단가 {fmt_number(latest_price)}원"
        lines.append(f"| 행사가격 ≥ 최근 투자단가 | {check_mark(check_latest)} | {latest_detail} |")

    dilution_detail = f"발행 후 {fmt_pct(dilution_pct)}" if dilution_pct is not None else ""
    lines.append(f"| 희석 비율 20% 이하 | {warn_mark(check_dilution, '(20% 초과)')} | {dilution_detail} |")

    lines.append("")

    if compliance_notes:
        lines.append(f"> **계약서 특이사항:** {compliance_notes}")
        lines.append("")

    # 종합 의견
    lines.append("---")
    lines.append("")
    lines.append("## 6. 종합 의견")
    lines.append("")

    violations = []
    warnings = []
    if check_limit is False:
        violations.append("발행한도 초과")
    if check_krun is False:
        violations.append("행사가격이 케이런 투자단가 미만")
    if check_latest is False:
        violations.append("행사가격이 최근 투자단가 미만")
    if check_dilution is False:
        warnings.append(f"희석 비율 {fmt_pct(dilution_pct)} (20% 초과)")

    none_checks = [c for c in [check_limit, check_krun, check_latest, check_dilution] if c is None]

    if violations:
        lines.append(f"> ❌ **계약 위반 사항 감지: {', '.join(violations)}**  ")
        lines.append("> 투자계약서 원문 및 주주간계약서를 재확인하고, 법무팀 검토를 권고합니다.")
    elif warnings:
        lines.append(f"> ⚠️ **주의 사항: {', '.join(warnings)}**  ")
        lines.append("> 계약 위반은 아니나, 추가 검토가 권장됩니다.")
    else:
        lines.append("> ✅ 검토 가능한 항목 기준으로 계약 위반 사항이 없습니다.")

    if none_checks:
        lines.append(f">  ")
        lines.append(f"> ⚠️ 일부 항목({len(none_checks)}건)은 정보 부족으로 확인 불가 — 수동 검토 필요.")

    lines.append("")
    lines.append("---")
    lines.append("")

    # 참조 문서 목록
    lines.append("## 참조 문서 목록")
    lines.append("")
    if source_files:
        lines.append("| 파일명 | 비고 |")
        lines.append("|--------|------|")
        for f in source_files:
            lines.append(f"| {Path(f).name} | |")
    else:
        lines.append("> 참조 문서 정보 없음")
    lines.append("")
    lines.append("> ⚠️ '정보 없음'으로 표시된 항목은 수동 확인이 필요합니다.")

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="스톡옵션 Markdown 보고서 생성")
    parser.add_argument("--data", required=True, help="파싱된 데이터 JSON 파일 경로")
    parser.add_argument("--output", help="출력 Markdown 파일 경로 (미지정 시 stdout)")
    args = parser.parse_args()

    with open(args.data, "r", encoding="utf-8") as f:
        data = json.load(f)

    report = generate_report(data)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(report)
        print(f"보고서 저장: {args.output}", file=sys.stderr)
    else:
        print(report)


if __name__ == "__main__":
    main()
