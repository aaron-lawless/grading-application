"""
FastAPI application for handwritten grading using Azure Document Intelligence.
Provides web interface for uploading documents and extracting text for grading.
"""

import logging
import os
import shutil
from pathlib import Path
from typing import List, Dict, Any
from datetime import datetime

from fastapi import FastAPI, UploadFile, File, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles

from services.azure_document import extract_text_from_document
from services.ai_grader import grade_with_ai

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="Handwritten Grader",
    description="Upload documents for OCR and AI-powered grading",
    version="1.0.0"
)

# Setup templates
templates = Jinja2Templates(directory="templates")

# Create uploads directory if it doesn't exist
UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

# Allowed file extensions
ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".tiff", ".bmp"}


def validate_file_extension(filename: str) -> bool:
    """Validate that the uploaded file has an allowed extension."""
    return Path(filename).suffix.lower() in ALLOWED_EXTENSIONS


def save_upload_file(upload_file: UploadFile) -> Path:
    """
    Save uploaded file to temporary storage.
    
    Args:
        upload_file: The uploaded file from FastAPI
        
    Returns:
        Path to the saved file
        
    Raises:
        HTTPException: If file saving fails
    """
    try:
        # Create unique filename with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        file_extension = Path(upload_file.filename).suffix
        filename = f"{timestamp}_{upload_file.filename}"
        file_path = UPLOAD_DIR / filename
        
        # Save file
        with file_path.open("wb") as buffer:
            shutil.copyfileobj(upload_file.file, buffer)
        
        logger.info(f"File saved successfully: {file_path}")
        return file_path
    
    except Exception as e:
        logger.error(f"Error saving file: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to save file: {str(e)}")


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    """
    Render the main page with file upload form.
    
    Args:
        request: FastAPI request object for template context
        
    Returns:
        HTML page with upload form
    """
    return templates.TemplateResponse("index.html", {"request": request})


@app.post("/upload")
async def upload_file(file: UploadFile = File(...)) -> JSONResponse:
    """
    Handle file upload, extract text using Azure Document Intelligence,
    and grade using AI.
    
    Args:
        file: Uploaded PDF or image file
        
    Returns:
        JSON response with extracted pages and AI grades
        
    Raises:
        HTTPException: If file validation or processing fails
    """
    logger.info(f"Received upload request for file: {file.filename}")
    
    try:
        # Validate file extension
        if not validate_file_extension(file.filename):
            raise HTTPException(
                status_code=400,
                detail=f"Invalid file type. Allowed: {', '.join(ALLOWED_EXTENSIONS)}"
            )
        
        # Save uploaded file
        file_path = save_upload_file(file)
        
        try:
            # Extract text from document using Azure Document Intelligence
            logger.info("Starting text extraction...")
            pages = await extract_text_from_document(str(file_path))
            logger.info(f"Successfully extracted text from {len(pages)} page(s)")
            
            # Grade each page using AI (placeholder function)
            # TODO: Integrate Claude Haiku 4.5 API for actual grading
            logger.info("Starting AI grading...")
            ai_grades = []
            for page in pages:
                try:
                    grade_result = await grade_with_ai(page["text"])
                    ai_grades.append({
                        "page_number": page["page_number"],
                        "grade": grade_result
                    })
                except Exception as e:
                    logger.error(f"Error grading page {page['page_number']}: {str(e)}")
                    ai_grades.append({
                        "page_number": page["page_number"],
                        "grade": {"error": str(e)}
                    })
            
            logger.info("AI grading completed")
            
            # Return results
            return JSONResponse(content={
                "success": True,
                "filename": file.filename,
                "pages": pages,
                "ai_grades": ai_grades,
                "total_pages": len(pages)
            })
        
        finally:
            # Clean up uploaded file
            try:
                if file_path.exists():
                    file_path.unlink()
                    logger.info(f"Cleaned up temporary file: {file_path}")
            except Exception as e:
                logger.warning(f"Failed to delete temporary file: {str(e)}")
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error during upload processing: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"An error occurred while processing the file: {str(e)}"
        )


@app.get("/health")
async def health_check():
    """Health check endpoint for monitoring."""
    return {"status": "healthy", "service": "handwritten_grader"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
