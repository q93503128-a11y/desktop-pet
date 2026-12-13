# DesktopPet

Windows용 독립 실행형 데스크톱 펫 플랫폼 프로토타입입니다. 현재 런타임은 로컬 캐릭터 manifest와 투명 PNG/WebP 프레임 애니메이션을 지원합니다. 핵심 펫 동작은 인터넷이나 외부 API에 의존하지 않습니다. 프로그램 코드와 캐릭터 데이터는 별도로 관리합니다.

제품의 현재 범위와 상태는 [제품 기획](docs/PRODUCT_PLAN_KO.md), 실제/목표 구조는 [아키텍처](docs/ARCHITECTURE_KO.md), 현재 UI 연결과 제약은 [UI 구현 명세](docs/UI_IMPLEMENTATION_SPEC_KO.md), 검증 기준은 [품질 게이트](docs/QUALITY_GATES_KO.md)를 참고하세요. Stage 02C와 02D의 원인 분석 및 검증 한계는 [검수 보고서](docs/STAGE02C_REVIEW_KO.md), [Stage 02D 검수 보고서](docs/STAGE02D_REVIEW_KO.md)에 기록했습니다. Codex 작업 규칙은 [AGENTS.md](AGENTS.md)입니다.

## 요구 사항

- Windows 11
- Python 3.11–3.13
- 최초 의존성 설치 시 인터넷 또는 로컬 패키지 캐시

설치 후 펫 실행에는 네트워크 연결이 필요하지 않습니다. Python과 PySide6 Essentials/Qt Widgets를 사용하며, 게임 엔진이나 유료 서비스는 사용하지 않습니다. EXE 배포 전에는 PySide6/Qt의 선택 라이선스와 배포 의무를 별도로 검토해야 합니다.

## 설치와 실행

프로젝트 폴더에서 최초 한 번 설치합니다.

```powershell
.\setup.ps1
```

설치가 끝나면 `run.bat`을 더블클릭합니다. 같은 실행 명령을 다시 호출하면 새 프로세스 대신 실행 중인 인스턴스에 표시 요청을 보냅니다.

## 표시, 숨기기, 종료

- 펫 표시/숨기기: `Ctrl+Alt+P`, 컨트롤러의 펫 아이콘, 또는 시스템 트레이 메뉴
- 다른 일반 창 위에 표시: 새 설정의 기본값은 항상 위 켜짐입니다. 기존 설정 파일에 저장된 사용자의 선택은 그대로 유지됩니다. 컨트롤러나 설정에서 끌 수 있으며, 끄면 다른 창에 가려질 수 있습니다.
- 컨트롤러 표시/숨기기: 컨트롤러의 숨기기 버튼 또는 시스템 트레이 메뉴
- 설정: 컨트롤러의 톱니바퀴 또는 트레이 메뉴
- 완전 종료: 컨트롤러의 전원 버튼 또는 트레이 메뉴의 `프로그램 종료`

펫 숨기기는 앱 종료와 다릅니다. 펫을 숨기면 애니메이션을 일시정지하고, 트레이 메뉴에서 다시 표시할 수 있습니다. 컨트롤러와 펫의 표시 상태는 독립적입니다.

통합 관리창이 활성 상태일 때는 컨트롤러가 창을 가리지 않도록 일시 숨겨집니다. 관리창을 최소화하거나 닫거나 다른 앱으로 전환하면 사용자가 설정한 컨트롤러 표시 상태로 돌아옵니다. 이 임시 숨김은 설정 파일에 저장되지 않습니다.

## 프로젝트 구조

| 경로 | 역할 |
| --- | --- |
| `desktop_pet/app.py` | 시작/종료, 단일 인스턴스 IPC, 트레이, 응용 명령과 상태 연결 |
| `desktop_pet/manager_window.py` | 통합 관리창: 동반자, 캐릭터, 애니메이션, 상황별 행동, 설정 |
| `desktop_pet/quick_menu.py` | 펫 우클릭 Soft Glass 퀵 메뉴 |
| `desktop_pet/ui_theme.py`, `desktop_pet/state.py` | UI 테마/아이콘과 읽기 전용 상태 전달 |
| `desktop_pet/pet_window.py` | 투명 펫 창, 드래그, 비율 유지 크기 조절 |
| `desktop_pet/controller.py` | 이동·접기 가능한 플로팅 컨트롤러 |
| `desktop_pet/animation.py` | 프레임 시간, 반복 방식, 속도, 전환, 일시정지 |
| `scripts/capture_ui_stage02c.py` | Stage 02C Qt offscreen 검수 화면 캡처 |
| `scripts/capture_ui_stage02d.py` | Stage 02D 컨트롤러 hover/곡률 Qt offscreen 캡처 |
| `desktop_pet/character.py` | JSON 검증, 경로 제한, PNG/WebP 로딩과 캐시 |
| `desktop_pet/platform_windows.py` | 전역 단축키와 단일 인스턴스 통신 |
| `desktop_pet/config.py` | 기본값, 설정 손상 복구, 원자적 저장 |
| `desktop_pet/identity.py` | 변경 가능한 프로그램 표시 이름 |
| `assets/characters/` | 캐릭터별 데이터와 이미지 |
| `tests/` | 애니메이션, 데이터 안전성, 설정, 창과 UI 테스트 |
| `docs/stage-01.5-stability-ko.md` | 펫 표시 원인, 검증 결과, 한계 |
| `docs/ui-handoff-ko.md` | UI와 기능 로직 연결, 후속 디자인 연결 지점 |
| `docs/PRODUCT_PLAN_KO.md` | 제품 단일 기획 기준, ID별 상태와 로드맵 |
| `docs/ARCHITECTURE_KO.md` | 현재 구조, 상태 소유권, 미래 런타임/렌더러 경계 |
| `docs/UI_IMPLEMENTATION_SPEC_KO.md` | Soft Glass 화면의 현재 기능 연결과 비활성 정책 |
| `docs/QUALITY_GATES_KO.md` | 자동/실제 Windows 검증 구분과 통과 기준 |
| `docs/STAGE02C_REVIEW_KO.md` | 컨트롤러 원인 분석, UI 수정 및 검증 결과 |
| `docs/STAGE02D_REVIEW_KO.md` | 실제 hover 툴팁·캡슐 외형 회귀 원인 및 검증 한계 |
| `docs/STAGE02B_HANDOFF_KO.md` | UI 연결 구조, 제한 사항, Stage 03 인수인계 |
| `design/stage-02a/` | 보존된 정적 Soft Glass 시안, 디자인 시스템 및 PNG |
| `artifacts/stage-02b/` | 현재 코드의 Qt offscreen 캡처 8개 (로컬 산출물, Git 제외) |
| `artifacts/stage-02c/` | Stage 02C Qt offscreen 캡처/성능 기록 (로컬 산출물, Git 제외) |
| `artifacts/stage-02d/` | Stage 02D 컨트롤러 캡처 및 격리 Windows Qt 위젯 렌더 (로컬 산출물, Git 제외) |

