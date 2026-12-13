# Stage 02D 검수 기록

## 판정

| 항목 | 결과 | 판정 근거 |
| --- | --- | --- |
| 상태 갱신 뒤 hover 툴팁 유지 | PASS (Qt 자동) | 실제 `_refresh_surfaces()`를 호출해도 popup을 유지하고, 수면 애니메이션 전환 시 현재 설명을 갱신 |
| 500ms hover 표시 및 모든 조작 요소 | PASS (Qt 자동) | `QTest.mouseMove` 경로로 버튼 7개와 크기 슬라이더 1개 확인. `QHelpEvent` 직접 주입 없음 |
| 포커스 비탈취/입력 투과 | PASS (격리 Windows HWND) | popup/컨트롤러 HWND 스타일, 활성/전경 창 유지와 `WindowFromPoint` 대상 조회 |
| Soft Glass 캡슐/버튼 외형 | PASS (offscreen + Windows Qt 위젯 렌더) | 버튼 40×40, 창 높이 58px, 모서리 알파/상태 배경 픽셀 및 native Qt 위젯 캡처 확인 |
| 사용자의 실제 물리 hover/전체 데스크톱 시각 검수 | USER_VERIFICATION_REQUIRED | Computer Use/CUA 없이 실제 포인터와 다른 앱 위 합성을 직접 조작/검수하지 않음 |

Stage 02D는 툴팁을 못 띄운다는 사용자 보고와 각진 표면을 수정했다. Qt/Win32 자동 검사는 통과했지만, 실제 포인터가 사용자의 Windows 데스크톱에서 툴팁을 띄우고 화면에서 올바르게 보이는지는 사용자가 확인해야 한다.

## 원인 분석

### 툴팁 미표시

Stage 02C의 테스트는 `QHelpEvent`를 직접 보내 `QToolTip` 창을 만들었다. 그 테스트는 실제 포인터가 비활성 오버레이 버튼에 들어오는 경로와 500ms 지연을 검사하지 않았다.

컨트롤러 setter인 `set_pet_visible()`, `set_sleeping()`, `set_sleep_available()`, `set_always_on_top()`은 전달값이 기존 값과 같아도 `QToolTip.hideText()`를 호출했다. `DesktopPet._refresh_surfaces()`는 스냅샷을 UI에 반영할 때 해당 setter들을 다시 부른다. refresh가 hover 도중 발생하면 상태는 그대로여도 도움말이 닫히는 동작을 재현했다. `_refresh_surfaces()`가 매 프레임마다 호출되는 것은 아니므로, 이 동작 하나가 최초 미표시 보고의 모든 사례를 설명한다고 단정하지 않는다.

Qt 기본 tooltip은 별도 검증에서 Windows topmost 컨트롤러 위에 표시되고 포커스도 유지했지만, popup의 `WA_TransparentForMouseEvents`는 꺼져 있었다. Qt 기본 hover 타이머도 500ms 동작을 보장하지 않는다. 이를 보완하기 위해 위젯에 실제 진입/이탈 이벤트 필터와 500ms 단발 타이머를 연결하고, 비활성·최상단·입력 투과 플래그를 갖는 Soft Glass QLabel 팝업을 사용한다. 반복 폴링은 추가하지 않았다.

표시 문구가 현재 hover 요소에서 실제로 바뀌면 팝업만 갱신한다. 값이 같은 setter는 아이콘/텍스트를 다시 바꾸거나 팝업을 닫지 않는다. 클릭, 이탈, 접기, 컨트롤러 숨김에서는 timer와 popup을 정리한다.

수면 기능을 지원하지 않는 캐릭터에서는 Qt가 비활성 버튼에 hover 이벤트를 보내지 않는 것을 별도 Qt 이벤트 검사로 확인했다. 비활성 버튼과 같은 위치의 투명 형제 hover 감지 위젯으로 사유 툴팁을 제공하고, 버튼의 비활성 상태와 클릭 불가 동작을 유지했다.

### 각진 캡슐과 버튼 상태

실제 Qt geometry를 계측했다. 컨트롤러 QSS의 `min-width: 0px; min-height: 0px`가 코드의 40×40 고정 버튼 최소값을 덮었다. 실제 버튼은 **27×27px**, 캡슐 높이는 **45px**로 내려갔다. 버튼 `border-radius: 17px`와 캡슐 `border-radius: 25px`가 위젯 높이의 절반보다 커지면서 라운드 배경이 각진 직사각형으로 보였다.

QSS의 최소 크기 덮어쓰기를 없앴다. 기존 코드가 이미 요청하던 40×40px 버튼과 레이아웃 간격을 회복했고, 바깥 캡슐 높이는 **58px**가 됐다. 접힘/펼침 geometry 애니메이션은 수정하지 않았다. offscreen 이미지와 Windows Qt 위젯 렌더에서 캡슐 모서리의 알파가 0이고, 버튼 hover/checked 배경의 코너가 본체 배경과 분리되는 것을 확인했다.

## 핵심 변경

