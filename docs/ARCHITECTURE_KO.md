# DesktopPet 아키텍처 기준

현재 구현과 향후 목표를 구분한다. 이 문서는 UI가 플레이어 내부 인덱스나 위젯 상태를 직접 변경하는 구조가 되지 않도록 소유권과 확장 경계를 정리한다.

## 현재 모듈 구조

| 모듈 | 현재 책임 |
| --- | --- |
| `run.py`, `desktop_pet/app.py` | QApplication 초기화, 인스턴스 IPC, 트레이/핫키, 객체 조립, 현재 애플리케이션 상태 연결, 종료 |
| `desktop_pet/controller.py` | 이동/접기 가능한 독립 플로팅 컨트롤러. 요청 신호를 내고 실제 앱 상태를 소유하지 않음 |
| `desktop_pet/pet_window.py` | 투명 비활성 창, 이미지 그리기, 드래그/리사이즈/포인터 트리거 및 우클릭 이벤트 |
| `desktop_pet/animation.py` | 선언형 `Character` clip을 읽는 타이머 기반 재생, 우선순위·속도·정지·전환, `QImage` 신호 |
| `desktop_pet/character.py` | 캐릭터 JSON 파싱/검증, 이미지 경로 안전성, `QImageReader`, 상한이 있는 이미지 캐시, 폴더 검색 |
| `desktop_pet/config.py` | `%APPDATA%\DesktopPet\settings.json` 원자적 저장/손상 백업/기본값 복구 |
| `desktop_pet/platform_windows.py` | Win32 전역 단축키, mutex, 로컬 IPC |
| `desktop_pet/geometry.py` | 모니터 작업 영역에서 창이 보이는 위치로 제한 |
| `desktop_pet/state.py` | UI로 전달하는 frozen `AppSnapshot` |
| `desktop_pet/ui_theme.py` | Soft Glass 스타일 토큰, 로컬 SVG 아이콘과 Windows 글꼴 등록 |
| `desktop_pet/manager_window.py` | 통합 관리창, 읽기 전용 목록/미리보기/에셋 검사 |
| `desktop_pet/quick_menu.py` | 펫 우클릭용 상태 기반 메뉴 |
| `assets/ui/icons/` | Stage 02A에서 선택한 Lucide SVG 아이콘과 라이선스 |
| `scripts/capture_ui_stage02b.py` | Qt offscreen 화면 캡처 생성기 |
| `scripts/capture_ui_stage02c.py` | Stage 02C 수정 화면 9종의 Qt offscreen 캡처 생성기 |
| `scripts/capture_ui_stage02d.py` | 컨트롤러 접힘/펼침/hover 툴팁의 Qt offscreen 캡처 생성기 |
| `tests/` | 애니메이션, 캐릭터 데이터, 설정, 컨트롤러, 펫 창과 합성 캡처 자동 테스트 |

`DesktopPet`은 현재 조립자와 응용 서비스 역할을 함께 맡는다. 설정 딕셔너리와 실제 창/플레이어가 런타임 상태의 근거이며, UI 버튼 신호는 이 조립자가 처리한다. Stage 02B는 이 구조를 전면 교체하지 않는다.

## 창과 UI 구조

- `PetWindow`는 `FramelessWindowHint`, 투명 속성, 비활성 표시 속성을 사용하고, 선택적인 `WindowStaysOnTopHint`를 가진다.
- `FloatingController`는 `Tool`, `FramelessWindowHint`, 비활성 표시와 항상 위 창 플래그를 가진 별도 창이다. 컨트롤러의 항상 위 버튼은 펫 창의 옵션을 바꾼다.
- 펫 숨김 시 `AnimationPlayer.pause()`, 표시 시 설정이 허용할 때 재개한다. 실제 펫 창의 `isVisible()`이 표시 상태의 즉시 권위자다.
- 단일 인스턴스 mutex/QLocalServer는 다른 실행 요청을 기존 앱으로 전달한다.
- Stage 02B의 퀵 메뉴는 `PetWindow`의 우클릭 이벤트에서 앱 조립자에게 좌표를 알리고, 앱이 `PetQuickMenu`를 현재 스냅샷으로 생성한다.
- `ManagerWindow`는 앱이 소유하는 하나의 모델리스 창이다. 모든 페이지는 같은 창의 stack에서 전환한다. 창 닫기는 앱 종료가 아니라 창 숨김이다.
- `ManagerWindow.activeStateChanged`는 활성화/비활성화/최소화/닫힘을 앱에 알린다. 사용자가 컨트롤러를 표시해 둔 상태에서 관리창을 사용할 때 실제 컨트롤러 창만 잠시 숨기며, 저장되는 사용자 표시 의도는 변경하지 않는다.
- 컨트롤러 접힘/펼침은 실제 `geometry`를 애니메이션한다. 레이아웃을 무효화·재배치한 뒤 크기 힌트를 읽으며, 새 전환은 이전 `QPropertyAnimation`을 중단하고 증가하는 serial로 오래된 완료 콜백을 무시한다.

