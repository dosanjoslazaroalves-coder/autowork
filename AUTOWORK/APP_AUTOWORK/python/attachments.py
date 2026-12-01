"""Untrusted files are data. No shell, macros, scripts or automatic uploads."""
from __future__ import annotations

import base64
import io
import json
import zipfile
import defusedxml.ElementTree  # Ensures safe XML backend is bundled for openpyxl.
from pathlib import Path
from uuid import uuid4

MAX_BYTES = 5 * 1024 * 1024
TEXT_EXTENSIONS = {".txt", ".md", ".csv", ".tsv", ".json", ".py", ".js", ".ts", ".rs", ".html", ".css", ".yaml", ".yml", ".toml", ".log"}


def extract(name, raw):
    suffix = Path(name).suffix.casefold()
    if suffix in TEXT_EXTENSIONS:
        text = raw.decode("utf-8-sig", errors="strict")
        if "\0" in text:
            raise ValueError("Conteúdo binário em arquivo de texto.")
        return "text_ready", text[:12000], "text/plain"
    if suffix == ".pdf":
        if not raw.startswith(b"%PDF-"):
            raise ValueError("Assinatura PDF inválida.")
        from pypdf import PdfReader, apply_configuration
        with apply_configuration(maximum_declared_stream_length=8*1024*1024,
                                  array_based_stream_maximum_output_length=8*1024*1024,
                                  zlib_maximum_output_length=8*1024*1024,
                                  lzw_maximum_output_length=8*1024*1024,
                                  run_length_maximum_output_length=8*1024*1024,
                                  stream_decoding_work_maximum_length=16*1024*1024,
                                  stream_parsing_work_maximum_count=100000,
                                  array_maximum_element_count=10000, dictionary_maximum_element_count=10000):
            reader = PdfReader(io.BytesIO(raw), strict=True)
            if reader.is_encrypted:
                return "unsupported_encrypted", "", "application/pdf"
            if len(reader.pages) > 100:
                raise ValueError("PDF excede 100 páginas.")
            parts = []
            size = 0
            for page in reader.pages:
                # Refuse oversized decompressed content before text extraction.
                stream = page.get_contents()
                if stream and len(stream.get_data()) > 8 * 1024 * 1024:
                    raise ValueError("Página PDF excede o limite de processamento.")
                part = page.extract_text() or ""
                parts.append(part[:12000 - size]); size += len(parts[-1])
                if size >= 12000:
                    break
            text = "\n".join(parts)
            return "text_ready" if text.strip() else "unsupported_scan", text, "application/pdf"
    if suffix == ".xlsx":
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            if sum(item.file_size for item in archive.infolist()) > 20 * 1024 * 1024 or len(archive.infolist()) > 1000:
                raise ValueError("Planilha compactada excede o limite de expansão.")
            if any("vbaproject" in item.filename.casefold() for item in archive.infolist()):
                raise ValueError("Planilhas com macros não são aceitas.")
        from openpyxl import load_workbook
        book = load_workbook(io.BytesIO(raw), read_only=True, data_only=True, keep_links=False)
        try:
            lines = []
            for sheet in book.worksheets[:10]:
                lines.append(f"Planilha: {sheet.title}")
                for row in sheet.iter_rows(max_row=min(sheet.max_row or 200, 200), max_col=min(sheet.max_column or 30, 30), values_only=True):
                    lines.append("\t".join(str(value)[:300] if value is not None else "" for value in row))
                    if sum(map(len, lines)) >= 12000:
                        return "text_ready", "\n".join(lines)[:12000], "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            return "text_ready", "\n".join(lines)[:12000], "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        finally:
            book.close()
    if suffix in {".png", ".jpg", ".jpeg", ".webp"}:
        from PIL import Image
        Image.MAX_IMAGE_PIXELS = 20_000_000
        with Image.open(io.BytesIO(raw)) as image:
            if image.width * image.height > 20_000_000:
                raise ValueError("Imagem excede 20 megapixels.")
            image.verify()
        return "stored_image_no_analysis", "", "image/" + ("jpeg" if suffix in {".jpg", ".jpeg"} else suffix[1:])
    raise ValueError("Formato não suportado. Use texto/código UTF-8, PDF, XLSX, PNG, JPEG ou WebP.")


def store_attachment(store, name, encoded):
    if not name or len(name) > 180 or any(char in name for char in "/\\\0\r\n"):
        raise ValueError("Nome de arquivo inválido.")
    try:
        raw = base64.b64decode(encoded, validate=True)
    except ValueError as exc:
        raise ValueError("Conteúdo base64 inválido.") from exc
    if not raw or len(raw) > MAX_BYTES:
        raise ValueError("Cada anexo deve conter entre 1 byte e 5 MiB.")
    with store.lock:
        total = store.db.execute("SELECT coalesce(sum(size),0),count(*) FROM attachments").fetchone()
        if total[0] + len(raw) > 200 * 1024 * 1024 or total[1] >= 1000:
            raise ValueError("Limite local de anexos atingido (200 MiB/1000 arquivos).")
    status, content, mime = extract(name, raw)
    item_id = str(uuid4())
    if store.directory:
        directory = store.directory / "attachments"
        directory.mkdir(exist_ok=True)
        # Generated ID, no filename or supplied path reaches the filesystem.
        (directory / item_id).write_bytes(raw)
    from desktop_store import now
    with store.lock, store.db:
        store.db.execute("INSERT INTO attachments VALUES (?,?,?,?,?,?,?,?,NULL)",
                         (item_id, store.active_id, name, mime, len(raw), content, status, now()))
    return {"id": item_id, "name": name, "size": len(raw), "mime": mime, "status": status,
            "extracted_characters": len(content), "external_upload": False,
            "limitation": "Imagens: armazenamento local e miniatura; análise visual não habilitada." if status.startswith("stored_image") else
                          "Extração limitada a 12000 caracteres; fórmulas XLSX não são recalculadas e PDFs digitalizados não têm OCR."}
