# ComfyUI 风格技法知识库节点集 (Style Technique Knowledge Base)

将 `style_technique_knowledge_base_副本.json` 转换为一组可在 **ComfyUI** 工作流中调用的自定义节点。

## 功能节点

| 节点类 | 显示名 | 说明 |
| --- | --- | --- |
| `StyleKnowledgeBaseLoader` | 风格知识库加载器 | 读取并索引 JSON，输出条目数、所有风格名 |
| `StyleTechniqueByName` | 按风格名取技法 | 通过风格名 / 别名查找一条技法的完整 prompt |
| `StyleTechniqueByKeyword` | 关键词搜索技法 | 输入关键词，返回 top-k 命中及拼接后的 prompt |
| `StyleTechniqueByFilter` | 按维度过滤技法 | 按 线条 / 材质 / 形体 / 色彩 四级维度组合过滤 |
| `StyleTechniqueRandom` | 随机取风格技法 | 随机采样 N 条风格，用于风格混搭探索 |
| `StyleTechniquePromptBuilder` | 技法 Prompt 拼接器 | 将多条技法 / entries_json / 自定义文本拼成最终 prompt |
| `StyleTechniqueListAll` | 列出所有风格名 | 输出全部风格名 (JSON / 换行) |

## 安装

1. 把整个 `comfyui-style-technique-kb/` 目录复制到 ComfyUI 的 `custom_nodes/` 下：
   ```
   custom_nodes/comfyui-style-technique-kb/
   ```
2. 把 `style_technique_knowledge_base_副本.json` 放在节点目录内（或在节点 `json_path` 参数中指定绝对路径）。
3. 重启 ComfyUI，在右侧菜单 `style-technique-kb` 分类下可找到所有节点。

## 数据文件说明

`style_technique_knowledge_base_副本.json` 是主数据源，字段：

- `style_special_word` 风格特殊词（主名）
- `aliases` 别名数组
- `prompt_phrase` 可直接拼接的完整 Prompt 短语
- `techniques` 技法数组，每项含 `dimension / primary / secondary / dimension_zh`
- `search_text` 供关键词检索用的拼接文本

节点会在第一次被调用时读取该文件，并在进程内缓存结果。

## 使用示例工作流

1. 添加 "按风格名取技法" 节点，填入一个风格名（如 `瓷眸凝釉风格`），输出 `prompt_phrase` 连到 `CLIPTextEncode` 节点。
2. 或者使用 "关键词搜索技法"：输入 "水彩 干扫"，取前 3 条拼接，送入 Prompt 节点。
3. 也可以用 "按维度过滤技法"，选择 线条=无线稿，色彩=高饱和/鲜艳，快速拿到符合手感的一组风格。

## 无运行时依赖

本节点仅使用 Python 标准库 (`json`, `os`, `re`, `random`, `dataclasses`)，不需要安装任何第三方包。

## License

本项目仅为示例知识节点，请根据原始 JSON 数据来源自行决定使用方式。
