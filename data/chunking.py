import re
import os
import json
import hashlib
from pathlib import Path
from tqdm import tqdm
from nltk.tokenize import sent_tokenize
import nltk

# Tải tokenizer nếu cần
try:
    nltk.data.find('tokenizers/punkt')
except LookupError:
    nltk.download('punkt')

data_dir = "markdown_data"
folder_dir = "chunked_json"
os.makedirs(folder_dir, exist_ok=True)

def chunk_content_by_semantics(content, max_tokens=300):
    words = content.split()
    chunks = []
    for i in range(0, len(words), max_tokens):
        chunk_words = words[i:i+max_tokens]
        chunk = " ".join(chunk_words)
        chunks.append(chunk)
    return chunks

def create_chunk_id(source_file, content, chunk_index):
    source_name = Path(source_file).stem
    content_hash = hashlib.md5(content.encode('utf-8')).hexdigest()[:8]
    return f"{source_name}_{content_hash}_{chunk_index}"

def process_markdown_file(folder):
    folder_path = Path(folder)
    output_path = Path(folder_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    files = list(folder_path.glob("*.md"))
    all_chunks = []

    for file in tqdm(files, desc="Đang xử lý các file"):
        try:
            with open(file, 'r', encoding='utf-8') as f:
                content = f.read()

            lines = content.splitlines()
            title_line = ""
            content_start = 0
            for i, line in enumerate(lines):
                if line.strip().startswith("#"):
                    title_line = line.replace("#", "").strip()
                    content_start = i + 1
                    break
            if not title_line and lines:
                title_line = lines[0].strip()
                content_start = 1

            main_content = "\n".join(lines[content_start:])
            sections = []
            current_section = {"header": "", "content": ""}
            for line in lines[content_start:]:
                if line.strip().startswith("##"):
                    if current_section["content"].strip():
                        sections.append(current_section)
                    current_section = {
                        "header": line.replace("#", "").strip(),
                        "content": ""
                    }
                else:
                    current_section["content"] += line + "\n"
            if current_section["content"].strip():
                sections.append(current_section)
            if not sections:
                sections = [{"header": "", "content": main_content}]

            file_chunks = []
            for i, section in enumerate(sections):
                section_content = section["content"].strip()
                if not section_content:
                    continue
                if section["header"]:
                    section_content = f"{section['header']}\n\n{section_content}"
                content_chunks = chunk_content_by_semantics(section_content)
                for j, chunk_text in enumerate(content_chunks):
                    chunk_id = create_chunk_id(str(file), chunk_text, j)
                    chunk_data = {
                        "id": chunk_id,
                        "title": f"{title_line} (Part {j+1})" if len(content_chunks) > 1 else title_line,
                        "content": chunk_text.strip(),
                        "source_file": str(file.name),
                        "source_url": ""
                    }
                    url_match = re.search(r'_Nguồn:\s*\[(.*?)\]\((.*?)\)_', chunk_text)
                    if url_match:
                        chunk_data["source_url"] = url_match.group(2)
                    file_chunks.append(chunk_data)
                    all_chunks.append(chunk_data)

            json_filename = output_path / (file.stem + ".json")
            with open(json_filename, 'w', encoding='utf-8') as out_file:
                json.dump(file_chunks, out_file, ensure_ascii=False, indent=2)

        except Exception as e:
            print(f"Lỗi khi xử lý file {file}: {str(e)}")

    all_chunks_file = output_path / "all_chunks.json"
    with open(all_chunks_file, 'w', encoding='utf-8') as out_file:
        json.dump(all_chunks, out_file, ensure_ascii=False, indent=2)

    print(f"✅ Đã xử lý {len(files)} file thành {len(all_chunks)} chunks.")

if __name__ == "__main__":
    process_markdown_file(data_dir)
