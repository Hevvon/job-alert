#!/usr/bin/env python3
"""알리오 채용공고(최근 30일)를 받아 data/jobs.json 으로 저장한다. 표준 라이브러리만 사용."""
import csv, io, json, os, sys, time, urllib.request
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
URL = "https://www.alio.go.kr/information/downExcelRecruitList.json"
OUT = "data/jobs.json"
STALE_ALERT_HOURS = 48


def download(days=30, attempts=2, timeout=30):
    now = datetime.now(KST)
    body = {
        "detailcodeValueArr": [], "locationValueArr": [], "worktypeValueArr": [],
        "eduValueArr": [], "areaValueArr": [], "carrerValueArr": [],
        "apba_type": "", "apba_id": "", "replacement": "", "title": "",
        "s_date": (now - timedelta(days=days)).strftime("%Y.%m.%d"),
        "e_date": now.strftime("%Y.%m.%d"),
        "ing": "", "order": "IDATE", "pageNo": 1,
    }
    payload = json.dumps(body).encode("utf-8")
    headers = {
        "Content-Type": "application/json;charset=UTF-8",
        "Accept": "text/csv,application/json,*/*",
        "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/131.0.0.0 Safari/537.36"
        ),
        "Origin": "https://www.alio.go.kr",
        "Referer": "https://www.alio.go.kr/information/informationRecruitList.do",
    }

    last_err = None
    for attempt in range(1, attempts + 1):
        try:
            req = urllib.request.Request(URL, data=payload, method="POST", headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
            for enc in ("utf-8-sig", "cp949", "euc-kr"):
                try:
                    return raw.decode(enc)
                except UnicodeDecodeError:
                    pass
            raise ValueError("알 수 없는 인코딩")
        except Exception as e:
            last_err = e
            print(f"[시도 {attempt}/{attempts}] 받기 실패: {e}", file=sys.stderr)
            if attempt < attempts:
                time.sleep(5)

    raise RuntimeError(f"{attempts}회 모두 실패: {last_err}")


def split(v):
    return [x.strip() for x in (v or "").split("/") if x.strip()]


def to_jobs(text):
    rows = list(csv.DictReader(io.StringIO(text)))
    if not rows or "제목" not in rows[0]:
        raise ValueError("형식이 예상과 다름: " + text[:200].replace("\n", " "))
    return [{
        "title": r.get("제목", "").strip(),
        "org": r.get("기관명", "").strip(),
        "ncs": split(r.get("표준직무(NCS)")),
        "types": split(r.get("고용형태")),
        "place": r.get("근무지", "").strip(),
        "count": r.get("채용인원", "").strip(),
        "period": r.get("공고기간", "").strip(),
        "start": r.get("등록일", "").replace(".", "-").strip(),
        "end": r.get("마감일", "").replace(".", "-").strip(),
        "url": r.get("원문URL", "").strip(),
    } for r in rows]


def existing_age_hours():
    if not os.path.exists(OUT):
        return None
    try:
        with open(OUT, "r", encoding="utf-8") as f:
            data = json.load(f)
        updated = datetime.fromisoformat(data["updatedAt"])
        if updated.tzinfo is None:
            updated = updated.replace(tzinfo=KST)
        return (datetime.now(KST) - updated).total_seconds() / 3600
    except Exception:
        return None


def main():
    try:
        jobs = to_jobs(download())
        if len(jobs) < 10:
            raise ValueError(f"{len(jobs)}건뿐이라 저장 안 함")
    except Exception as e:
        age = existing_age_hours()
        if age is not None and age < STALE_ALERT_HOURS:
            print(f"경고: 받기 실패했으나 기존 파일 유지 ({age:.1f}시간 전 갱신): {e}", file=sys.stderr)
            return
        sys.exit(f"받기 실패, 기존 파일 오래됨({age}): {e}")

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"updatedAt": datetime.now(KST).isoformat(timespec="minutes"),
                   "count": len(jobs), "jobs": jobs},
                  f, ensure_ascii=False, separators=(",", ":"))
    print(f"저장 완료: {len(jobs)}건")


if __name__ == "__main__":
    main()
