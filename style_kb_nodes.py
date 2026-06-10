"""ComfyUI 风格技法知识库节点实现。

包含:
- StyleKnowledgeBaseLoader: 加载知识库并输出元信息
- StyleTechniqueByName: 通过风格名取一条技法项
- StyleTechniqueByKeyword: 关键词搜索并返回 top-k
- StyleTechniqueByFilter: 按技法维度(线条/材质/形体/色彩)过滤
- StyleTechniqueRandom: 随机采样一条或多条
- StyleTechniquePromptBuilder: 将多条技法项拼接成最终 Prompt 字符串
- StyleTechniqueListAll: 输出所有风格名
"""

from __future__ import annotations

import json
import random
from typing import Any, Dict, List, Optional, Tuple

try:
    from .style_kb_loader import KnowledgeBase, TechniqueEntry, load_knowledge_base
except ImportError:
    # 直接运行脚本 (非包模式)
    from style_kb_loader import KnowledgeBase, TechniqueEntry, load_knowledge_base  # type: ignore


# ---------------------------------------------------------------------------
# 工具
# ---------------------------------------------------------------------------


def _to_comfystring(s: str) -> str:
    return str(s)


def _serialize_entries(entries: List[TechniqueEntry]) -> str:
    """把若干条目序列化为 JSON 字符串, 便于在节点间传递 (STRING 槽)。"""
    return json.dumps([e.as_dict() for e in entries], ensure_ascii=False)


def _serialize_entry(entry: TechniqueEntry) -> str:
    return json.dumps(entry.as_dict(), ensure_ascii=False)


def _entry_to_text_summary(entry: TechniqueEntry) -> str:
    """用于调试 / 显示的单行文本。"""
    aliases = "/".join(entry.aliases) if entry.aliases else "-"
    return f"[{entry.style_special_word} ({aliases})] {entry.prompt_phrase}"


# ---------------------------------------------------------------------------
# 节点基类 —— 统一处理知识库加载
# ---------------------------------------------------------------------------


class _KBMixin:
    @classmethod
    def _kb(cls, json_path: str) -> KnowledgeBase:
        path = (json_path or "").strip() or None
        return load_knowledge_base(path)


# ---------------------------------------------------------------------------
# StyleKnowledgeBaseLoader
# ---------------------------------------------------------------------------


class StyleKnowledgeBaseLoader(_KBMixin):
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {},
            "optional": {
                "json_path": ("STRING", {"default": "", "multiline": False}),
            },
        }

    RETURN_TYPES = ("INT", "STRING", "STRING", "STRING")
    RETURN_NAMES = ("entry_count", "entry_count_text", "style_names_json", "source_json")
    FUNCTION = "do_it"
    CATEGORY = "style-technique-kb"
    OUTPUT_NODE = True

    def do_it(self, json_path: str = ""):
        kb = self._kb(json_path)
        names = kb.all_style_names()
        source_str = json.dumps(kb.source_info, ensure_ascii=False)
        return {
            "ui": {
                "entry_count": [len(names)],
                "style_names": [_to_comfystring("\n".join(names))],
                "source": [_to_comfystring(source_str)],
            },
            "result": (
                len(names),
                _to_comfystring(str(len(names))),
                _to_comfystring(json.dumps(names, ensure_ascii=False)),
                _to_comfystring(source_str),
            ),
        }


# ---------------------------------------------------------------------------
# StyleTechniqueByName
# ---------------------------------------------------------------------------


class StyleTechniqueByName(_KBMixin):
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "style_name": ("STRING", {"default": "", "multiline": False}),
            },
            "optional": {
                "json_path": ("STRING", {"default": "", "multiline": False}),
            },
        }

    RETURN_TYPES = ("STRING", "STRING", "STRING", "STRING")
    RETURN_NAMES = ("prompt_phrase", "style_name", "aliases_json", "entry_json")
    FUNCTION = "do_it"
    CATEGORY = "style-technique-kb"

    def do_it(self, style_name: str, json_path: str = ""):
        kb = self._kb(json_path)
        entry = kb.find_by_name(style_name.strip())
        if entry is None:
            return ("", style_name, "[]", "{}")
        return (
            _to_comfystring(entry.prompt_phrase),
            _to_comfystring(entry.style_special_word),
            _to_comfystring(json.dumps(entry.aliases, ensure_ascii=False)),
            _to_comfystring(_serialize_entry(entry)),
        )


