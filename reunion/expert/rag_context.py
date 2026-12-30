"""Adapted from NexQ rag/prompt_builder.rs (MIT), commit 9f06c3bd86ae3d712a06076df91c9290ca097228.
Copyright (c) 2026 Vahid Alizadeh. See licenses/NexQ-MIT.txt.
"""
import json

def build_context(chunks, instructions=""):
    """Return trusted instructions separately from untrusted, numbered evidence."""
    sources=[]
    for i, chunk in enumerate(chunks, 1):
        label = (f"Live Transcript, segment {chunk['chunk_index']}" if chunk["source_type"] == "transcript"
                 else f"{chunk['source_file']}, chunk {chunk['chunk_index']}")
        sources.append({"id":i,"label":label,"text":chunk["text"]})
    return {"instructions":instructions,"evidence":json.dumps(sources,ensure_ascii=False)}

def valid_citations(ids, chunks):
    return all(type(i) is int and 1 <= i <= len(chunks) for i in ids)
