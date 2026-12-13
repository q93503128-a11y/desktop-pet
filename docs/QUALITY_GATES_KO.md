# DesktopPet 품질 게이트

PASS는 수행한 검증의 결과다. `NOT_TESTED`와 `USER_VERIFICATION_REQUIRED`는 미통과/미검증 상태로 그대로 보고한다. Stage 02B 변경 전 기준은 Python 3.11.2, PySide6 Essentials 6.12.1, `unittest` 21개 통과였다. Stage 02B는 28개, Stage 02C는 43개, Stage 02D는 51개 자동 테스트를 확인했다.

## 기능/회귀 테스트

| 영역 | 통과 기준 | Stage 02C 확인 방법 |
| --- | --- | --- |
| 기존 핵심 테스트 | 기존 animation/character/config/hotkey/window/controller 테스트 유지 | `\.venv\Scripts\python.exe -m unittest discover -s tests -v` |
| Controller | toggle, size, always-on-top, sleep, manager, hide, quit signal가 정확히 발행되고 visual state가 snapshot과 일치 | Qt offscreen QTest/QSignalSpy |
| ManagerWindow | 모든 page 전환, state render, close=hide, keyboard focus, 최소 크기/스크롤 | 페이지 전환/close=hide/최소 크기/스크롤 자동 테스트, 5화면 캡처. 키보드 탐색은 NOT_TESTED |
| Settings | 유효한 hotkey 적용 성공, 충돌 시 기존 상태 보존, 취소 시 draft rollback, 저장 round-trip | 격리 `SettingsStore`/fake hotkey 자동 테스트 통과 |
| Quick menu | 지원된 action만 동작, 미지원 action disabled, action 실행 후 snapshot 동기화 | 표시/숨김 요청 자동 테스트 통과; 나머지 동작은 앱 연결 코드 점검 |
| Character | 현재 카탈로그 선택, 손상/누락 preview 처리, 외부 데이터 코드 실행 없음 | 기존 테스트 및 추가 카탈로그 테스트 |
| Animation inspector | 비공개 player 인덱스 미사용, 미리보기 분리, page hide/close 때 timer 정지 | offscreen QTimer/preview 테스트 |
| Behavior page | 실제 trigger/source/condition 지원만 현재로 표시, 미래 기능 disabled | 현재 입력 경로 렌더링 및 미래 액션 비활성 자동 테스트 통과 |
| Exit/resource lifecycle | manager/preview/player/hotkey/tray/server 종료 정리 | fake integration + 격리 시작/종료 |
| Static/source | compileall, diff check, secret scan, dependency audit 결과 기록 | 아래 Stage 02B 기록 |
| Controller collapse | 실제 창 크기/가시 버튼/레이아웃이 접힘 상태와 일치, 마지막 입력으로 완료 | 접기/펼치기, 40회 반복/중단, 우측 경계 Qt 테스트 |
| Controller tooltips | 동적 텍스트 표시, 이탈/클릭/숨김 때 정리, focus 비탈취 | QHelpEvent가 실제 QToolTip 창을 만들고 문구/active window를 검사; 물리 hover는 별도 |
| Manager/controller | 관리창 사용 중 controller 실제 창만 일시 숨김, 사용자 설정 불변·복원 | Qt 활성/비활성/최소화 이벤트와 통합 시나리오 자동 테스트 |

## 창·호환성 검증

| 구역 | 상태 기준 |
| --- | --- |
| Windows 11 transparent overlay/topmost/non-activate | real app 창 증거와 기존 stage 01.5 결과를 분리해 기록 |
| 바탕화면/Explorer/Chrome/window switch | 사람이 여러 번 전환해 지속 표시를 확인해야 PASS |
| 트레이 실제 click, global hotkey 실제 입력 | 자동 등록/Qt test와 실제 데스크톱 조작을 구분 |
| 투명 픽셀 click-through와 캐릭터 hit-test | 실제 input hit-test가 필요; offscreen capture만으로 PASS 금지 |
| 100/125/150% DPI, 모니터 add/remove, negative-coordinate monitor | 해당 실제 설정을 확인하지 않으면 NOT_TESTED |
| exclusive fullscreen / secure desktop / anti-cheat | 보장하지 않는다. 일반 오버레이 지원과 구분 |
| CPU/RAM | 상태, 샘플 주기, 프로세스 수, 전체/논리 CPU 계산법, 평균/최대 Working Set/Private Bytes를 따로 기록 |

## 데이터/보안

- manifest path traversal, JSON size, clip/frame count, image pixels, corrupt image를 기존 제한 안에서 처리한다.
- 행동/캐릭터 데이터는 선언형으로만 읽는다. Python/JS/shell/OS 명령 실행 경로가 없다.
- `.petpack`은 현재 미구현이다. 이 단계에서 ZIP import를 추가하거나 안전하다고 보고하지 않는다.
- 사용자 설정은 기본 `%APPDATA%` 경로에 저장하고 사용자 실제 파일은 테스트하지 않는다. 테스트는 임시 저장 경로를 사용한다.
- UI 캡처에는 사용자 화면/계정 정보가 없다. 자동 생성 화면과 실제 데스크톱 캡처를 구분한다.

