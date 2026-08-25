# Resume Notes

## Project Title

基于 RAG-Evaluator-Repair 的多模态内容安全研判智能体｜Python / RAG / Agent / Benchmark

## Resume Bullets

- 面向社交媒体内容安全研判场景，构建独立 AgentEval Harness，围绕 RAG 召回、风险研判、Evaluator 自动评估、Repair 修复、Trace 留痕和 Benchmark 对照，提升研判结果的结构化、可解释性和可复盘能力。
- 设计统一 Case Schema 与离线数据 Adapter，将视频信息、评论、字幕/ASR、关键帧描述和媒体地址标准化为 Agent 输入，支撑样本回放、策略对照和回归测试。
- 构建 Hybrid RAG 检索链路，融合 Embedding 向量召回、BM25 词项召回、关键词/规则召回与 RRF 多路排序，并引入 rerank 阶段对风险规则和历史相似案例进行重排序；在 Trace 中记录多路检索分数、排名和命中依据。
- 实现 Evaluator-Repair 闭环，对结构化风险报告进行字段完整性、证据覆盖、证据可追溯、风险等级一致性和风险类型一致性评估；当报告证据不足或结构不完整时触发修复，补齐证据链和风险归因。
- 搭建 Benchmark 对照实验，支持 `no_rag / strict_rag / rag_repair` 多策略评测，并输出 JSON/HTML 报告用于复盘分析；在内部真实采集弱标注样本上验证 RAG-Repair 对结构化输出质量的提升。

## Interview Explanation

This project is not a claim of 100% moderation accuracy. The benchmark evaluates structured report quality: schema completeness, evidence coverage, grounding, label consistency, risk-type consistency, similar-case coverage, and recommendation completeness. Real business accuracy should be measured only after importing reviewed labels through the label-import utility.

## RAG Explanation

Hybrid means the retriever does not depend on a single retrieval signal. It combines embedding similarity, BM25 lexical matching, business keyword/rule matching, RRF fusion, and rerank. This is suitable for content safety because exact rule hits and explainable evidence are as important as semantic similarity.
