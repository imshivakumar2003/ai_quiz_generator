import logging
from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    jsonify,
    current_app,
)
from app.database import db
from app.models.document import Document
from app.services.document_service import DocumentProcessingError

logger = logging.getLogger(__name__)
documents_bp = Blueprint("documents", __name__, url_prefix="/documents")


@documents_bp.route("")
def list_documents():
    """Lists all uploaded documents."""
    docs = Document.query.order_by(Document.created_at.desc()).all()
    return render_template("documents.html", documents=docs)


@documents_bp.route("/upload", methods=["GET", "POST"])
def upload_document():
    """Handles document upload interface and processing."""
    if request.method == "GET":
        return render_template("upload.html")

    doc_service = current_app.extensions["document_service"]
    chunking_service = current_app.extensions["chunking_service"]
    vector_service = current_app.extensions["vector_service"]

    # Check file in request
    if "file" not in request.files:
        if request.headers.get("X-Requested-With") == "XMLHttpRequest" or request.is_json:
            return jsonify({"success": False, "error": "No file uploaded."}), 400
        flash("No file was selected.", "danger")
        return redirect(url_for("documents.upload_document"))

    file = request.files["file"]
    valid, err = doc_service.validate_file(file)
    if not valid:
        if request.headers.get("X-Requested-With") == "XMLHttpRequest" or request.is_json:
            return jsonify({"success": False, "error": err}), 400
        flash(err, "danger")
        return redirect(url_for("documents.upload_document"))

    try:
        stored_filename, original_filename, file_size, file_hash = doc_service.save_file(file)
        ext = original_filename.rsplit(".", 1)[1].lower() if "." in original_filename else "txt"

        # Check for duplicate hash
        existing_doc = Document.query.filter_by(file_hash=file_hash).first()
        if existing_doc:
            msg = f"Document '{original_filename}' was already uploaded previously."
            if request.headers.get("X-Requested-With") == "XMLHttpRequest" or request.is_json:
                return jsonify({
                    "success": True,
                    "document_id": existing_doc.id,
                    "message": msg,
                    "redirect_url": url_for("quizzes.generate_quiz_view", doc_id=existing_doc.id),
                })
            flash(msg, "info")
            return redirect(url_for("quizzes.generate_quiz_view", doc_id=existing_doc.id))

        # Create Document record
        doc_record = Document(
            filename=stored_filename,
            original_filename=original_filename,
            file_type=ext,
            file_size=file_size,
            file_hash=file_hash,
            processing_status="processing",
        )
        db.session.add(doc_record)
        db.session.commit()

        # Extract text & chunk
        file_path = doc_service.upload_folder / stored_filename
        pages = doc_service.extract_text_and_metadata(file_path, ext)
        chunks = chunking_service.chunk_document_pages(pages, doc_record.id, original_filename)

        if not chunks:
            doc_record.processing_status = "failed"
            doc_record.error_message = "No readable text chunks could be extracted."
            db.session.commit()
            raise DocumentProcessingError("No readable text chunks could be extracted.")

        # Store in ChromaDB
        stored_count = vector_service.store_document_chunks(chunks)
        doc_record.chunk_count = stored_count
        doc_record.processing_status = "indexed"
        doc_record.error_message = None
        db.session.commit()

        success_msg = f"Successfully uploaded and indexed '{original_filename}' ({stored_count} chunks)."
        if request.headers.get("X-Requested-With") == "XMLHttpRequest" or request.is_json:
            return jsonify({
                "success": True,
                "document_id": doc_record.id,
                "message": success_msg,
                "redirect_url": url_for("quizzes.generate_quiz_view", doc_id=doc_record.id),
            })

        flash(success_msg, "success")
        return redirect(url_for("quizzes.generate_quiz_view", doc_id=doc_record.id))

    except Exception as e:
        logger.error(f"Upload error: {e}", exc_info=True)
        if "doc_record" in locals() and doc_record.id:
            doc_record.processing_status = "failed"
            doc_record.error_message = str(e)
            db.session.commit()

        err_msg = str(e) if isinstance(e, DocumentProcessingError) else f"Error processing document: {str(e)}"
        if request.headers.get("X-Requested-With") == "XMLHttpRequest" or request.is_json:
            return jsonify({"success": False, "error": err_msg}), 400
        flash(err_msg, "danger")
        return redirect(url_for("documents.upload_document"))


@documents_bp.route("/<doc_id>")
def view_document(doc_id):
    """Document details and chunk inspection view."""
    document = db.session.get(Document, doc_id)
    if not document:
        flash("Document not found.", "danger")
        return redirect(url_for("documents.list_documents"))

    vector_svc = current_app.extensions["vector_service"]
    chunks = vector_svc.get_all_chunks_for_document(document.id)

    return render_template("document_detail.html", document=document, chunks=chunks)


@documents_bp.route("/<doc_id>/reindex", methods=["POST"])
def reindex_document(doc_id):
    """Re-processes text extraction and updates vector index in ChromaDB."""
    document = db.session.get(Document, doc_id)
    if not document:
        flash("Document not found.", "danger")
        return redirect(url_for("documents.list_documents"))

    doc_service = current_app.extensions["document_service"]
    chunking_service = current_app.extensions["chunking_service"]
    vector_service = current_app.extensions["vector_service"]

    try:
        file_path = doc_service.upload_folder / document.filename
        pages = doc_service.extract_text_and_metadata(file_path, document.file_type)
        chunks = chunking_service.chunk_document_pages(pages, document.id, document.original_filename)
        stored_count = vector_service.store_document_chunks(chunks)

        document.chunk_count = stored_count
        document.processing_status = "indexed"
        document.error_message = None
        db.session.commit()
        flash(f"Successfully re-indexed '{document.original_filename}' ({stored_count} chunks).", "success")
    except Exception as e:
        document.processing_status = "failed"
        document.error_message = str(e)
        db.session.commit()
        flash(f"Re-indexing failed: {str(e)}", "danger")

    return redirect(url_for("documents.view_document", doc_id=doc_id))


@documents_bp.route("/<doc_id>/delete", methods=["POST"])
def delete_document(doc_id):
    """Deletes document file, Chroma vector entries, and database record."""
    document = db.session.get(Document, doc_id)
    if not document:
        flash("Document not found.", "danger")
        return redirect(url_for("documents.list_documents"))

    doc_service = current_app.extensions["document_service"]
    vector_service = current_app.extensions["vector_service"]

    # Delete local file
    try:
        file_path = doc_service.upload_folder / document.filename
        if file_path.exists():
            file_path.unlink()
    except Exception as e:
        logger.warning(f"Failed to delete disk file: {e}")

    # Delete vector embeddings
    vector_service.delete_document_chunks(document.id)

    # Delete DB record
    doc_name = document.original_filename
    db.session.delete(document)
    db.session.commit()

    flash(f"Document '{doc_name}' and its vector embeddings were deleted.", "success")
    return redirect(url_for("documents.list_documents"))