## 증거 기록 형식

각 결과는 `PASS`, `FAIL`, `NOT_TESTED`, `USER_VERIFICATION_REQUIRED` 중 하나로 표기하고, 명령·실행 환경·출력 경로·제약을 기록한다. 테스트 통과가 실제 창 동작이나 사람이 확인한 시각 품질을 대체하지 않는다.

## Stage 02B 검증 기록

| 항목 | 결과 | 증거/제약 |
| --- | --- | --- |
| 자동 회귀 | PASS | Windows Python 3.11.2, `.venv`; `python -m unittest discover -s tests -v`; 28/28 |
| 컴파일 | PASS | `python -m compileall -q desktop_pet tests scripts` |
| 공백/패치 검사 | PASS | `git diff --check` |
| 정적 분석 | PASS | Semgrep `p/python` + `p/security-audit`; findings 없음 |
| 비밀정보 스캔 | PASS (공개 대상) | Gitleaks Git 이력 3 commits, `desktop_pet/`, `docs/`, `tests/`, `assets/ui/`, `scripts/`에서 findings 없음. 전체 디렉터리 1차 스캔은 기존 `design/stage-02a/.tmp-render-profile/`의 무시 대상 Chrome 프로필에서만 10건을 보고함. `design/stage-02a/.gitignore`에 제외됨, 추적되지 않음. 공개 대상에서 제외 |
| 의존성 취약점 감사 | NOT_TESTED | 이 환경에 `pip-audit`가 없음; 새 도구/의존성을 설치하지 않음 |
| UI 캡처 | PASS (offscreen) | `scripts/capture_ui_stage02b.py`, `artifacts/stage-02b/` PNG 8개. Stage 02A PNG와 실제 화면 코드의 색/간격/정보 구조를 대조함. OS 창 합성 캡처 아님 |
| 실제 Windows 창/입력/트레이/전역 단축키 | USER_VERIFICATION_REQUIRED | Computer Use는 사용하지 않음. 실제 마우스·키보드·데스크톱 전환 테스트 미실행 |
| DPI/다중 모니터/전체 화면/게임·안티치트 | NOT_TESTED | 현재 데스크톱 구성 변경 없이 확인하지 않음 |
| CPU/RAM | NOT_TESTED | 오프스크린 테스트를 실사용 성능 측정으로 간주하지 않음 |

## Stage 02C 검증 기록

| 항목 | 결과 | 증거/제약 |
| --- | --- | --- |
| 자동 회귀 | PASS | Windows Python 3.11.2, 프로젝트 `.venv`; `python -m unittest discover -s tests -v`; 43/43 |
| 컴파일 | PASS | `python -m compileall -q desktop_pet scripts` |
| 컨트롤러 크기 전환 | PASS (Qt 자동) | 레이아웃 invalidate/activate 후 실제 `sizeHint`; 접힘 폭 163px, 펼침 481px offscreen, 연속 40회 및 중단 시 마지막 상태/버튼 가시성 일치 |
| 툴팁 | PASS (Qt 자동) | `QHelpEvent`가 실제 `qtooltip_label`을 표시하고 동적 문구를 검증; `activeWindow` 유지, 클릭 시 닫힘. 물리 hover 지연/이탈/화면 경계는 USER_VERIFICATION_REQUIRED |
| 관리창/컨트롤러 상태 | PASS (Qt 자동) | 사용자 표시 의도와 `isVisible()`/일시 숨김 snapshot 구분, 관리창 닫기·최소화·비활성 복원 및 원래 숨김 보존 테스트 |
| Windows HWND | PASS (격리 런타임) | 임시 APPDATA로 Qt 앱 실행. Win32에서 펫의 `WS_EX_TOPMOST`, `WS_EX_LAYERED`, `WS_EX_NOACTIVATE`, `WS_EX_TOOLWINDOW`, `IsWindowVisible` 확인. 최상단 off/on이 `WS_EX_TOPMOST` 1/0/1로 변경됐고 HWND는 유지. 포그라운드 HWND는 표시/종료 전후 동일. 사용자의 설정 파일을 읽거나 저장하지 않음 |
| 투명 픽셀 실제 click-through | NOT_TESTED | HWND layered 상태만으로 마우스 입력 통과를 증명하지 않음 |
| UI 캡처 및 시각 점검 | PASS (offscreen) | `scripts/capture_ui_stage02c.py`; 컨트롤러 접힘/펼침/툴팁, 퀵 메뉴, 관리창 5페이지, 총 9개. 화면 잘림·애니메이션 프레임 라벨·간격을 확인함. 실제 데스크톱 합성 캡처가 아님 |
| 실제 Chrome/Explorer/다른 창 위 시각 확인 | USER_VERIFICATION_REQUIRED | 포그라운드 창 보존과 TOPMOST 스타일만 검사. 사용자가 실제로 창 전환 후 지속 표시/입력 통과를 확인해야 함 |
| 트레이/전역 단축키/물리 버튼 입력 | USER_VERIFICATION_REQUIRED | 격리 런타임에서는 전역 핫키를 등록하지 않음; 실제 트레이/키/hover/drag 검수 대기 |
| DPI/다중 모니터/전체 화면/게임·안티치트 | NOT_TESTED | 이번 Win32 프로브는 단일 물리 디스플레이만 확인. 여러 배율, 음수 좌표, 전체 화면/안티치트는 보장하지 않음 |
| CPU/RAM | PASS (15초 샘플) | 각 상태에서 앱 프로세스 1개를 초당 샘플. 전체 CPU는 16개 논리 프로세서 기준, 단일 코어 환산도 함께 저장. 안정 상태 값은 도구의 소수점 정밀도에서 0.00%/0.000%; 수치는 아래 보고서 참조. 프로파일러 PowerShell은 앱 프로세스 수에서 제외 |
| 프로세스 종료 | PASS (격리 런타임) | 프로파일러 종료 뒤 DesktopPet 테스트 프로세스가 남지 않음. tray/서버/창 종료 경로를 호출함 |
| 공백/패치 검사 | PASS | `git diff --check` |
| 정적 분석 | PASS | Semgrep 1.182.1, `p/python` + `p/security-audit`, `desktop_pet tests scripts`, 35 files, findings 0 |
| 비밀정보(변경 파일) | PASS | Gitleaks 8.30.1, AGENTS/README/desktop_pet/docs/tests/assets/ui/scripts, findings 0. Stage02C 보고서에 포함된 개인 절대 경로 없음 |
| 비밀정보(커밋 이력) | PASS | Gitleaks 8.30.1이 `origin/main` 이후 Stage 02A/02B/02C 3개 커밋 약 361.5 KB를 검사해 0건을 보고했다. |
| 의존성 취약점 감사 | NOT_TESTED | 프로젝트 `.venv`에 `pip`/`pip-audit`가 없어 수행하지 않음. 새 의존성은 추가하지 않았다. |

