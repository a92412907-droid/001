"""把一堆资料切成块，生成 RAG 用的知识库文件。

默认输出 `data/kb/chunks.jsonl`，一行一个块，字段 `text / doc_name / doc_title / page`。

用法：

    # 索引一个文件夹（.txt / .md；装了 pypdf 还能直接吃 .pdf）
    python build_index.py --source ../kb/cleaned

    # 调切块粒度
    python build_index.py --source ../kb/cleaned --chunk-size 700 --overlap 100

    # 已经有别人导出的 jsonl，直接验证并转成标准格式
    python build_index.py --from-jsonl ../kb/index/chunks.jsonl

为什么不做成「上传文件到网页再索引」？因为那样每次重启都得重算，
而且大文件会卡住界面。离线建一次、之后只读，是更省事的做法。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from rag import VectorStore, checksum

DEFAULT_OUT = Path("data/kb/chunks.jsonl")
TEXT_SUFFIXES = {".txt", ".md", ".markdown"}


def split_text(text: str, size: int = 500, overlap: int = 80) -> list[str]:
    """按段落聚合切块，块之间留一点重叠，避免答案正好被切断在边界上。"""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    paragraphs = [p.strip() for p in re.split(r"\n+", text) if p.strip()]
    if not paragraphs:
        return []

    # 先把超长段落硬切开
    pieces: list[str] = []
    for para in paragraphs:
        while len(para) > size:
            pieces.append(para[:size])
            para = para[size - overlap :] if overlap else para[size:]
        if para:
            pieces.append(para)

    # 再把小片段合并到接近 size
    chunks: list[str] = []
    buffer = ""
    for piece in pieces:
        if not buffer:
            buffer = piece
        elif len(buffer) + len(piece) + 1 <= size:
            buffer = f"{buffer}\n{piece}"
        else:
            chunks.append(buffer)
            buffer = piece
    if buffer:
        chunks.append(buffer)
    return chunks


def read_text_file(path: Path) -> str:
    for encoding in ("utf-8", "utf-8-sig", "gbk"):
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    return path.read_text(encoding="utf-8", errors="replace")


def read_pdf(path: Path) -> list[tuple[int, str]]:
    """返回 [(页码, 文本)]。没装 pypdf 就跳过，不阻断索引。"""
    try:
        from pypdf import PdfReader  # type: ignore
    except ImportError:
        print(f"  [跳过] {path.name}：需要 pypdf 才能读 PDF（pip install pypdf）")
        return []
    pages: list[tuple[int, str]] = []
    try:
        for number, page in enumerate(PdfReader(str(path)).pages, start=1):
            try:
                pages.append((number, page.extract_text() or ""))
            except Exception:
                continue
    except Exception as exc:
        print(f"  [跳过] {path.name}：读取失败 {exc}")
    return pages


def collect(source: Path, size: int, overlap: int) -> list[dict]:
    files = [source] if source.is_file() else sorted(p for p in source.rglob("*") if p.is_file())
    rows: list[dict] = []

    for path in files:
        suffix = path.suffix.lower()
        if suffix in TEXT_SUFFIXES:
            text = read_text_file(path)
            for piece in split_text(text, size, overlap):
                rows.append(
                    {"text": piece, "doc_name": path.name, "doc_title": path.stem, "page": ""}
                )
            print(f"  [ok] {path.name}: {len(split_text(text, size, overlap))} 块")
        elif suffix == ".pdf":
            for page_no, page_text in read_pdf(path):
                for piece in split_text(page_text, size, overlap):
                    rows.append(
                        {
                            "text": piece,
                            "doc_name": path.name,
                            "doc_title": path.stem,
                            "page": page_no,
                        }
                    )
            print(f"  [ok] {path.name}: PDF 已切块")
        else:
            print(f"  [跳过] {path.name}：不支持的类型")

    return rows


def from_jsonl(path: Path) -> list[dict]:
    """校验并规范化已有的 jsonl，方便把老索引直接搬过来用。"""
    rows: list[dict] = []
    with path.open(encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                raw = json.loads(line)
            except json.JSONDecodeError:
                print(f"  [警告] 第 {line_no} 行不是合法 JSON，已跳过")
                continue
            text = (raw.get("text") or "").strip()
            if not text:
                continue
            rows.append(
                {
                    "text": text,
                    "doc_name": str(raw.get("doc_name") or raw.get("doc") or ""),
                    "doc_title": str(raw.get("doc_title") or raw.get("title") or ""),
                    "page": str(raw.get("page") or raw.get("page_start") or ""),
                }
            )
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="构建 RAG 知识库索引")
    parser.add_argument("--source", type=Path, help="资料目录或单个文件")
    parser.add_argument("--from-jsonl", type=Path, help="复用已有的 chunks.jsonl")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="输出路径")
    parser.add_argument("--chunk-size", type=int, default=500, help="每块目标字数")
    parser.add_argument("--overlap", type=int, default=80, help="块间重叠字数")
    parser.add_argument(
        "--embed",
        action="store_true",
        help="同时计算向量（需要 EMBED_API_KEY，服务商要支持 embedding 接口）",
    )
    args = parser.parse_args(argv)

    if bool(args.source) == bool(args.from_jsonl):
        parser.error("--source 和 --from-jsonl 必须且只能给一个")

    if args.from_jsonl:
        print(f"读取已有索引：{args.from_jsonl}")
        rows = from_jsonl(args.from_jsonl)
    else:
        source = args.source
        if not source or not source.exists():
            print(f"资料路径不存在：{source}", file=sys.stderr)
            return 1
        print(f"扫描资料：{source}")
        rows = collect(source, args.chunk_size, args.overlap)

    if not rows:
        print("没有生成任何块，检查一下资料里有没有文字。", file=sys.stderr)
        return 1

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")

    docs = len({r["doc_name"] for r in rows})
    total_chars = sum(len(r["text"]) for r in rows)
    print(f"\n完成：{len(rows)} 块 / {docs} 篇 / {total_chars:,} 字")
    print(f"输出：{args.out.resolve()}")

    vector_path, meta_path = VectorStore.paths(args.out)

    if args.embed:
        from embeddings import Embedder, EmbeddingError

        try:
            embedder = Embedder()
        except EmbeddingError as exc:
            print(f"\n无法启用向量化：{exc}", file=sys.stderr)
            return 2

        print(f"\n正在向量化 {len(rows)} 块，模型 {embedder.model} …")

        def on_progress(done: int, total: int) -> None:
            print(f"\r  {done}/{total}", end="", flush=True)

        try:
            vectors = embedder.embed([r["text"] for r in rows], on_progress=on_progress)
        except EmbeddingError as exc:
            print(f"\n向量化失败：{exc}", file=sys.stderr)
            print("文本索引已生成，关键词检索仍可正常使用。", file=sys.stderr)
            return 2
        print()

        try:
            VectorStore.save(args.out, vectors, embedder.model)
        except ValueError as exc:
            print(f"保存向量失败：{exc}", file=sys.stderr)
            return 2
        print(f"向量已保存：{len(vectors)} × {len(vectors[0])} 维 → {vector_path.name}")
        print("\n启动应用后即为「向量 + 关键词」混合检索。")
    else:
        # 文本重建后旧向量就对不上了，留着只会误导，直接清掉
        if meta_path.is_file():
            try:
                old = json.loads(meta_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                old = {}
            if old.get("chunks_sha") != checksum(args.out):
                for stale in (vector_path, meta_path):
                    stale.unlink(missing_ok=True)
                print("提示：文本索引已变，旧向量已删除。要语义检索请加 --embed 重建。")
        print("\n当前为纯关键词（BM25）检索。需要语义检索请加 --embed。")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
