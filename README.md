# genshin-artifact-judge

원신 성유물 상세 화면을 **읽기만** 해서 보존 / 강화 / 폐기를 판정해 주는 개인용 도구입니다. (개발 중, 판정 엔진 단계)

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

먼저 커뮤니티 시트에서 판정 기준을 받습니다. 시트가 바뀌었을 때 다시 실행하면 바뀐 점을 보여 주고 갱신합니다.

```powershell
.venv\Scripts\python -m gaj.presets --apply
```

성유물 상세 화면이 담긴 이미지를 넣으면 읽고 판정합니다. Windows의 한국어 OCR을 사용합니다. `--json`을 붙이면 자세한 결과를 JSON으로 출력합니다.

```powershell
.venv\Scripts\python -m gaj 화면.png
```

| 판정 | 뜻 |
|---|---|
| 보존 | 남깁니다. `교체`라고 적혀 있으면 지금 누군가 끼고 있어서 두는 것입니다. 더 좋은 것이 새로 나오면 바꾸고 버립니다 |
| 우선 강화 / 강화 | 올려 보고 다시 판정합니다. 끝까지 올렸을 때 남길 만해질 확률을 함께 보여 줍니다 |
| 보류 | 화면을 확실하게 읽지 못했거나, 시트에 아직 없는 새 세트이거나, 재구축해 볼 만한 것입니다 |
| 폐기 | 분해합니다 |

설정은 `user/settings.yaml`에 적습니다. 파일이 없으면 기본값을 씁니다.

```yaml
characters: [라이덴 쇼군, 푸리나]     # 판정에 쓸 캐릭터. 적지 않으면 시트의 모든 캐릭터
constellations: {푸리나: 2}           # 적지 않은 캐릭터는 0돌
strictness: 보수                      # 보수 / 중간 / 과감. 과감할수록 많이 폐기
keep_4star_sets: [교관]               # 4★이어도 판정할 세트
```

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
