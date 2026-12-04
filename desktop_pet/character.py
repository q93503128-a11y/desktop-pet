from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from collections import OrderedDict
from pathlib import Path, PurePosixPath
from typing import Any

from PySide6.QtCore import QSize
from PySide6.QtGui import QImage, QImageReader

log = logging.getLogger(__name__)
MAX_MANIFEST_BYTES = 1024 * 1024
MAX_ANIMATIONS = 128
MAX_FRAMES_PER_ANIMATION = 1000
MAX_IMAGE_PIXELS = 8_388_608
IMAGE_CACHE_BYTES = 48 * 1024 * 1024
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
_image_cache: OrderedDict[str, QImage] = OrderedDict()
_image_cache_size = 0


class CharacterError(ValueError):
    pass


@dataclass(frozen=True)
class Frame:
    path: Path
    duration_ms: int


@dataclass(frozen=True)
class Animation:
    name: str
    frames: tuple[Frame, ...]
    mode: str
    transition_ms: int


@dataclass(frozen=True)
class Trigger:
    animation: str
    priority: int
    when: dict[str, Any]


@dataclass(frozen=True)
class Character:
    id: str
    name: str
    author: str
    description: str
    version: str
    root: Path
    preview: Path | None
    default_size: int
    default_animation: str
    animations: dict[str, Animation]
    triggers: dict[str, Trigger]


def _safe_asset_path(root: Path, raw: Any, label: str, required_suffixes: tuple[str, ...] = ()) -> Path:
    if not isinstance(raw, str) or not raw.strip():
        raise CharacterError(f"{label}: 에셋 경로가 비어 있습니다.")
    normalized = raw.replace("\\", "/")
    rel = PurePosixPath(normalized)
    if rel.is_absolute() or any(part in ("", ".", "..") for part in rel.parts) or ":" in normalized:
        raise CharacterError(f"{label}: 캐릭터 폴더 바깥 경로는 허용되지 않습니다.")
    candidate = (root / Path(*rel.parts)).resolve(strict=True)
    if not candidate.is_relative_to(root.resolve()) or not candidate.is_file():
        raise CharacterError(f"{label}: 유효한 캐릭터 에셋 파일이 아닙니다.")
    if required_suffixes and candidate.suffix.lower() not in required_suffixes:
        raise CharacterError(f"{label}: 허용되지 않는 이미지 형식입니다.")
    return candidate


