# Stage 02C 검수 보고서

## 판정 요약

- 컨트롤러 접기/펼치기 원인 수정: **PASS (Qt 재현 및 반복 검사)**
- 동적 툴팁 표시/문구/포커스 유지: **PASS (Qt 이벤트)**; 물리 hover는 **USER_VERIFICATION_REQUIRED**
- 항상 위 기본값과 명시적 사용자 선택 보존: **PASS (설정 자동 검사 및 격리 Win32 검사)**
- 관리창 사용 중 컨트롤러 일시 숨김/복원: **PASS (Qt 통합 검사 및 격리 런타임 상태 조회)**
- 관리창 Soft Glass 개선: **PASS (Qt offscreen 캡처 시각 점검)**
- 실제 Chrome/Explorer 등 위에서 장시간 보이는지, 마우스 입력이 통과하는지: **USER_VERIFICATION_REQUIRED**
- Stage 03 행동 엔진: 이번 단계에서는 구현하지 않음

## 접힘/펼침 근본 원인

수정 전 Qt 위젯에서 `expanded_area`를 숨긴 직후 레이아웃이 다시 계산되기 전에 `adjustSize()`/크기 힌트를 읽어 접힌 목표 폭이 이전 펼침 레이아웃에 묶이는 문제를 재현했다. 동기식 접기 후 실제 폭은 **596px**인데 `sizeHint()`는 **276px**였다.

빠르게 접기/펼치기를 되돌리면 이전 `QPropertyAnimation`도 계속 geometry를 변경했다. 마지막 논리 상태가 `expanded=False`인데 화면 폭은 **682px**인 경우를 재현했다. 버튼 가시성만 바꾸고 캡슐 폭을 갱신하지 못한 것이 긴 빈 공간의 직접 원인이었다.

수정은 레이아웃 `invalidate()/activate()` 뒤 목표 크기를 읽고, 전체 창 geometry를 전환하는 방식이다. 새 전환이 시작되면 이전 애니메이션을 정지하고 증가하는 serial이 일치하는 완료 콜백만 허용한다. 수정 후 offscreen 캡처에서 접힘/펼침은 각각 **163×48px**, **481×48px**이며, 40회 연속 입력과 애니메이션 중단 후 마지막 상태의 폭/가시 버튼이 일치한다. 화면 우측 경계 테스트도 통과했다.

## 변경 사항

- `desktop_pet/controller.py`: 크기 계산 순서, geometry 애니메이션 수명/중단, 우측 확장 기준점, 화면 작업 영역 제한, 접힘/펼침 chevron, 캐릭터 이름 말줄임/툴팁, 이름 영역 드래그, 동적 툴팁, checked/hover/pressed/focus 상태를 정리했다.
- `desktop_pet/app.py`, `desktop_pet/state.py`: 컨트롤러 사용자 표시 의도, 실제 `isVisible()`, 관리창 때문에 일시 숨김 상태를 각각 분리했다. 이 일시 상태는 설정에 저장하지 않는다. 관리창 활성/최소화/비활성/닫힘에 맞춰 표시를 복원한다.
- `desktop_pet/animation.py`, `desktop_pet/manager_window.py`: 공개 `frameIndexChanged(int)` 신호로 읽기 전용 프레임 강조를 연결하고, 미리보기 player의 수명은 실제 펫 player와 분리했다.
- `desktop_pet/manager_window.py`, `desktop_pet/ui_theme.py`: 카드/배경 대비, 좌측 정렬된 사이드바, SoftSwitch, 제한된 설정 필드 폭, 220–340px 반응형 캐릭터 카드, 프레임 썸네일 레일, 친숙한 행동 문구와 현재 상태 표시를 다듬었다. 지원되지 않는 패키지/미래 기능은 비활성 상태를 유지한다. 최소 창 크기는 880×580이다.
- `assets/ui/icons/arrow-left.svg`: Stage 02A에서 보존된 Lucide 아이콘을 라이선스 고지와 함께 재사용했다.
- `scripts/capture_ui_stage02c.py`: offscreen 확인 캡처 9개 생성기.
- `tests/`: 기존 28개에서 43개로 확장했다. 컨트롤러 실제 geometry/40회 반복/중단/경계/툴팁, 관리창 임시 숨김·복원, 외부 설정 초안, 반응형 카드, 프레임 신호, SoftSwitch 눌림/선택 렌더링, 새 기본값/기존 설정 보존을 검사한다.

