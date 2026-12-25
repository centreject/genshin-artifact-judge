# genshin-artifact-judge

원신 성유물 상세 화면을 **읽기만** 해서 보존 / 강화 / 폐기를 판정해 주는 개인용 도구입니다. (개발 중, 인식기 단계)

- 화면 캡처 + OCR만 사용합니다. 마우스·키보드 입력 자동화, 게임 메모리 읽기는 하지 않습니다.
- 잠금, 별표, 분해는 사용자가 직접 합니다. 도구는 무엇을 해야 하는지만 알려 줍니다.

## 문서
- [프로젝트 계획](docs/PLAN.md)
- [판정 기준 상세](docs/JUDGING.md)

## 개발
Windows 11과 Python 3.12가 필요합니다.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m pytest
```

성유물 상세 화면이 담긴 이미지를 넣으면 읽은 내용을 JSON으로 출력합니다. Windows의 한국어 OCR을 사용합니다.

```powershell
.venv\Scripts\python -m gaj 화면.png
```

`problems`가 비어 있을 때만 믿을 수 있는 결과입니다. 확실하지 않으면 추측하지 않고 이유를 적습니다.

테스트 데이터를 모으는 스크립트는 `tools/`에 있습니다. 자세한 사용법은 각 파일의 맨 위에 적혀 있습니다.

| 스크립트 | 하는 일 |
|---|---|
| `collect.py` | 성유물을 클릭해 넘길 때마다 원본 화면을 `raw/`에 저장 |
| `export_fixtures.py` | 원본에서 상세 패널 크롭과 UID를 가린 전체 화면을 만들어 `tests/fixtures/`에 저장 |

`raw/`의 원본에는 UID가 보이므로 커밋하지 않습니다.

## 판정 기준 데이터 출처
캐릭터별 추천 세트와 옵션은 커뮤니티 시트 "원신 올인원 준종결표 / 이정도면잘키웠다표"를 바탕으로 합니다. 이 저장소에는 시트 데이터를 포함하지 않고, 앱이 공개 시트에서 직접 받아 변환합니다.

성유물 수치와 한국어 이름(`data/`)은 [Genshin Optimizer](https://github.com/frzyc/genshin-optimizer)(MIT)의 데이터에서 옮겼습니다.

## 라이선스
MIT. [LICENSE](LICENSE) 참고