## 애니메이션 플레이어와 데이터 로더

`Character`와 하위 `Animation`/`Frame`/`Trigger`는 로더가 생성한 읽기 전용 데이터 객체다. `AnimationPlayer`는 현재 캐릭터의 clip 이름, 프레임 인덱스, 방향, 타이머와 전환 상태를 소유한다. UI는 공개된 이름/현재 `QImage`/`frameIndexChanged(int)` 신호나 캐릭터 manifest 메타데이터만 읽는다. `_index`, `_timer`, `_clip` 같은 비공개 필드에 접근하지 않는다. `frameIndexChanged`는 관리창의 읽기 전용 프레임 강조 표시에 쓴다.

캐릭터 JSON은 코드가 아닌 선언형 데이터다. `_safe_asset_path()`는 캐릭터 루트 밖 경로를 거부하고, 로더는 manifest 크기, clip/frame 수, 이미지 픽셀 크기, 재생시간과 모드를 제한한다. 현재 로더는 `.petpack` ZIP을 설치하거나 외부 캐릭터를 갱신하지 않는다.

## Stage 02B UI/엔진 경계

1. `DesktopPet`은 표시/수면/애니메이션/컨트롤러/캐릭터 선택의 최종 명령 실행자다.
2. UI 위젯은 클릭을 요청 신호로 전달하고, `AppSnapshot` 같은 불변 스냅샷으로 표시 상태를 받는다. UI가 앱 설정 딕셔너리나 플레이어 객체를 직접 변경하지 않는다.
3. 저장할 설정 변경은 유효성 검사 후 앱 조립자가 hotkey 등록을 시도하고, 성공한 경우에만 설정과 위젯 상태를 원자적으로 갱신한다. 실패하면 저장된/실행 중 상태를 유지하고 화면에 오류를 돌려준다.
4. 펫 표시, 컨트롤러 표시, 애니메이션 재생, 수면, 항상 위는 서로 다른 상태다. 한 상태를 다른 상태의 proxy로 사용하지 않는다.
5. `ManagerWindow`는 한 번 생성하고 `DesktopPet`이 수명을 소유한다. 페이지 전환/숨김에서 애니메이션 미리보기 타이머를 중단한다. 종료에서는 preview player를 정지하고 창을 닫은 뒤 기존 앱 shutdown이 펫/컨트롤러/트레이/hotkey/IPC를 정리한다.
6. 재사용 가능한 컨트롤러/퀵 메뉴 명령은 표시된 체크 상태가 아니라 스냅샷 재발행으로 갱신한다.

### 상태 스냅샷

현재 `AppSnapshot`에는 `Character`와 로컬 카탈로그 tuple, pet/controller 표시, always-on-top, sleeping, pet width, animation enabled/speed, global hotkey, current animation 이름이 들어간다. 애니메이션·트리거 메타데이터는 캐릭터 데이터에서 읽고, 에셋 진단 결과는 관리창의 별도 작업 결과로 표시한다. 스냅샷은 UI 생성과 이벤트 처리 시 갱신한다. 실 펫 `AnimationPlayer` 객체는 UI에 전달하지 않는다.

Stage 02C에서 `controller_visible`은 임시 의도값이 아니라 실제 `controller.isVisible()`을 반영한다. `controller_temporarily_hidden`은 사용자가 컨트롤러를 표시하도록 설정했지만 관리창 사용 때문에 현재 창만 숨긴 상황을 나타낸다. 사용자 의도는 `DesktopPet._controller_user_visible`, 관리창 활성 여부는 `_manager_active`, 종료 가드는 `_shutting_down`이 소유한다. 설정 저장은 사용자 의도만 기록하며 일시 상태를 영속화하지 않는다.

관리창 설정 편집 초안은 `ManagerWindow`가 소유한다. 외부 스냅샷이 들어와도 편집 중 초안을 덮지 않으며, 취소 시 최신 스냅샷으로 다시 채운다. 적용에 실패하면 저장된 값을 보존하고 기존 값 복원을 표시한다.

## Stage 02C 상태/수명 변경

- 컨트롤러는 `expanded_area` 표시 상태와 실제 창 크기를 `set_expanded()` 안에서 함께 결정한다. resize 및 작업 영역 보정은 이동 시에만 적용하고, 확장 중에는 위치 튐을 방지한다. 화면 오른쪽 공간이 부족할 때 현재 오른쪽 가장자리를 기준으로 왼쪽으로 펼친다.
- 당시 컨트롤러 툴팁 구현은 Qt `QToolTip`이었으며, Stage 02D에서 hover 경로와 입력 투과 문제를 수정했다. 현재 동작은 아래 Stage 02D 기록을 따른다.
- 미리보기 `AnimationPlayer`는 관리창이 소유하고 실제 펫 플레이어와 분리한다. 페이지 이동과 창 종료에서 타이머를 정지하고 player를 해제한다.

## Stage 02D 컨트롤러 렌더링/툴팁 수명

