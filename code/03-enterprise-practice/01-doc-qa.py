#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
企业文档问答系统 - 基于 RAG 架构的文档智能问答
================================================

本模块演示了企业文档问答系统的核心流程：
1. 文档加载与解析
2. 文本分块
3. 向量检索（模拟）
4. LLM 问答生成（模拟）

运行方式：
    PYTHONIOENCODING=utf-8 python 01-doc-qa.py

无需 API Key，使用模拟的 LLM 调用。
"""

import json
import hashlib
from typing import List, Dict, Any, Optional


def simulate_embedding(text: str) -> List[float]:
    """模拟文本向量化过程。

    实际项目中会调用 Embedding 模型（如 text-embedding-3-small），
    这里使用文本哈希值生成固定长度的向量。

    Args:
        text: 输入文本

    Returns:
        模拟的向量表示（128 维）
    """
    hash_obj = hashlib.md5(text.encode("utf-8"))
    seed = int(hash_obj.hexdigest()[:8], 16)
    vector = []
    for i in range(128):
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        vector.append(seed / 0x7FFFFFFF)
    return vector


def cosine_similarity(vec1: List[float], vec2: List[float]) -> float:
    """计算两个向量的余弦相似度。"""
    dot = sum(a * b for a, b in zip(vec1, vec2))
    norm1 = sum(a * a for a in vec1) ** 0.5
    norm2 = sum(b * b for b in vec2) ** 0.5
    if norm1 == 0 or norm2 == 0:
        return 0.0
    return dot / (norm1 * norm2)


def simulate_llm_answer(context: str, question: str) -> str:
    """模拟大语言模型生成回答。

    实际项目中会调用 GPT-4、Claude 等模型，
    这里根据上下文和问题的关键词匹配返回预设答案。

    Args:
        context: 检索到的文档片段
        question: 用户问题

    Returns:
        生成的回答文本
    """
    print("[LLM 思考中...]")
    print(f"  - 上下文长度: {len(context)} 字符")
    print(f"  - 问题: {question[:50]}...")

    if "离职" in question or "辞职" in question:
        return (
            "根据公司规定，员工离职流程如下：\n\n"
            "1. **提前通知**：正式员工需提前30天提交书面辞职申请\n"
            "2. **工作交接**：与直属上级确定交接计划，完成工作交接\n"
            "3. **手续办理**：归还办公设备、结清财务、办理社保转移\n"
            "4. **离职证明**：HR 在离职后5个工作日内开具离职证明\n\n"
            "> 信息来源：员工手册 - 第四章 离职管理"
        )
    elif "年假" in question or "休假" in question:
        return (
            "根据公司休假政策：\n\n"
            "1. **年假标准**：\n"
            "   - 工作满1年不满10年：5天\n"
            "   - 工作满10年不满20年：10天\n"
            "   - 工作满20年：15天\n"
            "2. **申请方式**：通过 OA 系统提交休假申请\n"
            "3. **审批流程**：3天以内部门经理审批，3天以上需总监审批\n\n"
            "> 信息来源：员工手册 - 第三章 休假制度"
        )
    elif "薪资" in question or "工资" in question:
        return (
            "关于薪资发放的相关规定：\n\n"
            "1. **发放时间**：每月15日发放上月薪资\n"
            "2. **薪资构成**：基本工资 + 岗位工资 + 绩效奖金 + 补贴\n"
            "3. **绩效评估**：每季度进行一次绩效评估，影响绩效奖金\n"
            "4. **调薪机制**：每年1月进行年度调薪评估\n\n"
            "> 信息来源：薪酬管理制度 - 第二章 薪资发放"
        )
    else:
        return (
            f"根据检索到的文档资料，以下是相关回答：\n\n"
            f"您询问的是关于「{question}」的问题。\n"
            f"相关资料显示：{context[:200]}...\n\n"
            f"如需更详细的信息，请提供更具体的问题描述。"
        )


class DocumentChunk:
    """文档块，表示一个被分割的文档片段。"""

    def __init__(self, content: str, metadata: Dict[str, Any]):
        self.content = content
        self.metadata = metadata
        self.embedding: Optional[List[float]] = None

    def compute_embedding(self):
        """计算该文档块的向量表示。"""
        self.embedding = simulate_embedding(self.content)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "content": self.content[:100] + "...",
            "metadata": self.metadata,
        }


class DocumentLoader:
    """文档加载器，负责加载和解析文档。"""

    def __init__(self):
        self.documents: List[str] = []

    def load_text(self, text: str):
        """加载纯文本内容。"""
        self.documents.append(text)

    def load_sample_documents(self):
        """加载示例文档（模拟真实场景）。"""
        docs = [
            """

            # 员工手册 - 第四章 离职管理

            ## 4.1 离职申请
            员工如需离职，应提前30天向直属上级提交书面辞职申请。
            试用期员工提前3天通知即可。

            ## 4.2 工作交接
            离职员工需与直属上级共同制定工作交接计划，
            确保工作平稳过渡。交接期通常为2-4周。

            ## 4.3 离职手续
            离职员工需完成以下手续：
            1. 归还办公设备（电脑、工卡等）
            2. 结清财务借款
            3. 办理社保和公积金转移
            4. 签订竞业限制协议（如适用）

            ## 4.4 离职证明
            HR 部门在员工离职后5个工作日内开具离职证明。
            """,

            """

            # 员工手册 - 第三章 休假制度

            ## 3.1 年假
            员工根据工作年限享受年假：
            - 工作满1年不满10年：每年5天
            - 工作满10年不满20年：每年10天
            - 工作满20年及以上：每年15天

            ## 3.2 病假
            病假需提供医院证明，全年累计不超过30天。
            病假期间薪资按基本工资的80%发放。

            ## 3.3 事假
            事假全年累计不超过15天，事假期间无薪资。

            ## 3.4 请假流程
            通过 OA 系统提交请假申请：
            - 3天以内：部门经理审批
            - 3天以上：总监审批
            - 7天以上：HR 总监审批
            """,

            """

            # 薪酬管理制度 - 第二章 薪资发放

            ## 2.1 发放时间
            每月15日发放上月1日至月底的薪资。
            如遇节假日，提前至最近工作日发放。

            ## 2.2 薪资构成
            员工薪资由以下部分构成：
            1. 基本工资：根据岗位和职级确定
            2. 岗位工资：根据岗位职责确定
            3. 绩效奖金：根据季度绩效评估结果发放
            4. 各类补贴：餐补、交通补贴、通讯补贴等

            ## 2.3 绩效评估
            每季度进行一次绩效评估，评估结果分为S/A/B/C/D五档，
            直接影响绩效奖金系数。

            ## 2.4 调薪机制
            每年1月进行年度调薪评估，调薪幅度与年度绩效挂钩。
            """,
        ]
        for doc in docs:
            self.documents.append(doc)
        print(f"[文档加载器] 已加载 {len(docs)} 篇文档")


class TextChunker:
    """文本分块器，将长文档分割成适合检索的片段。"""

    def __init__(self, chunk_size: int = 200, overlap: int = 50):
        self.chunk_size = chunk_size
        self.overlap = overlap

    def chunk_document(self, text: str, doc_index: int) -> List[DocumentChunk]:
        """将单篇文档分割成多个块。"""
        chunks = []
        start = 0
        chunk_index = 0
        while start < len(text):
            end = min(start + self.chunk_size, len(text))
            content = text[start:end]
            metadata = {
                "doc_index": doc_index,
                "chunk_index": chunk_index,
                "start_pos": start,
                "end_pos": end,
            }
            chunk = DocumentChunk(content, metadata)
            chunk.compute_embedding()
            chunks.append(chunk)
            chunk_index += 1
            start += self.chunk_size - self.overlap
        return chunks

    def chunk_all(self, documents: List[str]) -> List[DocumentChunk]:
        """对所有文档进行分块。"""
        all_chunks = []
        for i, doc in enumerate(documents):
            chunks = self.chunk_document(doc, i)
            all_chunks.extend(chunks)
            print(f"[文本分块器] 文档 {i+1} 被分割为 {len(chunks)} 个块")
        return all_chunks


class VectorStore:
    """向量存储（模拟），负责存储和检索文档向量。"""

    def __init__(self):
        self.chunks: List[DocumentChunk] = []

    def add_chunks(self, chunks: List[DocumentChunk]):
        """添加文档块到向量库。"""
        self.chunks.extend(chunks)
        print(f"[向量存储] 已添加 {len(chunks)} 个文档块")

    def search(self, query: str, top_k: int = 3) -> List[DocumentChunk]:
        """根据查询向量检索最相似的文档块。"""
        query_embedding = simulate_embedding(query)
        scored_chunks = []
        for chunk in self.chunks:
            if chunk.embedding is None:
                continue
            score = cosine_similarity(query_embedding, chunk.embedding)
            scored_chunks.append((score, chunk))
        scored_chunks.sort(key=lambda x: x[0], reverse=True)
        results = [chunk for score, chunk in scored_chunks[:top_k]]
        print(f"[向量检索] 查询「{query[:30]}...」")
        for i, chunk in enumerate(results):
            sim = cosine_similarity(query_embedding, chunk.embedding or [])
            print(f"          结果 {i+1}: 相似度={sim:.4f}, 位置={chunk.metadata.get('start_pos')}")
        return results


class DocQASystem:
    """文档问答系统主类，整合整个 RAG 流程。"""

    def __init__(self):
        self.loader = DocumentLoader()
        self.chunker = TextChunker(chunk_size=200, overlap=50)
        self.vector_store = VectorStore()
        self.initialized = False

    def initialize(self):
        """初始化系统：加载文档 -> 分块 -> 向量化 -> 存储。"""
        print("=" * 60)
        print("  企业文档问答系统初始化")
        print("=" * 60)
        self.loader.load_sample_documents()
        chunks = self.chunker.chunk_all(self.loader.documents)
        self.vector_store.add_chunks(chunks)
        self.initialized = True
        print(f"\n[系统] 初始化完成！共 {len(chunks)} 个文档块准备就绪\n")

    def ask(self, question: str) -> str:
        """回答用户问题（完整的 RAG 流程）。"""
        if not self.initialized:
            return "系统未初始化，请先调用 initialize() 方法。"
        print("\n" + "-" * 60)
        print(f"  用户问题: {question}")
        print("-" * 60)
        relevant_chunks = self.vector_store.search(question, top_k=2)
        context = "\n".join([
            f"[文档片段 {i+1}] {chunk.content}"
            for i, chunk in enumerate(relevant_chunks)
        ])
        answer = simulate_llm_answer(context, question)
        return answer


def main():
    """主函数：演示文档问答系统的完整流程。"""
    qa_system = DocQASystem()
    qa_system.initialize()
    test_questions = [
        "员工离职需要提前多久申请？",
        "年假有多少天？",
        "薪资什么时候发放？",
        "绩效评估多久一次？",
    ]
    print("\n" + "=" * 60)
    print("  文档问答系统演示")
    print("=" * 60)
    for i, question in enumerate(test_questions, 1):
        print(f"\n{'='*60}")
        print(f"  问答 #{i}")
        print(f"{'='*60}")
        answer = qa_system.ask(question)
        print(f"\n{answer}")
    print("\n" + "=" * 60)
    print("  演示结束")
    print("=" * 60)


if __name__ == "__main__":
    main()