# ---------------------------------------------------------------------------
# StyleTechniqueByKeyword
# ---------------------------------------------------------------------------


class StyleTechniqueByKeyword(_KBMixin):
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "query": ("STRING", {"default": "", "multiline": True}),
                "top_k": ("INT", {"default": 3, "min": 1, "max": 50, "step": 1}),
            },
            "optional": {
                "json_path": ("STRING", {"default": "", "multiline": False}),
            },
        }

    RETURN_TYPES = ("STRING", "STRING", "STRING", "INT")
    RETURN_NAMES = ("prompts_joined", "entries_json", "scores_json", "hit_count")
    FUNCTION = "do_it"
    CATEGORY = "style-technique-kb"

    def do_it(self, query: str, top_k: int, json_path: str = ""):
        kb = self._kb(json_path)
        hits = kb.search_by_keyword(query, top_k=top_k)
        entries = [e for e, _ in hits]
        scores = [round(s, 3) for _, s in hits]
        joined = "，".join(e.prompt_phrase for e in entries) if entries else ""
        return (
            _to_comfystring(joined),
            _to_comfystring(_serialize_entries(entries)),
            _to_comfystring(json.dumps(scores, ensure_ascii=False)),
            len(entries),
        )


# ---------------------------------------------------------------------------
# StyleTechniqueByFilter
# ---------------------------------------------------------------------------


class StyleTechniqueByFilter(_KBMixin):
    @classmethod
    def INPUT_TYPES(cls):
        kb_optional = _try_peek_default_kb()
        lines = [""] + (kb_optional.line_values if kb_optional else [])
        brushes = [""] + (kb_optional.brush_material_values if kb_optional else [])
        forms = [""] + (kb_optional.form_values if kb_optional else [])
        colors = [""] + (kb_optional.color_values if kb_optional else [])
        return {
            "required": {
                "line_technique": (lines,),
                "brush_material": (brushes,),
                "form_technique": (forms,),
                "color_technique": (colors,),
                "limit": ("INT", {"default": 10, "min": 1, "max": 200, "step": 1}),
            },
            "optional": {
                "json_path": ("STRING", {"default": "", "multiline": False}),
            },
        }

    RETURN_TYPES = ("STRING", "STRING", "INT", "STRING")
    RETURN_NAMES = ("prompts_joined", "entries_json", "hit_count", "style_names_json")
    FUNCTION = "do_it"
    CATEGORY = "style-technique-kb"

    def do_it(
        self,
        line_technique: str,
        brush_material: str,
        form_technique: str,
        color_technique: str,
        limit: int,
        json_path: str = "",
    ):
        kb = self._kb(json_path)
        matched = kb.filter_by_dimensions(
            line=line_technique,
            brush_material=brush_material,
            form=form_technique,
            color=color_technique,
        )
        matched = matched[: max(1, limit)]
        joined = "，".join(e.prompt_phrase for e in matched) if matched else ""
        names = [e.style_special_word for e in matched]
        return (
            _to_comfystring(joined),
            _to_comfystring(_serialize_entries(matched)),
            len(matched),
            _to_comfystring(json.dumps(names, ensure_ascii=False)),
        )


# ---------------------------------------------------------------------------
# StyleTechniqueRandom
# ---------------------------------------------------------------------------


class StyleTechniqueRandom(_KBMixin):
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "count": ("INT", {"default": 1, "min": 1, "max": 50, "step": 1}),
                "seed": ("INT", {"default": 0, "min": 0, "max": 2**31 - 1, "step": 1}),
            },
            "optional": {
                "json_path": ("STRING", {"default": "", "multiline": False}),
            },
        }

    RETURN_TYPES = ("STRING", "STRING", "STRING")
    RETURN_NAMES = ("prompts_joined", "style_names_json", "entries_json")
    FUNCTION = "do_it"
    CATEGORY = "style-technique-kb"

    def do_it(self, count: int, seed: int, json_path: str = ""):
        kb = self._kb(json_path)
        rng = random.Random(seed)
        pool = list(kb.entries)
        rng.shuffle(pool)
        picked = pool[: max(1, count)]
        joined = "，".join(e.prompt_phrase for e in picked) if picked else ""
        names = [e.style_special_word for e in picked]
        return (
            _to_comfystring(joined),
            _to_comfystring(json.dumps(names, ensure_ascii=False)),
            _to_comfystring(_serialize_entries(picked)),
        )