def load_character(manifest_path: Path) -> Character:
    manifest_path = manifest_path.resolve(strict=True)
    if manifest_path.name.lower() != "character.json":
        raise CharacterError("캐릭터 설명 파일 이름은 character.json이어야 합니다.")
    root = manifest_path.parent.resolve(strict=True)
    if manifest_path.stat().st_size > MAX_MANIFEST_BYTES:
        raise CharacterError("캐릭터 설명 파일이 너무 큽니다.")
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise CharacterError(f"캐릭터 JSON을 읽지 못했습니다: {exc}") from exc
    if not isinstance(data, dict):
        raise CharacterError("캐릭터 설명의 최상위 값은 JSON 객체여야 합니다.")
    if data.get("schema_version") != 1:
        raise CharacterError("지원하지 않는 캐릭터 데이터 버전입니다.")

    character_id = data.get("id")
    if not isinstance(character_id, str) or not SLUG_RE.fullmatch(character_id):
        raise CharacterError("캐릭터 ID는 영문 소문자, 숫자, 밑줄, 하이픈만 사용할 수 있습니다.")
    if character_id != root.name:
        raise CharacterError("캐릭터 ID와 폴더 이름이 일치하지 않습니다.")
    raw_animations = data.get("animations")
    if not isinstance(raw_animations, dict) or not raw_animations or len(raw_animations) > MAX_ANIMATIONS:
        raise CharacterError("애니메이션 목록이 없거나 허용 범위를 넘었습니다.")

    animations: dict[str, Animation] = {}
    for name, raw_clip in raw_animations.items():
        if not isinstance(name, str) or not name.strip() or len(name) > 96:
            raise CharacterError("애니메이션 이름이 올바르지 않습니다.")
        if not isinstance(raw_clip, dict):
            raise CharacterError(f"{name}: 애니메이션 설명이 객체가 아닙니다.")
        raw_frames = raw_clip.get("frames")
        if not isinstance(raw_frames, list) or not raw_frames or len(raw_frames) > MAX_FRAMES_PER_ANIMATION:
            raise CharacterError(f"{name}: 프레임 목록이 비어 있거나 너무 깁니다.")
        frames: list[Frame] = []
        for index, raw_frame in enumerate(raw_frames):
            if not isinstance(raw_frame, dict):
                raise CharacterError(f"{name} 프레임 {index + 1}: 설명이 객체가 아닙니다.")
            try:
                duration = int(raw_frame.get("duration_ms", 100))
            except (ValueError, TypeError) as exc:
                raise CharacterError(f"{name} 프레임 {index + 1}: 재생 시간이 숫자가 아닙니다.") from exc
            if not 16 <= duration <= 60_000:
                raise CharacterError(f"{name} 프레임 {index + 1}: 재생 시간은 16~60000ms여야 합니다.")
            path = _safe_asset_path(
                root,
                raw_frame.get("src"),
                f"{name} 프레임 {index + 1}",
                (".png", ".webp"),
            )
            frames.append(Frame(path, duration))
        mode = raw_clip.get("playback", "loop")
        if mode not in ("loop", "once", "ping_pong"):
            raise CharacterError(f"{name}: 재생 방식은 loop, once 또는 ping_pong이어야 합니다.")
        try:
            transition = int(raw_clip.get("transition_ms", 120))
        except (ValueError, TypeError) as exc:
            raise CharacterError(f"{name}: 전환 시간이 숫자가 아닙니다.") from exc
        if not 0 <= transition <= 2000:
            raise CharacterError(f"{name}: 전환 시간은 0~2000ms여야 합니다.")
        animations[name] = Animation(name, tuple(frames), mode, transition)

    default_animation = data.get("default_animation")
    if default_animation not in animations:
        raise CharacterError("기본 애니메이션이 목록에 없습니다.")
    raw_triggers = data.get("triggers", {})
    if not isinstance(raw_triggers, dict) or len(raw_triggers) > 256:
        raise CharacterError("트리거 목록이 올바르지 않습니다.")
    triggers: dict[str, Trigger] = {}
    for event, raw_trigger in raw_triggers.items():
        if not isinstance(event, str) or not event.strip() or len(event) > 96:
            raise CharacterError("트리거 이름이 올바르지 않습니다.")
        if isinstance(raw_trigger, str):
            clip_name, priority, conditions = raw_trigger, 0, {}
        elif isinstance(raw_trigger, dict):
            clip_name = raw_trigger.get("animation")
            priority = raw_trigger.get("priority", 0)
            conditions = raw_trigger.get("when", {})
        else:
            raise CharacterError(f"{event}: 트리거 설명이 올바르지 않습니다.")
        if clip_name not in animations:
            raise CharacterError(f"{event}: 등록되지 않은 애니메이션입니다.")
        try:
            priority = int(priority)
        except (ValueError, TypeError) as exc:
            raise CharacterError(f"{event}: 우선순위가 숫자가 아닙니다.") from exc
        if not 0 <= priority <= 100:
            raise CharacterError(f"{event}: 우선순위는 0~100이어야 합니다.")
        if not isinstance(conditions, dict) or len(conditions) > 32:
            raise CharacterError(f"{event}: 조건 목록이 올바르지 않습니다.")
        if any(
            not isinstance(key, str)
            or not key.strip()
            or not isinstance(value, (bool, int, float, str))
            or (isinstance(value, str) and len(value) > 96)
            for key, value in conditions.items()
        ):
            raise CharacterError(f"{event}: 조건은 짧은 문자열 또는 숫자 값이어야 합니다.")
        triggers[event] = Trigger(clip_name, priority, dict(conditions))

    raw_preview = data.get("preview")
    preview = _safe_asset_path(root, raw_preview, "미리보기", (".png", ".webp")) if raw_preview else None
    try:
        default_size = max(64, min(720, int(data.get("default_size", 168))))
    except (ValueError, TypeError):
        default_size = 168
    return Character(
        id=character_id,
        name=str(data.get("name", character_id))[:128],
        author=str(data.get("author", ""))[:128],
        description=str(data.get("description", ""))[:512],
        version=str(data.get("version", "1.0.0"))[:48],
        root=root,
        preview=preview,
        default_size=default_size,
        default_animation=default_animation,
        animations=animations,
        triggers=triggers,
    )


def load_image(path_string: str) -> QImage:
    global _image_cache_size
    cached = _image_cache.pop(path_string, None)
    if cached is not None:
        _image_cache[path_string] = cached
        return cached
    reader = QImageReader(path_string)
    reader.setAutoTransform(True)
    size: QSize = reader.size()
    if size.isValid() and size.width() * size.height() > MAX_IMAGE_PIXELS:
        raise CharacterError(f"이미지가 허용 크기를 넘습니다: {Path(path_string).name}")
    image = reader.read()
    if image.isNull():
        raise CharacterError(f"이미지를 읽지 못했습니다: {Path(path_string).name} ({reader.errorString()})")
    image = image.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    byte_count = image.sizeInBytes()
    if byte_count <= IMAGE_CACHE_BYTES:
        while _image_cache and _image_cache_size + byte_count > IMAGE_CACHE_BYTES:
            _, evicted = _image_cache.popitem(last=False)
            _image_cache_size -= evicted.sizeInBytes()
        _image_cache[path_string] = image
        _image_cache_size += byte_count
    return image


def clear_image_cache() -> None:
    global _image_cache_size
    _image_cache.clear()
    _image_cache_size = 0


def scan_characters(folder: Path) -> tuple[dict[str, Character], list[str]]:
    characters: dict[str, Character] = {}
    errors: list[str] = []
    if not folder.exists():
        return characters, [f"캐릭터 폴더가 없습니다: {folder}"]
    for child in sorted(folder.iterdir()):
        if not child.is_dir() or child.is_symlink():
            continue
        manifest = child / "character.json"
        if not manifest.is_file():
            continue
        try:
            character = load_character(manifest)
            characters[character.id] = character
        except (OSError, CharacterError) as exc:
            message = f"{child.name}: {exc}"
            log.warning(message)
            errors.append(message)
    return characters, errors
