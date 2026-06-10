"""ComfyUI 风格技法知识库节点集。

将 style_technique_knowledge_base_副本.json 转换为一组可在 ComfyUI
工作流中调用的节点。主要提供风格加载 / 搜索 / 过滤 / Prompt 拼接能力。
"""

from .style_kb_loader import StyleKnowledgeBaseLoader
from .style_kb_nodes import (
    StyleTechniqueByName,
    StyleTechniqueByKeyword,
    StyleTechniqueByFilter,
    StyleTechniqueRandom,
    StyleTechniquePromptBuilder,
    StyleTechniqueListAll,
)

NODE_CLASS_MAPPINGS = {
    "StyleKnowledgeBaseLoader": StyleKnowledgeBaseLoader,
    "StyleTechniqueByName": StyleTechniqueByName,
    "StyleTechniqueByKeyword": StyleTechniqueByKeyword,
    "StyleTechniqueByFilter": StyleTechniqueByFilter,
    "StyleTechniqueRandom": StyleTechniqueRandom,
    "StyleTechniquePromptBuilder": StyleTechniquePromptBuilder,
    "StyleTechniqueListAll": StyleTechniqueListAll,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "StyleKnowledgeBaseLoader": "风格知识库加载器",
    "StyleTechniqueByName": "按风格名取技法",
    "StyleTechniqueByKeyword": "关键词搜索技法",
    "StyleTechniqueByFilter": "按维度过滤技法",
    "StyleTechniqueRandom": "随机取风格技法",
    "StyleTechniquePromptBuilder": "技法 Prompt 拼接器",
    "StyleTechniqueListAll": "列出所有风格名",
}

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS"]
