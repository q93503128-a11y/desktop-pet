# DesktopPet · Stage 02A Soft Glass

이 폴더는 **정적 디자인 시안**입니다. DesktopPet 실행 파일, Qt 위젯, 저장 기능, 입력 이벤트 또는 애니메이션 엔진과 연결되어 있지 않습니다. 실제 펫 동작을 구현한 것으로 해석하지 않도록 모든 화면에 시안임을 표시했습니다.

## 미리보기

`index.html`을 Windows 11의 Chrome 또는 Edge에서 엽니다. 왼쪽 목록에서 여섯 화면을 전환할 수 있습니다. 화면 목록은 키보드 위/아래 화살표로도 이동합니다. 개별 화면 주소는 `?screen=controller`, `?screen=quick-menu`, `?screen=settings`, `?screen=library`, `?screen=animation`, `?screen=behavior` 형식입니다.

## 산출물

- `index.html`, `styles.css`, `preview.js`, `icons-inline.js`: 로컬에서 여는 시안 갤러리. JavaScript는 화면 선택만 처리하며 모든 아이콘은 로컬 SVG에서 인라인 생성합니다. `file://`로 열어도 아이콘이 표시됩니다.
- `exports/`: 갤러리 프레임을 제외한 여섯 정적 화면 렌더링 PNG.
- `design-system-ko.md`: 컬러, 글꼴, 간격, 컴포넌트 및 상태 규칙.
- `screen-specs-ko.md`: 화면 목적, 구성, 흐름, 상태 및 구현 주의점.
- `implementation-plan-ko.md`: 우선순위, 난이도, 기존 엔진 연결점 및 후속 계획.
- `assets/icons/`: Lucide SVG 선형 아이콘. `LUCIDE_LICENSE`에 라이선스 전문이 있습니다.
- `generate-inline-icons.ps1`: SVG 원본에서 `icons-inline.js`를 다시 생성합니다.
- `render-exports.ps1`: Chrome headless로 여섯 화면 PNG를 다시 출력합니다. Chrome이 `C:\Program Files\Google\Chrome\Application\chrome.exe`에 설치되어 있어야 합니다.

기존 캐릭터의 `assets/characters/orbit_mote/` PNG만 사용했습니다. 새로운 캐릭터 에셋이나 외부 폰트, 원격 서비스는 포함하지 않았습니다. 이 폴더는 앱 코드와 분리되어 있어 시안을 검토한 뒤 구현 기준으로 옮길 수 있습니다.

## 상태

- 시안 화면: 6개 제작
- 로컬 화면 전환: 동작
- 실제 UI 컨트롤, 데이터 저장, 전역 단축키, OS 창 동작: 미구현
- 실사용 시각 검수: 사용자가 실제 Windows 데스크톱에서 검토한 뒤 완료
