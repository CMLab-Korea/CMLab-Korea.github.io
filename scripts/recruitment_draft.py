#!/usr/bin/env python3
"""Generate review-only recruiting copy from existing public research records."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://cmlab-korea.github.io"
FORMATS = {
    "phdkim": ("[중앙대학교 CMLab] 컴퓨터 비전·영상 복원·3D/4D 연구 문의", "연구 관심과 지원 준비"),
    "higrad": ("중앙대학교 첨단영상대학원 CMLab | 대학원·학부 연구 참여 문의", "지원 경로 및 공개 연구성과"),
    "ko": ("중앙대학교 CMLab 연구 참여 안내", "대학원·학부 연구 문의"),
    "en": ("Graduate research enquiries at Chung-Ang University CMLab", "Application route"),
}


def draft(platform, papers):
    title, heading = FORMATS[platform]
    text = [f"# {title}", f"## {heading}"]
    if platform == "en":
        text += ["Prof. Jihyong Oh’s CMLab studies visual restoration, video and motion, 3D/4D modeling and generative visual AI.",
                 "See the official application page for current availability, participation rules, and application materials."]
    else:
        text += ["오지형 교수의 CMLab은 영상 복원, 비디오·모션, 3D/4D 공간 모델링, 생성형 시각 AI를 연구합니다.",
                 "지원 자격, 현재 모집 여부와 제출 서류는 공식 지원 안내를 기준으로 확인해 주세요."]
    text += [f"- Join: {SITE}/join.html", f"- Research profile: {SITE}/ko/", f"- Contact: jihyongoh@cau.ac.kr"]
    text += [f'- {paper["title"]}: {SITE}/publications.html#paper-{paper["id"]}'
             for paper in papers if paper["id"] in {6, 7, 20, 43}]
    return "\n\n".join(text) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("platform", choices=FORMATS)
    args = parser.parse_args()
    papers = json.loads((ROOT / "data/publications.json").read_text())
    print(draft(args.platform, papers), end="")
