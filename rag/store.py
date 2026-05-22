"""
RAG 知识库模块
读取 data/kb/ 下的 Markdown 文件，构建 Chroma 向量库，提供语义检索。
"""

import os
import glob
import chromadb
from chromadb.utils import embedding_functions

KB_DIR     = os.path.join(os.path.dirname(__file__), "..", "data", "kb")
CHROMA_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "chroma_db")

# 使用 Chroma 内置轻量嵌入，无需额外 API Key
_ef = embedding_functions.DefaultEmbeddingFunction()

_collection = None


def _get_collection():
    global _collection
    if _collection is not None:
        return _collection

    client = chromadb.PersistentClient(path=CHROMA_DIR)

    try:
        col = client.get_collection(name="maintenance_kb", embedding_function=_ef)
        if col.count() > 0:
            _collection = col
            print(f"[RAG] 已加载知识库，共 {col.count()} 个片段")
            return _collection
    except Exception:
        pass

    _collection = client.get_or_create_collection(
        name="maintenance_kb", embedding_function=_ef
    )
    _build_index(_collection)
    return _collection


def _build_index(collection):
    """读取所有 kb/*.md，按二级标题切块后存入 Chroma"""
    md_files = glob.glob(os.path.join(KB_DIR, "*.md"))
    if not md_files:
        print("[RAG] 警告：data/kb/ 下没有找到 .md 文件")
        return

    docs, ids, metas = [], [], []
    for filepath in md_files:
        filename = os.path.basename(filepath)
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()
        for i, (title, chunk) in enumerate(_split_by_heading(content, filename)):
            docs.append(chunk)
            ids.append(f"{filename}_{i}")
            metas.append({"source": filename, "section": title})

    if docs:
        collection.add(documents=docs, ids=ids, metadatas=metas)
        print(f"[RAG] 知识库建库完成，共导入 {len(docs)} 个片段")


def _split_by_heading(content: str, filename: str):
    """按 ## 标题分割 Markdown"""
    lines = content.split("\n")
    current_title, current_lines = filename, []

    for line in lines:
        if line.startswith("## "):
            if current_lines:
                yield current_title, "\n".join(current_lines).strip()
            current_title = line[3:].strip()
            current_lines = [line]
        else:
            current_lines.append(line)

    if current_lines:
        yield current_title, "\n".join(current_lines).strip()


def search(query: str, top_k: int = 3) -> list:
    """
    语义检索知识库
    返回: [{"content": str, "source": str, "section": str}, ...]
    """
    collection = _get_collection()
    if collection.count() == 0:
        return []

    results = collection.query(
        query_texts=[query],
        n_results=min(top_k, collection.count())
    )

    return [
        {
            "content": doc,
            "source":  results["metadatas"][0][i]["source"],
            "section": results["metadatas"][0][i]["section"]
        }
        for i, doc in enumerate(results["documents"][0])
    ]


if __name__ == "__main__":
    hits = search("硫化温度偏高 传感器 加热元件")
    for h in hits:
        print(f"\n=== [{h['source']}] {h['section']} ===")
        print(h["content"][:300])
