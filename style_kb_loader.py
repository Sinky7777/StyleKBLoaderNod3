"""风格知识库的加载 / 缓存与索引模块。

负责:
1. 读取 style_technique_knowledge_base_副本.json
2. 建立风格名 -> 条目索引、关键词倒排索引
3. 提供简单的 TF 打分

为上层节点使用统一的缓存单例，避免重复加载。
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple


# ---------------------------------------------------------------------------
# 数据类
# ---------------------------------------------------------------------------


@dataclass
class TechniqueEntry:
    style_special_word: str
    aliases: List[str]
    prompt_phrase: str
    techniques: List[Dict[str, str]]
    search_text: str
    raw: Dict[str, Any]

    def as_dict(self) -> Dict[str, Any]:
        return {
            "style_special_word": self.style_special_word,
            "aliases": list(self.aliases),
            "prompt_phrase": self.prompt_phrase,
            "techniques": [dict(t) for t in self.techniques],
            "search_text": self.search_text,
        }


@dataclass
class KnowledgeBase:
    schema_version: str = ""
    generated_at: str = ""
    source_info: Dict[str, Any] = field(default_factory=dict)
    entries: List[TechniqueEntry] = field(default_factory=list)
    by_name: Dict[str, TechniqueEntry] = field(default_factory=dict)
    by_alias: Dict[str, TechniqueEntry] = field(default_factory=dict)
    token_index: Dict[str, List[str]] = field(default_factory=dict)
    line_values: List[str] = field(default_factory=list)
    brush_material_values: List[str] = field(default_factory=list)
    form_values: List[str] = field(default_factory=list)
    color_values: List[str] = field(default_factory=list)

    # ------------------------------------------------------------------
    # 查询接口
    # ------------------------------------------------------------------
    def all_style_names(self) -> List[str]:
        return [e.style_special_word for e in self.entries]

    def find_by_name(self, name: str) -> Optional[TechniqueEntry]:
        if not name:
            return None
        if name in self.by_name:
            return self.by_name[name]
        if name in self.by_alias:
            return self.by_alias[name]
        # 回退: 包含匹配
        for e in self.entries:
            if name in e.style_special_word or any(name in a for a in e.aliases):
                return e
        return None

    def search_by_keyword(
        self,
        query: str,
        top_k: int = 5,
    ) -> List[Tuple[TechniqueEntry, float]]:
        query = (query or "").strip()
        if not query:
            return []
        tokens = _tokenize(query)
        if not tokens:
            return []

        scored: List[Tuple[TechniqueEntry, float]] = []
        for entry in self.entries:
            haystack = (
                entry.style_special_word
                + " "
                + " ".join(entry.aliases or [])
                + " "
                + entry.search_text
            )
            haystack_tokens = set(_tokenize(haystack))
            if not haystack_tokens:
                continue
            score = 0.0
            for tok in tokens:
                if tok in entry.style_special_word:
                    score += 5.0
                for alias in entry.aliases or []:
                    if tok in alias:
                        score += 3.0
            for tok in tokens:
                if tok in haystack_tokens:
                    score += 1.0
            if score > 0:
                scored.append((entry, score))

        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[: max(1, top_k)]

    def filter_by_dimensions(
        self,
        line: str = "",
        brush_material: str = "",
        form: str = "",
        color: str = "",
    ) -> List[TechniqueEntry]:
        filters = {
            "line": line,
            "brush_material": brush_material,
            "form": form,
            "color": color,
        }
        out: List[TechniqueEntry] = []
        for entry in self.entries:
            ok = True
            tech_by_dim = {t.get("dimension", ""): t for t in entry.techniques}
            for dim, want in filters.items():
                if not want:
                    continue
                t = tech_by_dim.get(dim)
                if not t:
                    ok = False
                    break
                if t.get("primary") != want and t.get("secondary") != want:
                    ok = False
                    break
            if ok:
                out.append(entry)
        return out


# ---------------------------------------------------------------------------
# 分词 / 工具
# ---------------------------------------------------------------------------


_CJK_RE = re.compile(r"[\u4e00-\u9fff]")
_TOKEN_SPLIT_RE = re.compile(
    r"[\s,，。.!！?？:：;；、/\\\-_()（）\[\]【】\"'`~·#$%^&*+=<>《》\|]"
)


def _tokenize(text: str) -> List[str]:
    if not text:
        return []
    parts = _TOKEN_SPLIT_RE.split(text.lower())
    tokens: List[str] = []
    for part in parts:
        if not part:
            continue
        if _CJK_RE.search(part):
            tokens.extend(_split_cjk(part))
            if len(part) >= 2:
                tokens.append(part)
        else:
            tokens.append(part)
    seen = set()
    ordered: List[str] = []
    for t in tokens:
        if not t:
            continue
        if t in seen:
            continue
        seen.add(t)
        ordered.append(t)
    return ordered


def _split_cjk(part: str) -> List[str]:
    out: List[str] = []
    for ch in part:
        out.append(ch)
    for i in range(len(part) - 1):
        out.append(part[i : i + 2])
    return out


# ---------------------------------------------------------------------------
# 缓存与加载
# ---------------------------------------------------------------------------


_KB_CACHE: Dict[str, KnowledgeBase] = {}
_DEFAULT_FILENAMES = (
    "style_technique_knowledge_base_副本.json",
    "style_technique_knowledge_base.json",
    "style_kb.json",
)


def _discover_default_path(base_dir: str) -> Optional[str]:
    for name in _DEFAULT_FILENAMES:
        p = os.path.join(base_dir, name)
        if os.path.isfile(p):
            return p
    parent = os.path.dirname(base_dir)
    if parent and parent != base_dir:
        for name in _DEFAULT_FILENAMES:
            p = os.path.join(parent, name)
            if os.path.isfile(p):
                return p
    return None


def load_knowledge_base(path: Optional[str] = None) -> KnowledgeBase:
    here = os.path.dirname(os.path.abspath(__file__))
    resolved = path or _discover_default_path(here)
    if not resolved:
        raise FileNotFoundError(
            "未找到风格知识库 JSON。请在节点参数中指定 json_path, "
            "或将 style_technique_knowledge_base_副本.json 放到节点目录。"
        )

    resolved = os.path.abspath(resolved)
    if resolved in _KB_CACHE:
        return _KB_CACHE[resolved]

    with open(resolved, "r", encoding="utf-8") as f:
        raw = json.load(f)

    entries_raw = raw.get("entries", [])
    entries: List[TechniqueEntry] = []
    by_name: Dict[str, TechniqueEntry] = {}
    by_alias: Dict[str, TechniqueEntry] = {}
    token_index: Dict[str, List[str]] = {}

    dim_sets: Dict[str, set] = {
        "line": set(),
        "brush_material": set(),
        "form": set(),
        "color": set(),
    }

    for item in entries_raw:
        e = TechniqueEntry(
            style_special_word=str(item.get("style_special_word", "")).strip(),
            aliases=[str(a) for a in (item.get("aliases", []) or [])],
            prompt_phrase=str(item.get("prompt_phrase", "")).strip(),
            techniques=[dict(t) for t in (item.get("techniques", []) or [])],
            search_text=str(item.get("search_text", "")).strip(),
            raw=dict(item),
        )
        if not e.style_special_word:
            continue
        entries.append(e)
        by_name[e.style_special_word] = e
        for alias in e.aliases:
            if alias:
                by_alias[alias] = e
        for tok in _tokenize(e.search_text):
            token_index.setdefault(tok, []).append(e.style_special_word)
        for t in e.techniques:
            dim = t.get("dimension", "")
            if dim in dim_sets:
                if t.get("primary"):
                    dim_sets[dim].add(t["primary"])
                if t.get("secondary"):
                    dim_sets[dim].add(t["secondary"])

    kb = KnowledgeBase(
        schema_version=str(raw.get("schema_version", "")),
        generated_at=str(raw.get("generated_at", "")),
        source_info=dict(raw.get("source", {}) or {}),
        entries=entries,
        by_name=by_name,
        by_alias=by_alias,
        token_index=token_index,
        line_values=sorted(dim_sets["line"]),
        brush_material_values=sorted(dim_sets["brush_material"]),
        form_values=sorted(dim_sets["form"]),
        color_values=sorted(dim_sets["color"]),
    )
    _KB_CACHE[resolved] = kb
    return kb


def clear_cache() -> None:
    _KB_CACHE.clear()