- `desktop_pet/controller.py`: 500ms 단발 hover timer, Enter/Leave/Hover/ToolTip 이벤트 연결, 화면 작업 영역 안에 배치하는 non-activating·input-transparent popup, 값이 바뀐 경우에만 상태 표시 갱신, 수면 비지원 버튼용 투명 hover 감지 위젯. QSS의 크기 충돌 선언 제거.
- `tests/test_controller.py`: 실제 QtTest 마우스 이동 기반 popup 표시, 전체 버튼/슬라이더, 상태 갱신, 애니메이션 문구 변경, 이동/클릭/이탈/숨김/접기, 화면 경계, 캡슐/버튼 픽셀 회귀 검사.
- `tests/test_app_ui_integration.py`: 실제 `DesktopPet._refresh_surfaces()`가 툴팁을 닫지 않는지, 수면 전환 뒤 설명이 바뀌는지 격리 설정으로 검사.
- `scripts/capture_ui_stage02d.py`: hover 이벤트를 직접 주입하지 않는 offscreen 화면 캡처 생성기.
- 기획·아키텍처·UI 명세·품질 게이트·README·AGENTS 문서를 실제 수정/검증 내용에 맞췄다. 신규 런타임 기능, 캐릭터, 의존성은 추가하지 않았다.

## 검증 결과

| 검증 | 결과 | 범위와 제한 |
| --- | --- | --- |
| 전체 unittest | PASS | Windows Python 3.11.2, 프로젝트 `.venv`; **51/51** |
| Qt hover 테스트 | PASS | `QTest.mouseMove`; 500ms 지연, 버튼 7개/슬라이더 1개, 상태 refresh와 sleep 전환, 이탈/클릭/숨김/접기 |
| 수면 미지원 툴팁 | PASS (Qt 자동) | 비활성 버튼 외형/상태를 유지하고 같은 영역의 투명 hover 감지 위젯으로 사유를 표시. 클릭해도 수면 요청 없음 |
| Windows 네이티브 창 상태 | PASS | 격리 Qt 컨트롤러/팝업 HWND에서 `WS_EX_TOPMOST`, `WS_EX_TRANSPARENT`, `WS_EX_NOACTIVATE` 조회. popup의 여러 좌표 `WindowFromPoint` 결과는 popup HWND가 아니었음 |
| 포커스 유지 | PASS | popup 표시 전후 foreground HWND와 `QApplication.activeWindow()` 동일 |
| 위젯 시각 렌더 | PASS | offscreen 캡처와 Windows Qt 플랫폼의 컨트롤러/tooltip window-only `QWidget.grab()`에서 곡률·대비 확인. 전체 화면이나 DWM desktop 캡처는 아님 |
| 컴파일 | PASS | `python -m compileall -q desktop_pet scripts tests` |
| 정적 분석/의존성 감사 | NOT_TESTED | 새 의존성은 추가하지 않았으며, 이번 단계에서 Semgrep/의존성 감사는 재실행하지 않음 |
| 실제 물리 hover 및 아래 앱 클릭 | USER_VERIFICATION_REQUIRED | 자동 Qt 이벤트와 OS hit-test는 실제 손으로 움직이는 포인터/사용 중인 다른 프로그램을 대신하지 않음 |

## 캡처

Stage 02C 캡처가 수정 전 비교 기준이며, 모든 이미지는 개인 데스크톱이 아닌 위젯/Qt offscreen 캡처다.

| 구분 | 파일 |
| --- | --- |
| 수정 전 접힘 | `artifacts/stage-02c/controller-collapsed.png` |
| 수정 전 펼침 | `artifacts/stage-02c/controller-expanded.png` |
| 수정 후 접힘 | `artifacts/stage-02d/controller-collapsed.png` |
| 수정 후 펼침 | `artifacts/stage-02d/controller-expanded.png` |
| 수정 후 hover 상태 | `artifacts/stage-02d/controller-hovered.png` |
| 수정 후 tooltip popup | `artifacts/stage-02d/controller-tooltip.png` |
| Windows Qt 컨트롤러 렌더 | `artifacts/stage-02d/controller-windows-render.png` |
| Windows Qt tooltip 렌더 | `artifacts/stage-02d/tooltip-windows-render.png` |

캡처와 검사 산출물은 `.gitignore` 적용 경로에 있고 GitHub에는 업로드하지 않는다.

## 사용자 확인 순서

프로젝트 폴더에서 `run.bat`을 실행한 뒤 컨트롤러 각 아이콘과 크기 슬라이더 위에 약 0.5초 올려 설명이 표시되는지 확인한다. 포인터를 다른 버튼으로 옮기고, 버튼을 클릭하고, 컨트롤러를 접었다 펴서 설명이 갱신/닫히는지 본다. 밝은 캡슐과 hover/선택 배경이 둥글게 보이는지 확인하고, tooltip이 다른 프로그램의 포인터 입력을 막지 않는지 확인한다.

실제 hover가 다시 누락되거나 화면에서 잘리면 해당 버튼 이름, 펼침/접힘 상태와 화면 가장자리 위치를 알려 달라. DPI 배율/다중 모니터/전체 화면 환경은 이번 단계에서 별도로 확인하지 않았다.