# ---------------------------------------------------------------------------
# StyleTechniquePromptBuilder
# ---------------------------------------------------------------------------


class StyleTechniquePromptBuilder:
    """把多条输入(风格名 / entries_json / 自定义文本) 拼接成最终 Prompt。"""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {},
            "optional": {
                "style_name_a": ("STRING", {"default": "", "multiline": False}),
                "style_name_b": ("STRING", {"default": "", "multiline": False}),
                "style_name_c": ("STRING", {"default": "", "multiline": False}),
                "entries_json": ("STRING", {"default": "", "multiline": True}),
                "extra_text": ("STRING", {"default": "", "multiline": True}),
                "separator": ("STRING", {"default": "，", "multiline": False}),
                "json_path": ("STRING", {"default": "", "multiline": False}),
            },
        }

    RETURN_TYPES = ("STRING", "STRING", "INT")
    RETURN_NAMES = ("prompt", "debug_text", "count")
    FUNCTION = "do_it"
    CATEGORY = "style-technique-kb"

    def do_it(
        self,
        style_name_a: str = "",
        style_name_b: str = "",
        style_name_c: str = "",
        entries_json: str = "",
        extra_text: str = "",
        separator: str = "，",
        json_path: str = "",
    ):
        kb = load_knowledge_base(json_path.strip() or None)
        pieces: List[str] = []
        debug: List[str] = []

        for name in [style_name_a, style_name_b, style_name_c]:
            name = (name or "").strip()
            if not name:
                continue
            entry = kb.find_by_name(name)
            if entry is None:
                debug.append(f"[未找到: {name}]")
                continue
            pieces.append(entry.prompt_phrase)
            debug.append(_entry_to_text_summary(entry))

        entries_json = (entries_json or "").strip()
        if entries_json:
            try:
                data = json.loads(entries_json)
                if isinstance(data, dict):
                    data = [data]
                for item in data:
                    if isinstance(item, dict) and "prompt_phrase" in item:
                        pieces.append(str(item["prompt_phrase"]))
                        debug.append(
                            f"[{item.get('style_special_word', '?')}] {item.get('prompt_phrase', '')}"
                        )
            except json.JSONDecodeError:
                debug.append("[entries_json 解析失败, 忽略]")

        extra_text = (extra_text or "").strip()
        if extra_text:
            pieces.append(extra_text)
            debug.append(f"[额外文本]: {extra_text}")

        sep = separator if separator else "，"
        prompt = sep.join([p for p in pieces if p])
        return (
            _to_comfystring(prompt),
            _to_comfystring("\n".join(debug)),
            len(pieces),
        )


# ---------------------------------------------------------------------------
# StyleTechniqueListAll
# ---------------------------------------------------------------------------


class StyleTechniqueListAll(_KBMixin):
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {},
            "optional": {
                "json_path": ("STRING", {"default": "", "multiline": False}),
            },
        }

    RETURN_TYPES = ("STRING", "STRING", "INT")
    RETURN_NAMES = ("style_names_json", "style_names_newline", "count")
    FUNCTION = "do_it"
    CATEGORY = "style-technique-kb"
    OUTPUT_NODE = True

    def do_it(self, json_path: str = ""):
        kb = self._kb(json_path)
        names = kb.all_style_names()
        return {
            "ui": {
                "count": [len(names)],
                "names": [_to_comfystring("\n".join(names))],
            },
            "result": (
                _to_comfystring(json.dumps(names, ensure_ascii=False)),
                _to_comfystring("\n".join(names)),
                len(names),
            ),
        }


# ---------------------------------------------------------------------------
# 帮助函数
# ---------------------------------------------------------------------------


def _try_peek_default_kb() -> Optional[KnowledgeBase]:
    try:
        return load_knowledge_base(None)
    except Exception:
        return None


# ComfyUI 约定: 允许中间类型 (自定义 Python 对象) 通过 KB 槽传递。
# 声明 KB 类型, 避免 ComfyUI 将其视为未定义。
KB = object  # noqa: N816
