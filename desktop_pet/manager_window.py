from __future__ import annotations

from PySide6.QtCore import Qt, QObject, QRunnable, QThreadPool, Signal
from PySide6.QtGui import QCloseEvent, QImage, QKeySequence, QPixmap, QImageReader
from PySide6.QtWidgets import (
    QAbstractSpinBox, QCheckBox, QDoubleSpinBox, QFormLayout, QFrame, QGridLayout, QHBoxLayout,
    QLabel, QListWidget, QListWidgetItem, QMainWindow, QPushButton, QScrollArea,
    QStackedWidget, QVBoxLayout, QWidget, QKeySequenceEdit,
)

from .animation import AnimationPlayer
from .character import Character, CharacterError, MAX_IMAGE_PIXELS
from .state import AppSnapshot
from .ui_theme import APP_STYLESHEET, icon


class AspectImageLabel(QLabel):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._image = QImage()
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumSize(80, 80)
        self.setStyleSheet("background-color:#F7F4FA;border:1px solid #EEE9F2;border-radius:16px")

    def set_image(self, image: QImage | None) -> None:
        self._image = image or QImage()
        self._render()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._render()

    def _render(self) -> None:
        if self._image.isNull():
            self.setPixmap(QPixmap())
            return
        self.setPixmap(QPixmap.fromImage(self._image).scaled(
            self.contentsRect().size(), Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation))


class _AuditSignals(QObject):
    done = Signal(object)


class _AssetAudit(QRunnable):
    def __init__(self, character: Character) -> None:
        super().__init__()
        self.character = character
        self.signals = _AuditSignals()

    def run(self) -> None:
        paths = {f.path for clip in self.character.animations.values() for f in clip.frames}
        if self.character.preview:
            paths.add(self.character.preview)
        errors = []
        for path in sorted(paths):
            try:
                if not path.is_file():
                    raise OSError("파일 누락")
                reader = QImageReader(str(path))
                reader.setAutoTransform(True)
                size = reader.size()
                if size.isValid() and size.width() * size.height() > MAX_IMAGE_PIXELS:
                    raise ValueError("허용 이미지 크기 초과")
                image = reader.read()
                if image.isNull():
                    raise ValueError(reader.errorString())
            except (OSError, ValueError, RuntimeError) as exc:
                errors.append(f"{path.name}: {exc}")
        self.signals.done.emit({"total": len(paths), "errors": errors})


