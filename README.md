# 오늘의 부동산·청약 노트 (정적 사이트)

네이버 블로그와 별개로 운영하는 자체 사이트입니다. 빌드 결과물이 저장소 루트에 그대로 올라가고, GitHub Pages가 그대로 서비스합니다.

## 구조

```
config.json          사이트 이름·주소·작성자
build.py             빌더 (index/about/posts/sitemap/feed 생성)
content/
  posts.json         글 목록 메타데이터 (제목·날짜·요약·태그·FAQ)
  <slug>.html        글 본문 조각 (figure, h2, p 등)
assets/
  style.css          스타일
  img/<slug>/        글 이미지
index.html           ← build.py가 생성
about.html           ← build.py가 생성
posts/<slug>.html    ← build.py가 생성
sitemap.xml          ← 생성
feed.xml             ← 생성
robots.txt           ← 생성
```

## 글 추가하는 법

1. `content/<slug>.html`에 본문 조각을 쓴다. 맨 위에 `.lead` 박스(기준·숫자·결론 세 줄)를 넣는다.
2. 이미지를 `assets/img/<slug>/`에 넣고, 본문에서는 `/assets/img/<slug>/파일명.jpg`로 참조한다.
3. `content/posts.json`에 항목을 추가한다(FAQ를 넣으면 FAQ 블록과 JSON-LD 구조화 데이터가 함께 생성된다).
4. `python3 build.py` 실행 → `git push`.

## 배포

- 저장소 이름은 `<깃허브아이디>.github.io`로 만든다. 그래야 `/assets/...` 절대 경로가 그대로 동작한다.
- GitHub → Settings → Pages → Source를 `Deploy from a branch`, 브랜치 `main` / `/ (root)`로 둔다.
- 주소: `https://<깃허브아이디>.github.io`
- 나중에 도메인을 사면 `CNAME` 파일을 추가하고 DNS만 연결하면 된다(글은 그대로).

## 원칙

- 모든 수치에 기준 시점과 출처를 붙인다.
- 도입부에 숫자와 결론을 먼저 둔다(AI 검색이 근거를 앞에서 찾는다).
- 소제목은 질문형을 2개 이상, 글 끝에 Q&A 2~4문항.
- 매수·매도 권유 금지, 책임 고지 한 줄.