- QSS의 `min-width: 0`/`min-height: 0`가 `QToolButton.setFixedSize(40, 40)`의 최소 크기를 덮었다. 실제 버튼이 27×27, 바깥 캡슐 높이가 45px가 되어 기존 17px/25px radius가 위젯 높이에 맞지 않고 표면이 각져 보였다. QSS 크기 선언을 제거해 버튼 크기와 곡률이 일치하도록 했다. 컨트롤러 geometry 전환 로직은 변경하지 않았다.
- 컨트롤러가 관리하는 hover 대상과 500ms 단발 `QTimer`가 표시/이탈 수명을 맡는다. 별도의 반복 타이머는 없다. 버튼의 `toolTip`/`accessibleName` 텍스트는 상태에서 계산하고, 표시값이 바뀌지 않은 setter는 아이콘·텍스트·팝업을 다시 초기화하지 않는다. 상태가 실제로 바뀌고 현재 hover 요소의 문구가 달라지면 팝업 문구만 갱신한다.
- 수면 비지원 상태에서는 Qt 비활성 버튼이 pointer hover를 받지 않으므로, `expanded_area` 안의 투명 hover 감지 위젯이 버튼과 같은 geometry를 사용한다. 이는 상태를 소유하거나 클릭 동작을 내지 않으며, 툴팁 접근 경로만 제공한다.
- 작은 `_SoftTooltip` QLabel은 컨트롤러가 자식 수명을 소유하는 topmost popup이다. 포커스를 받지 않고, `WindowTransparentForInput`/`WA_TransparentForMouseEvents`를 설정한다. 위치는 해당 모니터의 작업 영역에 맞춘다. 이 tooltip은 앱 상태나 애니메이션 플레이어 상태를 소유하지 않는다.

## 현재 렌더러 경계와 미래 방향

현재 렌더 파이프라인은 `AnimationPlayer.frameChanged(QImage)` → `PetWindow.set_frame(QImage)` → `QPainter.drawImage()`다. 캐릭터 로더와 플레이어는 이미지 기반이고, Qt 창은 QImage 캔버스를 표시한다.

Stage 02B에서는 현재 이 경계를 문서화하고, UI가 QImage 내부 픽셀/프레임 인덱스에 결합되지 않게 한다. 렌더러 전면 교체는 하지 않는다. 후속 설계에서는 `CharacterRuntime`/`AnimationSource`와 `PetRenderer`의 계약을 도입해 다음을 분리할 수 있다.

- 애니메이션 상태/완료/메타데이터를 제공하는 런타임 소스.
- `QImage` 프레임을 그리는 현재 Qt 이미지 렌더러.
- 후속으로 추가될 스프라이트시트, GIF/WebP 시퀀스, 레이어 2D 또는 Live2D/Spine/VRM 렌더러.
- 각 렌더러의 지원 기능, 입력 가능 영역, 크기/비율, 정지/해제, 자원 상한.

렌더러 capability는 UI가 실제 제공되지 않는 조작을 활성화하지 않도록 표현돼야 한다. Stage 02B에서는 두 번째 렌더러를 구현하지 않는다.

## 향후 행동 엔진

Stage 03의 권장 구조는 단일 `BehaviorScheduler`다. 이벤트 source가 검증된 선언형 이벤트를 전달하고, scheduler가 조건/확률/가중치/priority/cooldown/중단/순차 체인/지연과 현재 상태를 평가해 `AnimationPlayer` 명령을 낸다. 이벤트 source마다 타이머를 추가해 충돌을 해결하지 않는다.

- 일정 간격/범위 랜덤 행동은 단일 스케줄러의 취소 가능한 작업으로 관리한다.
- 프로그램 감지는 로컬 process metadata만 최소 수집하고 외부 전송하지 않는다.
- 키보드 반응은 등록된 조합이나 사용자가 허용한 범위에 한한다. 입력 문자열·비밀번호 수집은 금지한다.
- 마우스 시선 추적은 캐릭터 renderer가 시선 capability를 광고할 때만 활성화한다.
- one-shot 완료 후 fallback 및 수면/깨우기 재진입은 이벤트 순서/priority 정책이 책임진다.

## 패키지 보안 경계와 오류 처리

후속 `.petpack`은 ZIP 내부에 코드/명령을 포함하지 않는 선언형 데이터만 허용해야 한다. 가져오기 전에 중앙 디렉터리 경로 탈출, 심볼릭 링크, 압축 해제 크기/파일 개수, 중복 ID, 버전, 해시, JSON 제한과 전체 이미지 디코딩을 검사한다. 격리 staging에 설치·검증한 뒤 catalog 교체를 원자적으로 수행한다. 현재는 라이브러리 폴더를 읽을 뿐 설치/업데이트/삭제를 하지 않는다.

현재 실패 복구는 손상 설정 백업 후 기본값, 잘못된 캐릭터는 스캔에서 제외하고 로그, 이미지 읽기 오류는 `CharacterError`로 전달, 플레이 전환 실패는 이벤트 로그로 남기는 방식이다. UI는 사용자에게 유용한 범위의 오류만 표시하고 절대 경로/내부 stack trace는 노출하지 않는다.
