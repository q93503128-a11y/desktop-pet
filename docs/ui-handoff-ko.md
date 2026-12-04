# UI 기능 연결 인수인계

이 문서는 Stage 01의 기존 UI와 기능 로직 사이의 연결 지점을 정리합니다. 현재 화면 외형을 바꾸지 않았습니다.

## 플로팅 컨트롤러

구현은 `desktop_pet/controller.py`의 `FloatingController`입니다. 캡슐 본체와 접기 버튼으로 구성되며, 펼친 영역에는 펫 표시, 크기, 수면/깨우기, 항상 위, 설정, 컨트롤러 숨기기, 종료 동작이 있습니다.

컨트롤러는 상태를 직접 소유하지 않습니다. 버튼은 `togglePetRequested`, `sizeRequested`, `alwaysOnTopRequested`, `settingsRequested`, `sleepRequested`, `hideRequested`, `quitRequested` 신호를 보냅니다. `desktop_pet/app.py`의 `DesktopPet`이 이를 받아 창, 애니메이션 플레이어, 설정 저장을 갱신합니다. 펼침 애니메이션은 `expandedChanged`와 크기 애니메이션에 한정됩니다.

## 펫 창과 빠른 메뉴

`desktop_pet/pet_window.py`의 `PetWindow`가 투명한 캐릭터 영역, 드래그, 우하단 크기 조절, 마우스 상태 트리거, 우클릭 메뉴를 담당합니다. 우클릭 메뉴는 현재 컨트롤러 표시, 펫 숨기기, 종료를 제공합니다. 후속 우클릭 퀵 메뉴는 이 메뉴 구성 지점을 확장할 수 있습니다.

펫 창은 `WindowDoesNotAcceptFocus`, `WA_ShowWithoutActivating`를 설정합니다. 최상단 여부는 사용자 설정에 따라 `WindowStaysOnTopHint`를 켜거나 끕니다. 컨트롤러는 접근 가능한 조작을 위해 독립된 항상 위 창으로 남습니다.

## 표시 상태의 단일 연결 흐름

실행 중 실제 펫 표시 상태의 기준은 `PetWindow.isVisible()`입니다. `DesktopPet.set_pet_visible()`은 창을 표시/숨김 처리하고, 표시 상태에 맞춰 애니메이션을 재개/일시정지하며, 컨트롤러 버튼과 트레이 메뉴 문구를 갱신하고, 저장을 예약합니다. `settings.json`의 표시 값은 재실행을 위한 저장 스냅샷입니다.

펫과 컨트롤러 표시 값은 독립적입니다. 펫이 숨겨져 있어도 컨트롤러와 트레이가 계속 작동할 수 있고, 컨트롤러가 숨겨져도 `Ctrl+Alt+P`와 트레이에서 펫을 다시 표시할 수 있습니다. 종료 요청은 `QApplication.quit()`을 호출해 단순 숨김과 분리합니다.

항상 위 버튼은 펫 창의 Z-order 옵션과 버튼 체크 상태에 연결됩니다. 이 설정이 꺼진 동안 일반 창이 펫을 덮는 동작은 현재 옵션의 의미와 일치합니다. 후속 UI는 버튼 모양만 바꾸더라도 체크 상태와 실제 창 스타일을 함께 유지해야 합니다.

## 설정창과 테마 적용

`desktop_pet/settings_dialog.py`의 `SettingsDialog`는 캐릭터, 전역 단축키, 애니메이션 속도와 애니메이션 사용 여부를 편집합니다. `DesktopPet.open_settings()`가 창을 열고 승인 결과를 적용하며 단축키 재등록과 캐릭터 재선택을 수행합니다. 펫의 위치, 크기, 표시, 컨트롤러 위치/표시, 최상단은 설정창 밖의 런타임 동작에서 저장됩니다.

현재 컨트롤러 스타일은 `controller.py`의 인라인 Qt 스타일시트와 위젯 속성에 있고, 설정창 스타일은 `app.py`의 `open_settings()`에 있습니다. 후속 승인 디자인을 적용할 때 색상·모서리·간격·아이콘과 상호작용 상태를 공통 토큰/QSS 계층으로 옮기되, 시각 요소를 `DesktopPet`의 설정/애니메이션 로직에 섞지 않는 것이 안전합니다. 본 단계에서는 이를 옮기거나 다시 디자인하지 않았습니다.

## 캐릭터 라이브러리 연결점

`desktop_pet/character.py`가 캐릭터 폴더를 스캔하고 JSON/이미지 경로를 검증합니다. 현재 앱은 `assets/characters/`를 읽고 설정창에서 ID를 선택합니다. `DesktopPet._select_character()`가 새 `Character`로 `AnimationPlayer`를 교체하고 크기와 수면 가능 상태를 동기화합니다. 후속 라이브러리는 이 선택 흐름을 서비스/신호로 노출해 UI와 저장 로직을 분리할 수 있습니다.

가져오기 기능은 캐릭터 데이터 검증 뒤 별도 사용자 데이터 폴더에 설치하고, 검증된 카탈로그만 다시 검색하도록 연결하면 됩니다. 패키지 내용이 Python 코드나 시스템 명령을 실행하는 연결은 추가하면 안 됩니다.

## 애니메이션 편집기 연결점

`AnimationPlayer`는 `frameChanged`, `finished` 신호를 내고 `Character` 데이터에서 임의 이름의 애니메이션과 프레임별 시간을 읽습니다. 편집기는 이 데이터 모델을 기준으로 편집하고 선언형 `character.json`과 이미지 에셋을 저장할 수 있습니다. 런타임에서 편집 결과를 반영할 때는 캐릭터 재검증 후 플레이어를 교체해야 합니다. 편집기의 UI 상태를 `AnimationPlayer` 내부 인덱스에 직접 연결하지 않는 것이 좋습니다.

## 후속 화면별 연결

| 후속 화면 | 현재 연결 지점 |
| --- | --- |
| 플로팅 컨트롤러 | `FloatingController`의 버튼/상태 신호 |
| 펫 우클릭 퀵 메뉴 | `PetWindow.contextMenuEvent()` |
| 통합 설정창 | `DesktopPet.open_settings()`와 `SettingsDialog` 값 적용 |
| 펫 라이브러리 | `scan_characters()`와 `_select_character()` |
| 캐릭터 제작/편집 | `Character` 데이터 모델과 JSON 검증기 |
| 애니메이션 타임라인 | `Character.animations`와 `AnimationPlayer` 신호 |
| 상황별 행동 | `Character.triggers`와 `DesktopPet._on_trigger()` |
| 가져오기/내보내기 | 현재는 미구현; 검증된 데이터 폴더와 선언형 패키지 경계를 사용 |

향후 UI 시안이 승인되기 전에는 이 문서의 연결 경계만 유지하고 색상, 배치, 크기, 아이콘, 모서리와 화면 형태를 임의로 변경하지 않습니다.
