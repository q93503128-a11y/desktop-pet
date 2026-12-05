# DesktopPet 품질 게이트

PASS는 수행한 검증의 결과다. `NOT_TESTED`와 `USER_VERIFICATION_REQUIRED`는 미통과/미검증 상태로 그대로 보고한다. Stage 02B 변경 전 기준은 Python 3.11.2, PySide6 Essentials 6.12.1, `unittest` 21개 통과였다. 변경 후 자동 회귀는 28개 테스트로 확인했다.

## 기능/회귀 테스트

| 영역 | 통과 기준 | Stage 02B 확인 방법 |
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

## 창·호환성 검증

| 구역 | 상태 기준 |
| --- | --- |
| Windows 11 transparent overlay/topmost/non-activate | real app 창 증거와 기존 stage 01.5 결과를 분리해 기록 |
| 바탕화면/Explorer/Chrome/window switch | 사람이 여러 번 전환해 지속 표시를 확인해야 PASS |
| 트레이 실제 click, global hotkey 실제 입력 | 자동 등록/Qt test와 실제 데스크톱 조작을 구분 |
| 투명 픽셀 click-through와 캐릭터 hit-test | 실제 input hit-test가 필요; offscreen capture만으로 PASS 금지 |
| 100/125/150% DPI, 모니터 add/remove, negative-coordinate monitor | 해당 실제 설정을 확인하지 않으면 NOT_TESTED |
| exclusive fullscreen / secure desktop / anti-cheat | 보장하지 않는다. 일반 오버레이 지원과 구분 |
| CPU/RAM | 상태, 샘플 주기, 프로세스 수, 전체/논리 CPU 계산법, 평균/최대 RSS/private bytes를 따로 기록 |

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