## Stage 02D 검증 기록

| 항목 | 결과 | 증거/제약 |
| --- | --- | --- |
| 전체 자동 회귀 | PASS | Windows Python 3.11.2, 프로젝트 `.venv`; `python -m unittest discover -s tests -v`; 51/51 |
| 컴파일 | PASS | `python -m compileall -q desktop_pet scripts tests` |
| hover 경로 | PASS (Qt 자동) | 직접 `QHelpEvent`를 보내지 않고 `QTest.mouseMove` 후 500ms 단발 타이머로 팝업을 검사. 버튼 7개와 크기 슬라이더 1개를 모두 순회 |
| 지원하지 않는 수면 상태 | PASS (Qt 자동) | 버튼의 비활성 상태를 유지하고 투명 hover 대상에서 사유 툴팁을 표시. 클릭 시 수면 요청 신호가 발생하지 않음을 확인 |
| hover 중 상태 갱신 | PASS (Qt 자동) | 동일 상태 setter 반복 호출 후 툴팁이 남고, 수면/최상단 값이 바뀌면 현재 문구만 갱신됨 |
| 클릭/이탈/숨김/접기 및 화면 경계 | PASS (Qt 자동) | 닫힘, 마지막 화면 작업 영역 내 위치, 전환 후 팝업/타이머 정리 검사 |
| 툴팁 포커스/입력 투과 | PASS (Windows 격리 HWND) | popup의 `WS_EX_TOPMOST`, `WS_EX_TRANSPARENT`, `WS_EX_NOACTIVATE` 및 Qt 입력 투과 플래그 확인. 여러 popup 지점의 `WindowFromPoint`가 tooltip HWND를 반환하지 않았고, 전경 HWND/활성 창은 바뀌지 않음. 실제 물리 마우스는 미사용 |
| 둥근 렌더링 | PASS (offscreen + Windows Qt widget render) | 버튼 실제 40×40, 컨트롤러 높이 58px, 모서리 alpha 및 버튼 상태 색상 픽셀 확인. Windows Qt 위젯 캡처에서도 캡슐/팝업 모양 확인 |
| 전체 Windows 데스크톱 합성/물리 hover | USER_VERIFICATION_REQUIRED | HWND/Win32 hit-test와 위젯 캡처는 전체 데스크톱 합성 화면이나 실제 포인터 동작을 대신하지 않음 |
| 캡처 | PASS (offscreen/Qt widget) | `scripts/capture_ui_stage02d.py`; 접힘, 펼침, hover, tooltip, 선택 해제 5개. `artifacts/stage-02d/`에만 저장, 공개 저장소에 미포함 |
| 정적 검사/의존성 감사 | NOT_TESTED | 이번 수정에서 새 의존성은 추가하지 않음. Semgrep/의존성 취약점 검사는 다시 실행하지 않음 |
