# Soft Glass UI 구현 명세 · Stage 02B

## 기준과 범위

시각 기준은 `design/stage-02a/`의 HTML, PNG, 디자인 시스템과 화면 명세다. 기본 컨트롤러는 밝은 글래스, 딥 라일락은 보조안, 투명도는 중간, 관리창은 여백을 넉넉히 둔다. 일반 회색 기본 Qt 버튼으로 회귀하지 않는다.

Stage 02A 시안은 개념 검토물이므로 일부 컨트롤은 이번 제품 결정을 반영해 달라진다. 애니메이션 프레임 타임라인·추가·삭제/복제는 MVP에서 제작 도구로 구현하지 않는다. 행동 규칙 편집도 구현하지 않는다. 그 화면은 현재 런타임이 실제 읽는 trigger/condition/animation 매핑을 읽기 전용으로 보여 준다. 가져오기/내보내기와 새 펫 제작은 실제 기능이 없으므로 비활성화하고 이유를 표시한다. Stage 02A 원본 시안은 수정 없이 보존한다.

## 공통 스타일/접근성

- 중앙 색/간격/곡률/font/그림자와 아이콘 로더를 앱 내부 UI 테마 모듈에서 관리한다.
- 아이콘은 프로젝트에 포함한 Lucide SVG를 사용한다. 네트워크 폰트나 아이콘 호출이 없다. 라이선스 고지는 함께 보존한다.
- 투명 펫/컨트롤러 창의 non-activate, Z-order, `WA_TranslucentBackground`, `WindowDoesNotAcceptFocus`는 테마 변경 시 덮어쓰지 않는다.
- 관리창은 크기 조절 가능하고 최소 창 크기를 둔다. 작은 창에서는 상세 콘텐츠가 스크롤되며 sidebar만 고정한다.
- 모든 동작 버튼은 명시적인 `accessibleName`, tool tip, keyboard focus를 갖는다. Disabled 기능은 상태 문구에서 이유를 제공한다.
- hover/pressed/checked/disabled/focus 상태를 구분한다. 아이콘 상태만으로 toggle 의미를 전달하지 않는다.
- 캐릭터 preview/프레임은 투명도 checker/중립 캔버스에서 비율을 유지하고, 사용자/캐릭터 데이터를 통해 임의 코드를 실행하지 않는다.

## 1. 플로팅 컨트롤러

**창/구성**: 독립적인 작은 캡슐형 non-activating topmost tool window. 기본은 라이트 글래스. 접힌 상태에 펫 표시 토글, 이름/상태, 펼치기. 펼친 상태에 비율 유지 크기 슬라이더, 수면/깨우기, 펫 always-on-top, 관리창 열기, 컨트롤러 숨기기, 종료와 접기.

**실제 연결**: 기존 `FloatingController` 신호를 보존하고 테마/아이콘을 교체한다. 버튼의 signal은 `DesktopPet` 명령 handler에 연결한다. 표시/수면/크기/topmost/이름을 새 불변 스냅샷으로 반영한다. 컨트롤러의 표시 상태와 펫 표시 상태는 분리한다.

**상태/오류**: 표시/숨김, 수면 가능/불가, 애니메이션 on/off, 항상 위 on/off를 현재 설정/실제 창에서 가져온다. 해당 캐릭터에 sleep/wake trigger가 없으면 sleep 버튼을 비활성화한다. 창을 접거나 숨겨도 펫 상태를 바꾸지 않는다. 종료는 앱 종료 요청이다.

**화면 조건**: 너비를 넓히는 접힘 애니메이션은 기존 150ms/크기 애니메이션을 사용하고, DPI/작은 작업 영역에서 전체 UI가 화면에 남도록 위치 제한한다. 버튼 hit-test 영역은 드래그 영역과 겹치지 않는다.

## 2. 펫 퀵 메뉴

`PetWindow` 우클릭에서 펫 근처에 열리는 QMenu 계열 popup. 펫 표시 상태(숨기기), sleep/wake, 작은/기본/큰 크기 preset, animation enabled, 통합 관리창, 설치된 캐릭터 전환을 제공한다. 설치 캐릭터가 하나면 캐릭터 전환은 해당 사실을 보여 주고 다른 캐릭터가 없음을 표현한다. 종료는 메뉴/컨트롤러에서 앱 종료로 명확히 분리한다.

메뉴 action은 항상 최신 스냅샷에서 구성한다. sleep/wake 미지원, animation 없음, 설치 캐릭터 없음은 비활성/안내한다. 화면 가장자리에서 메뉴가 작업 영역 밖으로 나가지 않도록 QMenu의 anchor를 펫 사각형에 맞춘다. 닫기/escape는 데이터를 변경하지 않는다.

## 3. 통합 관리창