Stage 02A 원본 디자인은 수정하지 않았다. 기존 Stage 01 엔진, 외부 캐릭터 데이터 경계, 설정 저장 형식을 유지했다. 새 설치 기본 `always_on_top=True`는 이미 기준 코드에 있었으므로 기본값 코드를 중복 변경하지 않았고, 명시적으로 저장된 `false`가 유지되는 테스트만 추가했다.

## 실제 Windows 상태 검사

Windows 11에서 임시 `%APPDATA%`를 사용하는 격리 Qt 프로세스를 열어 HWND와 상태를 조회했다. 사용자의 실제 설정 파일은 읽거나 저장하지 않았다. 창 표시 전에 기록한 포그라운드 HWND는 펫/컨트롤러 표시와 종료 후에도 같았다.

| 창 상태 | `WS_EX_TOPMOST` | `WS_EX_LAYERED` | `WS_EX_NOACTIVATE` | `WS_EX_TOOLWINDOW` | `IsWindowVisible` |
| --- | --- | --- | --- | --- | --- |
| 펫 표시, 기본값 | 켜짐 | 켜짐 | 켜짐 | 켜짐 | 참 |
| 항상 위 끔 | 꺼짐 | 켜짐 | 켜짐 | 켜짐 | 참 |
| 다시 켬 | 켜짐 | 켜짐 | 켜짐 | 켜짐 | 참 |

최상단 전환 동안 HWND는 유지됐다. 펫 숨김은 실제 Win32 가시성을 끄고 animation player를 pause했고, 다시 표시하면 재개했다. 임시 관리창 상태에서 `controller_visible=false`, `controller_temporarily_hidden=true`, 저장할 사용자 의도 `true`를 별도로 확인했고, 상태 해제 뒤 컨트롤러가 복원됐다.

이 검사는 창 스타일과 런타임 상태를 확인한 것이다. Chrome/Explorer 위의 실제 지속 표시, 투명 픽셀 click-through, 물리 드래그/클릭/툴팁, 트레이 및 Ctrl+Alt+P를 검증한 것은 아니다.

## 자동화 및 시각 결과

- `unittest`: **43/43 PASS**
- `compileall`: **PASS** (`desktop_pet`, `scripts`)
- Qt 툴팁 이벤트: **PASS**. `QHelpEvent`에서 `QToolTip` 실제 팝업과 동적 텍스트를 확인했고 active window가 바뀌지 않았다. 클릭 시 툴팁을 닫았다. 물리 hover 지연, 이탈, 화면 가장자리 배치는 사용자 확인 필요.
- offscreen 캡처 9개: **PASS**, 실제 Qt UI를 이미지로 확인했다. 프레임 썸네일 라벨이 잘리던 초기 캡처를 발견해 크기를 보정했다.

캡처는 로컬 무시 경로 `artifacts/stage-02c/`에 있으며 GitHub에 올리지 않는다.

| 화면 | 경로 |
| --- | --- |
| 컨트롤러 접힘 | `artifacts/stage-02c/controller-collapsed.png` |
| 컨트롤러 펼침 | `artifacts/stage-02c/controller-expanded.png` |
| 툴팁 | `artifacts/stage-02c/controller-tooltip.png` |
| 퀵 메뉴 | `artifacts/stage-02c/quick-menu.png` |
| 동반자 | `artifacts/stage-02c/manager-overview.png` |
| 캐릭터 라이브러리 | `artifacts/stage-02c/manager-pets.png` |
| 애니메이션 인스펙터 | `artifacts/stage-02c/manager-animations.png` |
| 상황별 행동 | `artifacts/stage-02c/manager-behavior.png` |
| 설정 | `artifacts/stage-02c/manager-settings.png` |

## 성능 측정

Windows Python 3.11.2/PySide6 6.12.1 Qt runtime, 임시 프로필, 측정 앱 프로세스 1개, 16개 논리 프로세서를 사용했다. 각 상태를 15.2–15.3초 동안 초당 샘플했다. 전체 CPU는 머신 전체 기준이며 단일 코어 환산은 별도로 표시한다. PS 측정 도우미 프로세스는 앱 프로세스 수와 값에서 제외했다. 실행은 `python.exe` harness이며 제품의 `pythonw.exe` 실행기와 console subsystem 차이가 소량 있을 수 있다.

