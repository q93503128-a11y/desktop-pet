# DesktopPet 프로젝트 규칙

## 작업 시작

1. `q93503128-a11y/dev-playbook`의 최신 `main`과 `README.md`, `rules/global.md`, `rules/development.md`, `knowledge/verified.md`, `lessons/learned.md`, 관련 `templates/prompts.md`, `tools/README.md`를 확인한다. 기준이 바뀌었으면 새 기준을 적용하고 확인 SHA를 기록한다.
2. `docs/PRODUCT_PLAN_KO.md`, `docs/ARCHITECTURE_KO.md`, `docs/QUALITY_GATES_KO.md`, 현재 단계 명세와 `README_KO.md`를 읽는다.
3. 실제 Git 상태와 테스트를 기억/이전 보고서보다 우선한다. Stage 02A 디자인은 `design/stage-02a/`에 보존한다.

## 변경 규칙

- 사용자가 승인하지 않은 미래 기능을 구현하지 않는다. `PLANNED`/`DEFERRED` UI는 비활성화하고 정확한 안내를 제공한다.
- 기존 Stage 01 overlay, non-activation, topmost, tray, global hotkey, single-instance, image caching, atomic settings와 error recovery를 보존한다.
- Qt Widgets/PySide6 구조를 유지한다. UI는 app/engine intent를 signal로 요청하고 읽기 전용 snapshot으로 표시한다. UI에서 `AnimationPlayer` private state를 직접 변경하지 않는다.
- 현재 지원과 미래 기능의 조건·상태·사용자 키/프로세스 개인정보 경계를 문서와 UI에서 구분한다. 일반 키 입력 문장/비밀번호를 수집하지 않는다.
- 캐릭터 JSON/이미지는 데이터로만 취급한다. 외부 데이터에서 Python/JavaScript/OS command를 실행하지 않는다. ZIP package는 승인/설계 이전에 구현하지 않는다.
- 기본 디자인은 승인된 Soft Glass A다. 기본 컨트롤러 light, 보조 dark, medium glass, 여유 있는 레이아웃을 유지한다. 일반 기본 Qt 회색 UI로 되돌리지 않는다.
- 개인 설정, 사용자 경로, 로컬 로그, 화면 캡처, `.venv`, 캐시와 산출물을 저장소에 커밋하지 않는다. `git add -A`, reset --hard, clean -fd, force push는 금지한다.
- `main`에 직접 커밋/병합하지 않는다. 단계 작업은 `codex/` 브랜치에 커밋한다. 원격 push는 현재 사용자의 단계별 지시가 있을 때만 수행한다.
- 테스트/컴파일/캡처를 구분해 기록한다. 확인하지 않은 OS 상호작용은 사용자 검수 필요로 보고한다.
- Computer Use/CUA로 사용자의 실제 데스크톱을 조작하지 않는다. Qt 테스트, CLI, 자동 렌더링과 Win32 상태 조회를 우선하고, 물리 마우스/키보드 확인은 사용자가 수행한다.

## 현재 작업 경계

Stage 02C를 기반으로 Stage 02D에서 실제 hover 툴팁과 둥근 캡슐 외형을 수정한다. 실제 물리 hover와 데스크톱 시각 검수는 사용자 확인이 필요하다. UI 안정화에서는 승인된 Soft Glass 방향과 기존 엔진을 보존하며 Computer Use/CUA를 사용하지 않는다. Stage 03 승인 전에는 랜덤 행동/스케줄러, 프로그램 감지, 키보드 반응, 시선 추적, `.petpack`, 다중 렌더러, 다중 펫, 육성 기능을 구현하지 않는다. 물리 마우스/키보드 동작은 사용자가 직접 확인하고 결과를 기록한다.