별도 SettingsDialog를 만들지 않는다. 앱에 하나의 모델리스 `ManagerWindow`를 두고 닫기 버튼은 hide 처리한다. 같은 창 안에서 sidebar + stacked pages로 Overview, Pets, Animations, Behavior, Settings를 전환한다. 창을 다시 열면 기존 페이지와 입력을 안정적으로 처리한다.

### Overview

현재 캐릭터/표시/수면/애니메이션과 빠른 명령을 보여 준다. 컨트롤러 visibility도 별도 표시한다. 실제 창/설정에서 나온 snapshot만 표시한다.

### Pets

현재 로컬 `Character` 카탈로그 카드와 이름/제작자/버전/설명을 보여 준다. 선택 적용은 `_select_character` 서비스 요청에 연결한다. 가져오기/내보내기/삭제/복제/새 펫 버튼은 현재 지원되지 않으므로 비활성화하고 명시적으로 안내한다. 썸네일이 없는 캐릭터는 안전한 placeholder glyph를 표시한다.

### Animations

현재 선택 캐릭터의 임의 이름 애니메이션 목록, 이름/재생 모드/frame 수/전체 duration/전환시간, 프레임별 duration과 이미지 미리보기를 읽기 전용으로 표시한다. Play/Pause/Stop은 별도 `AnimationPlayer`를 생성해 관리창 내부에서만 재생한다. 펫의 실제 플레이어 상태를 덮어쓰지 않는다. 페이지를 나가거나 창을 닫으면 preview timer를 중지/정지한다.

손상 에셋 검사는 현재 캐릭터만 대상으로 하며 백그라운드 작업/진행 상태/취소/상한을 둔다. 보고에는 확인 수, 손상 목록, 상한으로 미검사인 수를 구분한다. 프레임 편집/추가/삭제, 애니메이션 복제/저장 기능은 존재하는 것처럼 나타내지 않는다.

### Behavior

현재 manifest trigger별 실제 event, 대상 animation, priority, `when` 조건을 읽기 전용 표시한다. 런타임이 발행하는 이벤트와 현재 context에서 검사 가능한 condition key만 “현재 지원”으로 표시한다. 연결되지 않은 custom event나 condition은 `현재 런타임 미지원` 상태로 구별한다. random action, application/process focus, user key event, conditions chain, branch/repeat/delay, cooldown, gaze tracking은 비활성 미래 요구사항으로 설명한다. 사용자가 입력 키 문장/비밀번호를 받지 않는다.

### Settings

현재 구현된 전역 hotkey, animation speed, animation enabled, always on top을 수정할 수 있다. 저장/적용 시 hotkey 등록 성공이 선행 조건이다. 충돌이면 오류를 보여 주고 현재 등록 키/설정/표시를 보존한다. 취소는 변경 전 스냅샷으로 되돌리고 저장하지 않는다. 시작 시 Windows 자동 실행, 품질/renderer 선택, 테마 변경은 이번 기능이 없으면 disabled 처리한다.

## 상태 동기화 규칙

- UI→앱은 intent signal만 보낸다. 앱→UI는 snapshot 갱신만 보낸다.
- `isVisible()` 및 현재 설정을 같은 함수에서 읽어 표시 상태를 구성한다. 저장 JSON을 즉시 창 상태인 것처럼 취급하지 않는다.
- 설정 적용 실패 시 draft를 편집 상태에 남기거나 복원 가능한 상태를 알리고 저장값을 바꾸지 않는다.
- 캐릭터 전환은 로더 카탈로그에 있는 ID만 허용한다. 실패하면 이전 캐릭터와 player가 계속 유효해야 한다.
- 미리보기 플레이어와 실 펫 플레이어는 수명과 타이머가 분리된다.
- 관리창/미리보기 닫기, hide, 앱 quit은 각각 다른 경로다.

## 오류/최소 화면 크기

관리창의 현재 최소 크기는 930×620이며 상세 콘텐츠는 스크롤된다. 단축키 충돌은 기존 값을 복원하고 오류를 표시한다. 에셋 검사는 백그라운드에서 현재 캐릭터만 검사하며 파일명만 결과에 표시한다. 절대 경로, stack trace, 로그 내용은 일반 화면에 넣지 않는다.

## Stage 02B 연결 상태

- 구현된 Qt Widgets 화면은 컨트롤러, 퀵 메뉴, 통합 관리창 5페이지다. 설정/표시/수면/크기/최상단/캐릭터 선택은 `DesktopPet` 명령 handler에 연결돼 있다.
- 패키지 가져오기/내보내기, autostart, 유휴 반응, 행동 규칙 편집은 실제 엔진/API가 없으며 비활성 상태다.
- 자동 확인은 `unittest` 28/28, `compileall`, `git diff --check`와 offscreen 캡처 8개다. 실제 마우스·키보드·트레이 및 Windows DPI/모니터 환경은 사용자 확인이 필요하다.