class ManagerWindow(QMainWindow):
    petVisibilityRequested = Signal(bool)
    sleepRequested = Signal()
    sizeRequested = Signal(int)
    alwaysOnTopRequested = Signal(bool)
    animationsRequested = Signal(bool)
    settingsApplyRequested = Signal(dict)
    characterRequested = Signal(str)
    quitRequested = Signal()

    PAGES = {"overview": 0, "pets": 1, "animations": 2, "behavior": 3, "settings": 4}
    TITLES = {
        "overview": ("동반자", "오늘도 곁에 머무는 작은 캐릭터"),
        "pets": ("캐릭터 라이브러리", "설치된 캐릭터를 살펴보고 현재 펫을 선택합니다."),
        "animations": ("애니메이션", "캐릭터 데이터의 움직임과 프레임 정보를 확인합니다."),
        "behavior": ("상황별 행동", "현재 연결된 트리거와 애니메이션을 확인합니다."),
        "settings": ("설정", "표시와 재생 환경을 조정합니다."),
    }

    def __init__(self, snapshot: AppSnapshot, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("ManagerWindow")
        self.setWindowTitle("DesktopPet · 관리")
        self.setMinimumSize(930, 620)
        self.resize(1120, 760)
        self.setStyleSheet(APP_STYLESHEET)
        self._snapshot = snapshot
        self._character_id = ""
        self._page = "overview"
        self._animation_name: str | None = None
        self._preview_player: AnimationPlayer | None = None
        self._audit_task: _AssetAudit | None = None
        self._settings_dirty = False

        center = QWidget(self)
        center.setObjectName("ManagerContent")
        root = QHBoxLayout(center)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(14)
        root.addWidget(self._sidebar())
        main = QVBoxLayout()
        main.setContentsMargins(8, 10, 8, 8)
        main.setSpacing(16)
        self.eyebrow = QLabel("DESKTOP COMPANION")
        self.eyebrow.setStyleSheet("color:#988BA8;font-size:10px;font-weight:700;letter-spacing:1px")
        self.title = QLabel()
        self.title.setStyleSheet("color:#39364A;font-size:25px;font-weight:700")
        self.subtitle = QLabel()
        self.subtitle.setProperty("role", "muted")
        self.subtitle.setWordWrap(True)
        header = QVBoxLayout()
        header.setSpacing(4)
        for widget in (self.eyebrow, self.title, self.subtitle):
            header.addWidget(widget)
        main.addLayout(header)
        self.stack = QStackedWidget()
        for builder in (self._overview, self._library, self._animations, self._behavior, self._settings):
            self.stack.addWidget(self._scroll(builder))
        main.addWidget(self.stack, 1)
        root.addLayout(main, 1)
        self.setCentralWidget(center)
        self.apply_snapshot(snapshot, reset_settings=True)
        self.open_page("overview")

    def _sidebar(self) -> QWidget:
        panel = QFrame()
        panel.setObjectName("ManagerCard")
        panel.setProperty("role", "card")
        panel.setStyleSheet(
            "QFrame#ManagerCard { background-color: rgba(255,255,255,236); border: 1px solid #E8E3EE; border-radius: 20px; }"
        )
        panel.setFixedWidth(218)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(14, 18, 14, 16)
        layout.setSpacing(8)
        brand = QHBoxLayout()
        mark = QLabel()
        mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mark.setFixedSize(38, 38)
        mark.setStyleSheet("color:#806AA9;background-color:#F0EBF8;border-radius:14px;font-size:20px")
        mark.setPixmap(icon("sparkles", "#806AA9", 20).pixmap(20, 20))
        brand.addWidget(mark)
        brand.addWidget(QLabel("DesktopPet"))
        brand.addStretch(1)
        layout.addLayout(brand)
        caption = QLabel("SOFT COMPANION")
        caption.setStyleSheet("color:#A49AAE;font-size:9px;font-weight:700;letter-spacing:1px;margin:4px")
        layout.addWidget(caption)
        self.nav: dict[str, QPushButton] = {}
        items = (("overview", "동반자", "sparkles"), ("pets", "캐릭터", "grid-2x2"),
                 ("animations", "애니메이션", "activity"), ("behavior", "상황별 행동", "mouse-pointer-click"),
                 ("settings", "설정", "settings-2"))
        for key, label, glyph in items:
            button = QPushButton(icon(glyph, "#766E82", 18), label)
            button.setCheckable(True)
            button.setProperty("role", "quiet")
            button.setAccessibleName(label)
            button.clicked.connect(lambda _=False, page=key: self.open_page(page))
            layout.addWidget(button)
            self.nav[key] = button
        layout.addStretch(1)
        note = QFrame()
        note.setObjectName("SidebarSoftCard")
        note.setProperty("role", "softCard")
        note.setStyleSheet(
            "QFrame#SidebarSoftCard { background-color: #F4F1F8; border: 1px solid #E8E3EE; border-radius: 16px; }"
        )
        note_layout = QVBoxLayout(note)
        note_layout.setContentsMargins(12, 10, 12, 10)
        note_layout.addWidget(QLabel("로컬에서 작동"))
        body = QLabel("캐릭터와 설정은 이 PC에 저장됩니다.")
        body.setProperty("role", "muted")
        body.setWordWrap(True)
        body.setStyleSheet("font-size:10px")
        note_layout.addWidget(body)
        layout.addWidget(note)
        return panel

    def _scroll(self, build) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.viewport().setStyleSheet("background-color: #F7F5FA;")
        content = QWidget()
        content.setStyleSheet("background-color: #F7F5FA;")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(1, 2, 8, 12)
        layout.setSpacing(16)
        build(layout)
        layout.addStretch(1)
        scroll.setWidget(content)
        return scroll

    @staticmethod
    def _card(margins=(18, 16, 18, 16)):
        frame = QFrame()
        frame.setProperty("role", "card")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(*margins)
        layout.setSpacing(10)
        return frame, layout

    @staticmethod
    def _heading(title: str, note: str = "") -> QWidget:
        box = QWidget()
        layout = QVBoxLayout(box)
        layout.setContentsMargins(0, 0, 0, 2)
        label = QLabel(title)
        label.setStyleSheet("font-size:15px;font-weight:650")
        layout.addWidget(label)
        if note:
            sub = QLabel(note)
            sub.setProperty("role", "muted")
            sub.setWordWrap(True)
            sub.setStyleSheet("font-size:11px")
            layout.addWidget(sub)
        return box

    @staticmethod
    def _button(text: str, glyph: str | None = None, primary=False) -> QPushButton:
        button = QPushButton(icon(glyph, "#FFFFFF" if primary else "#766E82", 18), text)
        if primary:
            button.setProperty("role", "primary")
            button.setStyleSheet(
                "QPushButton { color: white; background-color: #806AA9; border: 1px solid #806AA9; "
                "border-radius: 13px; padding: 9px 13px; min-height: 20px; font-weight: 600; }"
                "QPushButton:hover { background-color: #725C9B; border-color: #725C9B; }"
                "QPushButton:pressed { background-color: #655189; }"
                "QPushButton:disabled { color: #777080; background-color: #EAE6EF; border-color: #E1DCE8; }"
                "QPushButton:focus { border: 1px solid #9A86C3; }"
            )
        else:
            button.setStyleSheet(
                "QPushButton { color: #514A62; background-color: #FFFFFF; border: 1px solid #E4DEEB; "
                "border-radius: 13px; padding: 9px 13px; min-height: 20px; }"
                "QPushButton:hover { background-color: #F3EFF9; border-color: #D8CDE9; }"
                "QPushButton:pressed { background-color: #E8E0F2; }"
                "QPushButton:checked { color: #6D588F; background-color: #F0EBF8; border-color: #CFC1E4; }"
                "QPushButton:disabled { color: #777080; background-color: #F0EDF3; border-color: #E2DEE7; }"
                "QPushButton:focus { border: 1px solid #9A86C3; }"
            )
        button.style().unpolish(button)
        button.style().polish(button)
        button.setMinimumHeight(38)
        button.setAccessibleName(text)
        return button

    def _overview(self, page: QVBoxLayout) -> None:
        card, body = self._card((22, 20, 22, 20))
        row = QHBoxLayout()
        self.hero_image = AspectImageLabel()
        self.hero_image.setFixedSize(164, 168)
        row.addWidget(self.hero_image)
        copy = QVBoxLayout()
        self.hero_name = QLabel()
        self.hero_name.setStyleSheet("font-size:23px;font-weight:700")
        self.hero_meta = QLabel()
        self.hero_meta.setProperty("role", "muted")
        self.hero_description = QLabel()
        self.hero_description.setWordWrap(True)
        self.hero_description.setStyleSheet("color:#625E70;font-size:13px")
        self.hero_status = QLabel()
        self.hero_status.setStyleSheet("color:#6D588F;background-color:#F0EBF8;border-radius:11px;padding:7px 10px;font-size:11px;font-weight:600")
        self.hero_status.setMaximumWidth(250)
        for widget in (self.hero_name, self.hero_meta, self.hero_description):
            copy.addWidget(widget)
        copy.addWidget(self.hero_status, 0, Qt.AlignmentFlag.AlignLeft)
        copy.addStretch(1)
        row.addLayout(copy, 1)
        body.addLayout(row)
        page.addWidget(card)

        controls, controls_layout = self._card()
        controls_layout.addWidget(self._heading("빠른 조작", "펫의 표시와 행동을 바로 바꿉니다."))
        actions = QHBoxLayout()
        self.visibility_button = self._button("펫 숨기기", "eye-off", True)
        self.visibility_button.clicked.connect(lambda: self.petVisibilityRequested.emit(not self._snapshot.pet_visible))
        self.sleep_button = self._button("잠자기", "moon")
        self.sleep_button.clicked.connect(self.sleepRequested.emit)
        self.topmost_button = self._button("항상 위", "app-window")
        self.topmost_button.setCheckable(True)
        self.topmost_button.clicked.connect(
            lambda checked=False: self.alwaysOnTopRequested.emit(bool(checked))
        )
        for button in (self.visibility_button, self.sleep_button, self.topmost_button):
            actions.addWidget(button)
        controls_layout.addLayout(actions)
        page.addWidget(controls)
        state, state_layout = self._card()
        state_layout.addWidget(self._heading("현재 상태"))
        self.overview_status = QLabel()
        self.overview_status.setWordWrap(True)
        self.overview_status.setStyleSheet("color:#625E70;font-size:12px")
        state_layout.addWidget(self.overview_status)
        page.addWidget(state)

    def _library(self, page: QVBoxLayout) -> None:
        card, body = self._card()
        top = QHBoxLayout()
        top.addWidget(self._heading("설치된 캐릭터", "선택하면 현재 런타임의 캐릭터가 바뀝니다."), 1)
        self.library_count = QLabel()
        self.library_count.setProperty("role", "muted")
        top.addWidget(self.library_count, 0, Qt.AlignmentFlag.AlignTop)
        body.addLayout(top)
        self.character_grid = QGridLayout()
        self.character_grid.setHorizontalSpacing(12)
        self.character_grid.setVerticalSpacing(12)
        body.addLayout(self.character_grid)
        page.addWidget(card)
        package, package_body = self._card()
        package_body.addWidget(self._heading("캐릭터 패키지", "공유 패키지 기능은 후속 단계에서 제공됩니다."))
        row = QHBoxLayout()
        self.import_button = self._button("가져오기", "folder-open")
        self.import_button.setEnabled(False)
        self.import_button.setToolTip(".petpack 가져오기는 아직 구현되지 않았습니다")
        self.export_button = self._button("내보내기", "upload")
        self.export_button.setEnabled(False)
        self.export_button.setToolTip(".petpack 내보내기는 아직 구현되지 않았습니다")
        row.addWidget(self.import_button)
        row.addWidget(self.export_button)
        row.addStretch(1)
        package_body.addLayout(row)
        page.addWidget(package)

    def _character_image(self, character: Character) -> QImage | None:
        path = character.preview
        if path is None:
            clip = next(iter(character.animations.values()), None)
            path = clip.frames[0].path if clip and clip.frames else None
        if not path:
            return None
        try:
            from .character import load_image
            return load_image(str(path))
        except CharacterError:
            return None

    def _reload_library(self) -> None:
        while self.character_grid.count():
            item = self.character_grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        chars = self._snapshot.characters
        self.library_count.setText(f"{len(chars)}개")
        for i, character in enumerate(chars):
            card, body = self._card((13, 13, 13, 13))
            if character.id == self._snapshot.character.id:
                card.setObjectName("SelectedCharacterCard")
                card.setStyleSheet(
                    "QFrame#SelectedCharacterCard { background-color:#FBF9FE; border:1px solid #CFC1E4; border-radius:18px; }"
                )
            preview = AspectImageLabel()
            preview.setFixedHeight(156)
            preview.setMinimumWidth(210)
            preview.set_image(self._character_image(character))
            body.addWidget(preview)
            name = QLabel(character.name)
            name.setStyleSheet("font-size:15px;font-weight:650")
            body.addWidget(name)
            info = QLabel(f"{character.author or '제작자 미표시'} · v{character.version}")
            info.setProperty("role", "muted")
            info.setStyleSheet("font-size:11px")
            body.addWidget(info)
            desc = QLabel(character.description or "설명이 없습니다.")
            desc.setProperty("role", "muted")
            desc.setWordWrap(True)
            body.addWidget(desc)
            button = self._button("사용 중" if character.id == self._snapshot.character.id else "이 캐릭터 적용",
                                  "check" if character.id == self._snapshot.character.id else "sparkles",
                                  character.id == self._snapshot.character.id)
            button.setEnabled(character.id != self._snapshot.character.id)
            button.clicked.connect(lambda _=False, cid=character.id: self.characterRequested.emit(cid))
            body.addWidget(button)
            self.character_grid.addWidget(card, i // 2, i % 2)
        self.character_grid.setColumnStretch(0, 1)
        self.character_grid.setColumnStretch(1, 1)

    def _animations(self, page: QVBoxLayout) -> None:
        row = QHBoxLayout()
        list_card, list_body = self._card((14, 14, 14, 14))
        list_card.setMinimumWidth(205)
        list_card.setMaximumWidth(260)
        list_body.addWidget(self._heading("애니메이션 목록"))
        self.animation_list = QListWidget()
        self.animation_list.setAccessibleName("캐릭터 애니메이션 목록")
        self.animation_list.currentTextChanged.connect(self._select_animation)
        list_body.addWidget(self.animation_list, 1)
        row.addWidget(list_card)
        detail, body = self._card()
        self.animation_title = QLabel("애니메이션 선택")
        self.animation_title.setStyleSheet("font-size:16px;font-weight:650")
        body.addWidget(self.animation_title)
        self.animation_preview = AspectImageLabel()
        self.animation_preview.setMinimumHeight(210)
        self.animation_preview.setMaximumHeight(280)
        body.addWidget(self.animation_preview, 2)
        controls = QHBoxLayout()
        self.preview_play_button = self._button("미리보기 재생", "play", True)
        self.preview_play_button.clicked.connect(self._toggle_preview)
        self.preview_stop_button = self._button("정지", "pause")
        self.preview_stop_button.clicked.connect(self._stop_preview)
        controls.addWidget(self.preview_play_button)
        controls.addWidget(self.preview_stop_button)
        controls.addStretch(1)
        body.addLayout(controls)
        self.animation_meta = QLabel()
        self.animation_meta.setWordWrap(True)
        self.animation_meta.setStyleSheet("color:#625E70;font-size:12px")
        body.addWidget(self.animation_meta)
        self.frame_list = QListWidget()
        self.frame_list.setMaximumHeight(150)
        body.addWidget(self.frame_list)
        self.audit_button = self._button("현재 캐릭터 에셋 검사", "shield-check")
        self.audit_button.clicked.connect(self._audit_assets)
        body.addWidget(self.audit_button, 0, Qt.AlignmentFlag.AlignLeft)
        self.audit_status = QLabel("이미지 상태를 확인하려면 검사를 시작하세요.")
        self.audit_status.setProperty("role", "muted")
        self.audit_status.setWordWrap(True)
        body.addWidget(self.audit_status)
        row.addWidget(detail, 1)
        page.addLayout(row)

    def _select_animation(self, name: str) -> None:
        if name not in self._snapshot.character.animations:
            return
        self.preview_play_button.setEnabled(True)
        self.preview_stop_button.setEnabled(True)
        clip = self._snapshot.character.animations[name]
        self._animation_name = name
        self.animation_title.setText(name)
        self.frame_list.clear()
        for i, frame in enumerate(clip.frames, 1):
            self.frame_list.addItem(f"{i:02d}   {frame.path.name}   ·   {frame.duration_ms} ms")
        mode = {"loop": "반복", "once": "1회", "ping_pong": "왕복"}.get(clip.mode, clip.mode)
        self.animation_meta.setText(f"재생 방식  {mode}    ·    프레임 {len(clip.frames)}개    ·    합계 {sum(x.duration_ms for x in clip.frames):,} ms")
        if self._preview_player:
            self._preview_player.pause()
            self._preview_player.deleteLater()
        self._preview_player = AnimationPlayer(self._snapshot.character, self)
        self._preview_player.frameChanged.connect(self.animation_preview.set_image)
        self._preview_player.finished.connect(self._preview_finished)
        self._preview_player.play(name, force=True)
        self._preview_player.pause()
        self._set_preview_playing(False)

    def _reload_animations(self) -> None:
        self.animation_list.blockSignals(True)
        self.animation_list.clear()
        for name in self._snapshot.character.animations:
            self.animation_list.addItem(QListWidgetItem(name))
        self.animation_list.setCurrentRow(0)
        self.animation_list.blockSignals(False)
        if self.animation_list.count():
            self._select_animation(self.animation_list.currentItem().text())
        else:
            self.animation_title.setText("애니메이션 없음")
            self.frame_list.clear()
            self.animation_meta.clear()
            self.animation_preview.set_image(None)
            self.preview_play_button.setEnabled(False)
            self.preview_stop_button.setEnabled(False)

    def _toggle_preview(self) -> None:
        player = self._preview_player
        if not player or not self._animation_name:
            return
        if player.is_paused:
            if player.current_name != self._animation_name:
                player.play(self._animation_name, force=True)
            player.resume()
            self._set_preview_playing(True)
        else:
            player.pause()
            self._set_preview_playing(False)

    def _set_preview_playing(self, playing: bool) -> None:
        self.preview_play_button.setText("일시정지" if playing else "미리보기 재생")
        self.preview_play_button.setIcon(icon("pause" if playing else "play", "#FFFFFF", 18))

    def _preview_finished(self, _name: str) -> None:
        self._set_preview_playing(False)

    def _stop_preview(self) -> None:
        if self._preview_player:
            self._preview_player.pause()
        self._set_preview_playing(False)

    def _audit_assets(self) -> None:
        if self._audit_task:
            return
        self.audit_button.setEnabled(False)
        self.audit_status.setText("캐릭터 이미지 파일을 확인하고 있습니다…")
        self._audit_task = _AssetAudit(self._snapshot.character)
        self._audit_task.signals.done.connect(self._audit_done)
        QThreadPool.globalInstance().start(self._audit_task)

    def _audit_done(self, result: dict) -> None:
        self._audit_task = None
        self.audit_button.setEnabled(True)
        errors = result["errors"]
        if errors:
            self.audit_status.setStyleSheet("color:#A95E6D;font-size:11px")
            tail = f"\n외 {len(errors)-5}개" if len(errors) > 5 else ""
            self.audit_status.setText(f"문제 {len(errors)}개 · 정상 {result['total']-len(errors)}개\n" + "\n".join(errors[:5]) + tail)
        else:
            self.audit_status.setStyleSheet("color:#4E9579;font-size:11px")
            self.audit_status.setText(f"검사 완료 · 이미지 {result['total']}개가 정상적으로 열립니다.")

    def _behavior(self, page: QVBoxLayout) -> None:
        card, body = self._card()
        body.addWidget(self._heading("현재 트리거 연결", "manifest에 선언된 애니메이션과 현재 입력 경로를 함께 표시합니다."))
        self.trigger_list = QListWidget()
        self.trigger_list.setMinimumHeight(260)
        body.addWidget(self.trigger_list)
        page.addWidget(card)
        future, future_body = self._card()
        future_body.addWidget(self._heading("행동 편집", "행동 스케줄러가 준비되면 연결됩니다."))
        note = QLabel("현재는 트리거 매핑을 읽기 전용으로 확인할 수 있습니다. 규칙 추가와 실행 순서 변경은 아직 지원하지 않습니다.")
        note.setWordWrap(True)
        note.setProperty("role", "muted")
        future_body.addWidget(note)
        actions = QHBoxLayout()
        for text, tip in (("랜덤·확률 행동", "Stage 03 행동 스케줄러가 필요합니다"),
                          ("프로그램·키 반응", "이벤트 감지와 개인정보 보호 경계가 필요합니다"),
                          ("행동 체인·우선순위", "Stage 03 행동 스케줄러가 필요합니다")):
            button = self._button(text)
            button.setEnabled(False)
            button.setToolTip(tip)
            actions.addWidget(button)
        future_body.addLayout(actions)
        page.addWidget(future)

    def _reload_triggers(self) -> None:
        self.trigger_list.clear()
        labels = {"mouse_enter": "포인터 진입", "mouse_leave": "포인터 이탈", "drag": "펫 드래그/크기 조절",
                  "click": "펫 클릭", "sleep": "수면 요청", "wake": "깨우기 요청"}
        cond = {"character_id": "캐릭터 ID", "pet_visible": "펫 표시", "controller_visible": "컨트롤러 표시",
                "cursor_over": "포인터가 펫 위", "is_sleeping": "수면 중", "always_on_top": "항상 위"}
        if not self._snapshot.character.triggers:
            self.trigger_list.addItem("등록된 트리거가 없습니다.")
            return
        for event, trigger in self._snapshot.character.triggers.items():
            source = "실행 경로 연결" if event in labels else "현재 입력 경로 없음"
            when = ", ".join(f"{cond.get(k,k)} = {v}" for k,v in trigger.when.items()) or "추가 조건 없음"
            self.trigger_list.addItem(QListWidgetItem(
                f"{labels.get(event,event)}  →  {trigger.animation}\n{source} · 우선순위 {trigger.priority} · {when}"))

    def _settings(self, page: QVBoxLayout) -> None:
        card, body = self._card()
        body.addWidget(self._heading("일반", "현재 런타임에서 지원하는 표시와 재생 설정입니다."))
        form = QFormLayout()
        form.setHorizontalSpacing(18)
        form.setVerticalSpacing(15)
        self.hotkey_edit = QKeySequenceEdit()
        self.hotkey_edit.setMaximumSequenceLength(1)
        self.hotkey_edit.setAccessibleName("펫 표시 전역 단축키")
        self.hotkey_edit.setToolTip("점유된 단축키 조합은 등록되지 않습니다")
        form.addRow("표시 단축키", self.hotkey_edit)
        self.speed_edit = QDoubleSpinBox()
        self.speed_edit.setRange(0.1, 4.0)
        self.speed_edit.setDecimals(2)
        self.speed_edit.setSingleStep(0.25)
        self.speed_edit.setSuffix("×")
        self.speed_edit.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        form.addRow("애니메이션 속도", self.speed_edit)
        self.animation_enabled_edit = QCheckBox("캐릭터 애니메이션 재생")
        form.addRow("재생", self.animation_enabled_edit)
        self.topmost_edit = QCheckBox("다른 일반 창 위에 펫 표시")
        form.addRow("창 표시", self.topmost_edit)
        body.addLayout(form)
        note = QLabel("키 입력 문장은 수집하지 않습니다. 단축키 조합만 등록합니다.")
        note.setProperty("role", "muted")
        body.addWidget(note)
        page.addWidget(card)
        future, future_body = self._card()
        future_body.addWidget(self._heading("후속 설정", "실제 기능이 연결되기 전까지 변경할 수 없습니다."))
        self.autostart_edit = QCheckBox("Windows 로그인 시 자동 실행")
        self.autostart_edit.setEnabled(False)
        self.autostart_edit.setToolTip("후속 배포 단계에서 구현합니다")
        self.idle_edit = QCheckBox("컴퓨터 유휴 상태에 반응")
        self.idle_edit.setEnabled(False)
        self.idle_edit.setToolTip("행동 엔진 단계에서 구현합니다")
        future_body.addWidget(self.autostart_edit)
        future_body.addWidget(self.idle_edit)
        page.addWidget(future)
        row = QHBoxLayout()
        self.settings_cancel = self._button("변경 취소")
        self.settings_cancel.clicked.connect(self._reset_settings_draft)
        self.settings_apply = self._button("변경 적용", "check", True)
        self.settings_apply.clicked.connect(self._apply_settings)
        self.settings_feedback = QLabel()
        self.settings_feedback.setWordWrap(True)
        row.addWidget(self.settings_cancel)
        row.addWidget(self.settings_apply)
        row.addWidget(self.settings_feedback, 1)
        page.addLayout(row)
        for widget in (self.hotkey_edit, self.speed_edit, self.animation_enabled_edit, self.topmost_edit):
            signal = (widget.keySequenceChanged if isinstance(widget, QKeySequenceEdit)
                      else widget.valueChanged if isinstance(widget, QDoubleSpinBox) else widget.toggled)
            signal.connect(lambda *_: self._mark_dirty())

    def _mark_dirty(self) -> None:
        self._settings_dirty = True
        self.settings_feedback.setText("적용 전 변경 사항")

    def _apply_settings(self) -> None:
        self.settingsApplyRequested.emit({
            "global_hotkey": self.hotkey_edit.keySequence().toString(QKeySequence.SequenceFormat.PortableText),
            "animation_speed": self.speed_edit.value(),
            "animations_enabled": self.animation_enabled_edit.isChecked(),
            "always_on_top": self.topmost_edit.isChecked(),
        })

    def _load_settings(self) -> None:
        self.hotkey_edit.setKeySequence(QKeySequence(self._snapshot.global_hotkey))
        self.speed_edit.setValue(self._snapshot.animation_speed)
        self.animation_enabled_edit.setChecked(self._snapshot.animations_enabled)
        self.topmost_edit.setChecked(self._snapshot.always_on_top)
        self.settings_feedback.clear()
        self._settings_dirty = False

    def _reset_settings_draft(self) -> None:
        self._load_settings()
        self.settings_feedback.setText("변경 사항을 취소했습니다.")

    def apply_snapshot(self, snapshot: AppSnapshot, reset_settings: bool = False) -> None:
        previous = self._character_id
        self._snapshot = snapshot
        self._character_id = snapshot.character.id
        self.hero_name.setText(snapshot.character.name)
        self.hero_meta.setText(f"{snapshot.character.author or '제작자 미표시'} · v{snapshot.character.version}")
        self.hero_description.setText(snapshot.character.description or "캐릭터 설명이 없습니다.")
        self.hero_image.set_image(self._character_image(snapshot.character))
        self.hero_status.setText("표시 중" if snapshot.pet_visible else "숨김")
        self.visibility_button.setText("펫 숨기기" if snapshot.pet_visible else "펫 표시")
        self.visibility_button.setIcon(icon("eye-off" if snapshot.pet_visible else "eye", "#FFFFFF", 18))
        self.sleep_button.setText("깨우기" if snapshot.sleeping else "잠자기")
        self.sleep_button.setIcon(icon("sun" if snapshot.sleeping else "moon", "#766E82", 18))
        can_sleep = "sleep" in snapshot.character.triggers and "wake" in snapshot.character.triggers
        self.sleep_button.setEnabled(can_sleep)
        self.sleep_button.setToolTip("수면 전환" if can_sleep else "이 캐릭터는 수면을 지원하지 않습니다")
        self.topmost_button.setChecked(snapshot.always_on_top)
        self.overview_status.setText(
            f"{snapshot.character.name} · {snapshot.current_animation or '애니메이션 대기'}\n"
            f"펫 {'표시' if snapshot.pet_visible else '숨김'} · 컨트롤러 {'표시' if snapshot.controller_visible else '숨김'} · "
            f"항상 위 {'켜짐' if snapshot.always_on_top else '꺼짐'} · "
            f"애니메이션 {'사용' if snapshot.animations_enabled else '중지'} · 재생 속도 {snapshot.animation_speed:.2f}×")
        if previous != snapshot.character.id:
            self._reload_library()
            self._reload_animations()
            self._reload_triggers()
        elif not self.character_grid.count():
            self._reload_library()
        if reset_settings or not self._settings_dirty:
            self._load_settings()

    def open_page(self, page: str) -> None:
        if page not in self.PAGES:
            return
        if self._page == "animations" and page != "animations" and self._preview_player:
            self._preview_player.pause()
            self._set_preview_playing(False)
        self._page = page
        self.stack.setCurrentIndex(self.PAGES[page])
        title, subtitle = self.TITLES[page]
        self.title.setText(title)
        self.subtitle.setText(subtitle)
        for key, button in self.nav.items():
            button.setChecked(key == page)
        if page == "animations" and not self.animation_list.count():
            self._reload_animations()

    def page_names(self) -> tuple[str, ...]:
        return tuple(self.PAGES)

    @property
    def current_page(self) -> str:
        return self._page

    def show_error(self, message: str) -> None:
        self.open_page("settings")
        self.settings_feedback.setStyleSheet("color:#A95E6D;font-size:11px")
        self.settings_feedback.setText(message)

    def shutdown(self) -> None:
        if self._preview_player:
            self._preview_player.pause()
            self._preview_player.deleteLater()
            self._preview_player = None
        self.hide()
        self.deleteLater()

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._preview_player:
            self._preview_player.pause()
        if self._page == "animations":
            self._set_preview_playing(False)
        self.hide()
        event.ignore()
