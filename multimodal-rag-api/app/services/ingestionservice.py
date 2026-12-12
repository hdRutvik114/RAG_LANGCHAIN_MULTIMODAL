
import hashlib
from pathlib import Path

from langchain_core.documents import Document
from langsmith import traceable

from app.core.database import SessionLocal
from app.embeddings.text_embeddings import TextEmbeddingService
from app.ingestion.chunker import split_document
from app.ingestion.loader import load_pdf_documents
from app.models.document import Document as DocumentRecord, DocumentChunk
from app.repositories.document_repository import DocumentRepository
from app.repositories.document_chunk_repository import DocumentChunkRepository
from app.vectorstore.pinecone import PineconeVectorStore


class IngestionService:
    def __init__(
        self,
        embedding_service: TextEmbeddingService,
        vector_store: PineconeVectorStore,
    ):
        self.embedding_service = embedding_service
        self.vector_store = vector_store

    @staticmethod
    def _create_document_id(file_path: str) -> str:
        normalized_path = str(Path(file_path).resolve()).lower()
        print(f"Normalized path for hashing: {normalized_path}")
        return hashlib.sha256(
            normalized_path.encode("utf-8")
        ).hexdigest()

    @staticmethod
    def _create_content_hash(text: str) -> str:
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    @traceable(name="ingest_file", run_type="chain")
    def ingest_file(self, file_path: str) -> dict:
        path = Path(file_path).resolve()
        print(f"Processing file: {path}")
        
        if path.suffix.lower() == ".pdf":
            documents = load_pdf_documents(str(path))
        
        elif path.suffix.lower() == ".txt":
            text = path.read_text(encoding="utf-8")
        
            if not text.strip():
                raise ValueError("File contains no text")

            documents = [
                Document(
                    page_content=text,
                    metadata={"source": path.name},
                )
            ]

        else:
            raise ValueError("Only PDF and TXT files are supported")
        # Hash the complete extracted content, including         page boundaries.
        full_text = "\n".join(
        f"Page {doc.metadata.get('page', 1)}\n{doc.page_content}"
        for doc in documents
        )

        document_id = self._create_document_id(str(path))
        content_hash = self._create_content_hash(full_text)
        source = path.name

        # Read the existing registry record and mark ingestion as processing.
        with SessionLocal() as session:
            repository = DocumentRepository(session)
            record = repository.get_by_document_id(document_id)

            if (
                record is not None
                and record.current_content_hash == content_hash
                and record.status == "completed"
            ):
                print(f"Skipping file: {path}")
                return {
                    "filename": source,
                    "document_id": document_id,
                    "content_hash": content_hash,
                    "chunks_created": record.chunk_count,
                    "chunks_stored": 0,
                    "status": "skipped",
                    "message": "Document content is unchanged.",
                }

            previous_hash = (
                record.current_content_hash if record is not None else None
            )

            if record is None:
                record = DocumentRecord(
                    document_id=document_id,
                    source=source,
                    status="processing",
                    chunk_count=0,
                )
                repository.create(record)
            else:
                record.source = source
                record.status = "processing"
                record.error_message = None
                repository.save(record)

            # Persist processing state before calling Pinecone.
            session.commit()

        try:
            chunks = []

            for document in documents:
                document.metadata.update({
                    "source": source,
                    "document_id": document_id,
                    "content_hash": content_hash,
                })
            
                chunks.extend(split_document(document))
            if not chunks:
                raise ValueError("Document produced no chunks")

            texts = [chunk.page_content for chunk in chunks]
            embeddings = self.embedding_service.embed_documents(texts)

            if len(texts) != len(embeddings):
                raise ValueError(
                    "Embedding count does not match chunk count"
                )

            # Deterministic IDs make retries of this version repeatable.
            vector_ids = self.vector_store.upsert_chunks(
                texts=texts,
                embeddings=embeddings,
                document_id=document_id,
                content_hash=content_hash,
                source=source,
                chunk_metadata=[
                {"page": chunk.metadata["page"]}
                if "page" in chunk.metadata else {}
                for chunk in chunks
                ],
            )
            
            if len(vector_ids) != len(chunks):
                raise RuntimeError(
                    "Not all document chunks were stored"
                )

            with SessionLocal() as session:
                repository = DocumentRepository(session)
                chunk_repository = DocumentChunkRepository(session)

                record = repository.get_by_document_id(document_id)

                if record is None:
                    raise RuntimeError(
                        "Document registry record disappeared"
                    )

                chunk_records = [
                    DocumentChunk(
                        vector_id=vector_id,
                        document_id=document_id,
                        content_hash=content_hash,
                        chunk_index=index,
                        text=chunk.page_content,
                        page=chunk.metadata.get("page"),
                    )
                    for index, (vector_id, chunk) in enumerate(
                        zip(vector_ids, chunks)
                    )
                ]

                chunk_repository.create_many(chunk_records)

                record.current_content_hash = content_hash
                record.status = "completed"
                record.chunk_count = len(vector_ids)
                record.error_message = None

                repository.save(record)
                session.commit()

            if previous_hash and previous_hash != content_hash:
                self.vector_store.delete_document_version(
                    document_id=document_id,
                    content_hash=previous_hash,
                )

                with SessionLocal() as session:
                    chunk_repository = DocumentChunkRepository(session)
                    chunk_repository.delete_document_version(
                        document_id=document_id,
                        content_hash=previous_hash,
                    )
                    session.commit()

            return {
                "filename": source,
                "document_id": document_id,
                "content_hash": content_hash,
                "chunks_created": len(chunks),
                "chunks_stored": len(vector_ids),
                "status": "completed",
            }

        except Exception as exc:
            # Preserve the previous hash so a failed update can be retried.
            try:
                with SessionLocal() as session:
                    repository = DocumentRepository(session)
                    record = repository.get_by_document_id(document_id)

                    if record is not None:
                        record.status = "failed"
                        record.error_message = str(exc)[:2000]
                        repository.save(record)
                        session.commit()
            except Exception:
                # Preserve the original ingestion error if status recording fails.
                pass

            raise
