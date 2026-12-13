#!/usr/bin/env python3
"""Generate review-only recruiting copy from existing public research records."""
import argparse
import json
from pathlib import Path
from stage_discoverability import paper_credit, representative_papers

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
    policy = ("The official Join page lists the current application restrictions, preparation and required documents. "
              "Admission follows the graduate school's published process.")
    if platform == "en":
        text += ["Prof. Jihyong Oh’s CMLab at Chung-Ang University studies visual restoration, video and motion, 3D/4D modeling and generative visual AI.", policy]
    elif platform == "phdkim":
        text += [
            "중앙대학교 첨단영상대학원 오지형 교수의 CMLab입니다. 실제 환경의 영상 복원과 화질 개선, 영상 프레임 보간, 3D/4D 가우시안 스플래팅, 생성형·에이전트 기반 시각 AI를 연구합니다.",
            "관심 있는 연구 문제와 준비해 온 프로젝트를 알려 주세요. 학부 연구 참여 및 대학원 연구 문의 시 현재 소속 대학과 참여 가능 기간을 명시해 주세요.",
        ]
    elif platform == "higrad":
        text += [
            "소속: 중앙대학교 첨단영상대학원 CMLab · 지도교수: 오지형",
            "연구 분야: 저수준 컴퓨터 비전·영상 복원, 동적 3D/4D 장면 표현, 시각언어 및 생성형 AI. 대학원 과정의 공식 지원 기간과 자격은 대학원 공고에서 확인해 주세요.",
            "공개 연구과제와 컴퓨팅 지원 내역은 Projects에서, 학생들의 연구 활동은 Lab Life에서 확인할 수 있습니다.",
        ]
    else:
        text += ["중앙대학교 첨단영상대학원 오지형 교수의 CMLab은 영상 복원, 비디오와 모션, 3D/4D 공간 모델링, 생성형 시각 AI를 연구합니다."]
    if platform != "en":
        text += [
            "지원 가능 여부와 현재 유학생 지원 제한은 공식 Join 안내를 확인해 주세요. 대학원 지원 희망자는 지원 3–6개월 전 PI에게 문의하는 것을 권장합니다.",
            "문의 시 CV, 성적표, 관심 연구와 계획, 활동 가능 기간 및 주당 시간을 준비해 주세요. 이메일 제목 형식과 공식 접수 절차는 Join에 안내되어 있습니다.",
        ]
    text += [f"- Home: {SITE}/", f"- Join: {SITE}/join.html", f"- Publications: {SITE}/publications.html",
             f"- Research profile: {SITE}/ko/", f"- Projects and compute support: {SITE}/projects.html",
             f"- Lab Life: {SITE}/life.html", "- Contact: jihyongoh@cau.ac.kr", "## Selected public research"]
    text += [f'- {paper["title"]} ({paper_credit(paper)}): {SITE}/publications.html#paper-{paper["id"]}'
             for paper in representative_papers(papers)]
    return "\n\n".join(text) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("platform", choices=FORMATS)
    args = parser.parse_args()
    papers = json.loads((ROOT / "data/publications.json").read_text())
    print(draft(args.platform, papers), end="")