정지 화면에는 반복 렌더링을 돌리지 않습니다. 애니메이션은 프레임 기한에 맞춰 갱신하고, 전환 중에만 짧은 주기로 합성합니다. 프레임 이미지 캐시는 최대 48 MiB입니다.

## 캐릭터 데이터

각 캐릭터 폴더에는 `character.json`과 이미지 파일을 둡니다. ID는 캐릭터 폴더 이름과 일치해야 하며, 이미지 경로는 해당 폴더 내부의 상대 경로만 허용합니다.

```json
{
  "schema_version": 1,
  "id": "orbit_mote",
  "name": "Orbit Mote",
  "author": "제작자",
  "description": "설명",
  "version": "1.0.0",
  "preview": "preview.png",
  "default_size": 168,
  "default_animation": "idle",
  "animations": {
    "idle": {
      "playback": "loop",
      "transition_ms": 110,
      "frames": [
        {"src": "idle_00.png", "duration_ms": 240},
        {"src": "idle_01.webp", "duration_ms": 240}
      ]
    },
    "click": {
      "playback": "once",
      "frames": [{"src": "click_00.png", "duration_ms": 100}]
    }
  },
  "triggers": {
    "mouse_enter": {"animation": "idle", "priority": 20},
    "click": {"animation": "click", "priority": 80}
  }
}
```

- 애니메이션 이름과 프레임 수는 고정되어 있지 않습니다.
- 재생 방식은 `loop`, `once`, `ping_pong`이며 프레임별 시간과 선택적 전환 시간을 지정합니다.
- PNG와 WebP를 지원합니다. 손상된 JSON, 누락/손상 이미지, 폴더 밖 경로가 있는 캐릭터는 건너뛰고 오류를 기록합니다.
- 캐릭터 데이터는 선언형 JSON과 이미지뿐이며 Python 코드나 시스템 명령을 실행하지 않습니다.
- ZIP 기반 `.petpack`, 캐릭터 라이브러리, 에디터는 후속 단계입니다.

## 설정과 로그

사용자 설정은 `%APPDATA%\DesktopPet\settings.json`, 로그는 `%APPDATA%\DesktopPet\app.log`에 저장합니다. 설정에는 위치, 크기, 캐릭터 ID, 표시 상태, 최상단 상태, 단축키, 재생 속도와 사용 여부가 포함됩니다. 설정은 임시 파일에 쓴 뒤 교체하며, 손상된 파일은 보존하고 기본값으로 복구합니다.

## 테스트

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

자동화 테스트와 실제 데스크톱 확인은 별도로 기록합니다.

Stage 01.5의 원인 분석, 자동/실제 검증 구분과 알려진 미검증 항목은 [`docs/stage-01.5-stability-ko.md`](docs/stage-01.5-stability-ko.md)를, 현재 UI의 기능 연결과 후속 화면 연결 지점은 [`docs/ui-handoff-ko.md`](docs/ui-handoff-ko.md)를 참조하세요.

## 다음 단계

Stage 02D는 컨트롤러의 실제 hover 경로와 캡슐/버튼 곡률을 수정했습니다. 51개 자동 테스트, Win32 HWND 및 포인터 대상 판정, offscreen/Windows Qt 위젯 캡처를 [품질 게이트](docs/QUALITY_GATES_KO.md)와 [Stage 02D 검수 보고서](docs/STAGE02D_REVIEW_KO.md)에 기록했습니다. 실제 물리 hover와 전체 데스크톱 합성 화면은 사용자 확인이 필요합니다. 행동 엔진, `.petpack`, 렌더러 확장과 EXE 배포는 후속 단계입니다. 일반 사용자용 프레임 제작 편집기와 육성 시스템은 MVP 범위가 아닙니다.
