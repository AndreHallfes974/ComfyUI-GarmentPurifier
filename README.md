# ComfyUI-GarmentPurifier (v2.0)

专为 ComfyUI 虚拟换装（MOSS Edit / Flux Kontext / Florence-2）打造的中英双语服装语义提纯与动态防冲突负向词引擎。
Bilingual (EN + ZH) garment semantic purifier & dynamic anti-conflict negative prompt generator for ComfyUI virtual try-on.

## ✨ 核心亮点 / Features
- **人物与背景剥离**：自动从 VLM 服装描述中剥离模特发色、五官、姿势、肤色与影棚背景，100% 保护目标角色原身份不被换装参考图污染。
- **中英双语全品类防冲突**：原生识别英文与中文全谱系服装、泳装、内衣、饰品、配饰与细节描述，智能生成动态负向提示词——彻底清除旧衣服残留，同时绝不与新服装的项圈、吊带、长袖、裙摆、蝴蝶结等元素冲突。
- **自动短语去重与废词净化**：自动过滤 VLM 输出的重复描述与无效画质套话。
- **可配置身材保留开关**：提供 `curvy_figure_emphasis` 可选开关，兼顾个性定制与通用开源场景。

## 📦 安装 / Installation
```bash
cd ComfyUI/custom_nodes
git clone https://github.com/AndreHallfes974/ComfyUI-GarmentPurifier.git
```
重启 ComfyUI 即可使用（纯 Python 标准库，零额外依赖）。