| 상태 | 전체 CPU % | 단일 코어 환산 % | Working Set 평균 / 최대 MiB | Private Bytes 평균 / 최대 MiB |
| --- | ---: | ---: | ---: | ---: |
| 펫 표시, 컨트롤러 숨김 | 0.000 | 0.00 | 117.22 / 117.25 | 88.86 / 88.88 |
| 펫/컨트롤러 모두 숨김 | 0.000 | 0.00 | 117.30 / 117.31 | 88.88 / 88.88 |
| 컨트롤러만 표시 | 0.000 | 0.00 | 118.10 / 118.12 | 89.19 / 89.22 |
| 펫과 컨트롤러 표시 | 0.000 | 0.00 | 118.11 / 118.18 | 89.18 / 89.22 |
| 애니메이션 일시정지 | 0.000 | 0.00 | 117.96 / 117.96 | 89.10 / 89.10 |
| 관리창 표시 | 0.000 | 0.00 | 132.40 / 132.40 | 99.40 / 99.40 |
| 미리보기 재생 | 0.000 | 0.00 | 141.08 / 142.89 | 108.18 / 109.81 |
| 미리보기 정지/페이지 이탈 후 | 0.000 | 0.00 | 140.44 / 142.01 | 109.96 / 109.99 |
| 접기/펼치기 스트레스, 38회 입력 | 0.409 | 6.54 | 132.00 / 134.33 | 105.90 / 106.05 |

안정 상태 CPU는 측정 스크립트의 소수점 정밀도에서 0으로 반올림됐다. 이를 실제 CPU 사용이 절대 0이라는 뜻으로 해석하지 않는다. 미리보기 종료 뒤 CPU는 측정 정밀도 내에서 낮았지만 Working Set/Private Bytes가 즉시 내려가지는 않았다. 이 한 번의 런타임 프로파일은 반복 개폐에서 메모리 누수가 없다는 증거가 아니다. Stage 01.5와 조건이 달라 직접 비교하지 않는다. 원시 상태별 값은 로컬 `artifacts/stage-02c/performance/summary.json`에 남겨 두었다.

## 보안 및 호환성

- 캐릭터 JSON 경로/크기 제한, 선언형 처리, 사용자 설정 원자 저장 코드는 이번 변경에서 완화하지 않았다.
- 설정 통합 테스트는 임시 파일을 사용했다. 실제 `%APPDATA%` 설정을 초기화하지 않았다.
- 새 아이콘은 이미 저장소에 포함된 Lucide 아이콘 세트와 같은 라이선스 고지를 따른다.
- `.petpack`, 키보드 내용 감지, 행동 엔진, 다중 펫과 새 렌더러는 구현하지 않았다.
- 전체 화면/안티치트, 다중 모니터, 음수 좌표, 다른 DPI 배율, 물리 입력은 미검증이다.

- Static analysis: Semgrep 1.182.1 with p/python and p/security-audit scanned desktop_pet, tests, and scripts (35 files), 0 findings.
- Secret scan: Gitleaks 8.30.1 scanned changed source, docs, tests, assets, and scripts, 0 findings. After the Stage 02C commit, it scanned the three commits since `origin/main` (~361.5 KB), also 0 findings.
- Dependency audit: NOT_TESTED because pip and pip-audit are absent from the project environment; no dependencies were added.

## 사용자 확인 필요

프로젝트 폴더에서 `run.bat`을 실행한 뒤 다음을 실제로 확인한다.

1. 펫이 바탕화면과 Chrome/파일 탐색기 등 일반 창 위에서 계속 보이고, 창 전환 중 사라지지 않는지 확인한다.
2. 펫의 투명한 부분 위에서 아래 창을 클릭할 수 있는지, 펫 몸체는 클릭·드래그되는지 확인한다.
3. 컨트롤러를 접었다 펼쳐 캡슐 폭과 화살표가 바뀌는지 본다. 전환 도중 연속 클릭 후에도 마지막 상태로 끝나는지 확인한다.
4. 각 컨트롤러 버튼과 크기 슬라이더에 0.5초 정도 포인터를 올리고 설명이 나타나는지, 포인터를 떼거나 클릭하면 없어지는지 확인한다.
5. 관리창을 열면 컨트롤러가 관리창을 가리지 않고, 관리창 최소화·닫기·다른 앱 전환 후 기존 사용자 표시 상태로 돌아오는지 확인한다.
6. 항상 위를 껐다 켠 뒤 펫 숨김/표시와 별개로 작동하는지 확인하고, 재실행 뒤 사용자 선택이 유지되는지 확인한다.
7. `Ctrl+Alt+P`와 트레이의 표시/숨김, 컨트롤러 표시/숨김, 프로그램 종료를 확인한다.

현재 작업 브랜치의 변경을 사용자가 확인하기 전까지 Stage 02C의 실제 사용 승인과 Stage 03 착수는 보류한다.
