# Stage 02B 구현 인수인계

## 현재 기준

- 작업 브랜치: `codex/stage-02b-ui-implementation`
- 기준은 Stage 02A Soft Glass 산출물이며, 원본 `design/stage-02a/`는 수정하지 않았다.
- 앱은 Python 3.11/PySide6 Qt Widgets를 유지한다. 새 UI는 엔진을 대체하지 않는다.
- UI 상태의 조립·명령 실행자는 `DesktopPet`이다. `AppSnapshot`은 표시용 읽기 전용 값이며, 위젯은 의도를 signal로 전달한다.

## 연결 구조

| 화면/책임 | 코드 | 실제 연결 |
| --- | --- | --- |
| 플로팅 컨트롤러 | `desktop_pet/controller.py` | 펫 표시, 크기, 수면, topmost, 관리창, 컨트롤러 숨김, 종료를 앱 명령에 전달 |
| 펫 우클릭 메뉴 | `desktop_pet/quick_menu.py`, `desktop_pet/pet_window.py` | 최신 snapshot으로 숨김/수면/크기/재생/topmost/캐릭터/관리창 명령 구성 |
| 통합 관리창 | `desktop_pet/manager_window.py` | 동반자, 캐릭터, 애니메이션, 상황별 행동, 설정 페이지 |
| 상태와 스타일 | `desktop_pet/state.py`, `desktop_pet/ui_theme.py`, `assets/ui/icons/` | frozen snapshot, 로컬 SVG, 색/타이포/공통 컴포넌트 |
| 앱 조립/영속화 | `desktop_pet/app.py`, `desktop_pet/config.py` | 실제 창·플레이어 상태를 읽고 설정 변경을 검증/저장 |

## 의도적으로 비활성화한 기능

- 캐릭터 가져오기/내보내기, 복제·삭제·제작은 패키지/관리 기능이 없다.
- 프레임을 수정하지 않는다. 애니메이션 페이지는 목록, 별도 미리보기, 재생 메타데이터와 현재 캐릭터 파일 검사만 제공한다.
- 행동 페이지는 현재 manifest trigger/condition과 입력 경로 상태를 읽기 전용으로 보여준다. 랜덤/확률, 프로그램/키 이벤트, 체인/분기/반복/지연, 쿨다운, 시선 추적은 Stage 03 이후다.
- 자동 실행과 유휴 상태 설정은 구현이 없어 비활성이다.

## 다음 엔진 경계

Stage 03은 UI event handler에 타이머와 조건 분기를 추가하기보다 하나의 `BehaviorScheduler`를 새 서비스로 두는 방향이 적절하다. 제안 계약은 검증된 data-only event/context 입력, 취소 가능한 scheduling, priority/cooldown/interrupt/sequence/branch 정책, `AnimationPlayer` 명령, 완료/fallback 이벤트다. 프로그램 감지는 process metadata만 로컬에서 사용하고, 키보드는 등록 조합 중심으로 제한하며 입력 문장/비밀번호는 수집하지 않는다. UI는 scheduler에 직접 결합하지 않고, 검증된 rule snapshot과 명령 signal을 통해 연결한다.

캐릭터 runtime과 렌더러는 현재 `AnimationPlayer.frameChanged(QImage)` → `PetWindow.set_frame()` 경로다. 두 번째 렌더러가 필요해질 때 capability, 입력 hit-test, 크기/비율, pause/dispose 및 자원 상한을 가진 계약을 먼저 정한 다음 이미지 렌더러를 adapter로 옮긴다. 현재 Stage 02B에서는 이를 구현하지 않았다.

## 검증 및 사용자 확인

- 자동: `unittest` 28/28, `compileall`, `git diff --check`, Semgrep 통과.
- 비밀정보: 공개 대상 코드/문서/테스트/자산/스크립트와 3개 커밋 이력은 Gitleaks 결과 없음. 무시된 로컬 Chrome 렌더 프로필은 Git 추적 대상이 아니다.
- 화면: Qt offscreen 캡처 8개가 `artifacts/stage-02b/`에 있다. 실제 Windows 창/입력 증거는 아니다.
- 실제 바탕화면, 마우스 hit-test, 트레이, 전역 단축키, DPI, 다중 모니터와 CPU/RAM은 검증되지 않았다.

먼저 [품질 게이트](QUALITY_GATES_KO.md)와 [UI 구현 명세](UI_IMPLEMENTATION_SPEC_KO.md)를 읽고 실제 Windows 검수 결과를 업데이트한다. 이후 [제품 기획](PRODUCT_PLAN_KO.md)의 Stage 03 요구사항과 [아키텍처](ARCHITECTURE_KO.md)의 scheduler/renderer 경계를 함께 따른다.
