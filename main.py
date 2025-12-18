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
from services.ai_grader import grade_with_ai, extract_questions, extract_student_answers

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

# Answer key storage (in-memory with optional JSON persistence)
# Structure: {"Q1": "answer text", "Q2": "answer text", ...}
# 
# MANUAL ADJUSTMENT INSTRUCTIONS:
# After uploading an answer key, you can manually edit the "answer_key.json" file
# to adjust question mappings. For example:
# - Combine multiple pages into one question: {"Q1": "page 1 text + page 2 text"}
# - Rename question IDs: Change "Q1" to "Question_1" or "Problem_A"
# - Fix OCR errors in the answer key text
# - The application will automatically reload the answer_key.json on startup
#
ANSWER_KEY_STORAGE: Dict[str, Dict[str, Any]] = {}
ANSWER_KEY_FILE = Path("answer_key.json")

# Load answer key from file if it exists
if ANSWER_KEY_FILE.exists():
    try:
        import json
        with open(ANSWER_KEY_FILE, "r", encoding="utf-8") as f:
            loaded_data = json.load(f)
            # Handle backward compatibility with old formats
            for q_id, q_data in loaded_data.items():
                if isinstance(q_data, str):
                    # Old string format
                    ANSWER_KEY_STORAGE[q_id] = {
                        "question": q_data,
                        "answer": q_data,
                        "type": "text",
                        "number": q_id.replace("Q", "")
                    }
                elif isinstance(q_data, dict):
                    # Check if new format (question + answer) or old format (text)
                    if "question" in q_data and "answer" in q_data:
                        ANSWER_KEY_STORAGE[q_id] = q_data
                    elif "text" in q_data:
                        # Convert old text format to new format
                        ANSWER_KEY_STORAGE[q_id] = {
                            "question": q_data.get("text", ""),
                            "answer": q_data.get("text", ""),
                            "type": q_data.get("type", "text"),
                            "number": q_data.get("number", q_id.replace("Q", ""))
                        }
                    else:
                        ANSWER_KEY_STORAGE[q_id] = q_data
        logger.info(f"Loaded answer key with {len(ANSWER_KEY_STORAGE)} questions")
    except Exception as e:
        logger.warning(f"Failed to load answer key from file: {str(e)}")


def validate_file_extension(filename: str) -> bool:
    """Validate that the uploaded file has an allowed extension."""
    return Path(filename).suffix.lower() in ALLOWED_EXTENSIONS


def save_answer_key_to_file():
    """
    Save the current answer key to JSON file for persistence.
    
    Raises:
        Exception: If file saving fails
    """
    try:
        import json
        with open(ANSWER_KEY_FILE, "w", encoding="utf-8") as f:
            json.dump(ANSWER_KEY_STORAGE, f, indent=2, ensure_ascii=False)
        logger.info(f"Answer key saved to {ANSWER_KEY_FILE}")
    except Exception as e:
        logger.error(f"Failed to save answer key: {str(e)}")
        raise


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


@app.post("/upload-key")
async def upload_answer_key(file: UploadFile = File(...)) -> JSONResponse:
    """
    Handle answer key upload and extract text using Azure Document Intelligence.
    
    This endpoint allows teachers to upload a handwritten or printed answer key.
    The system extracts text from each page/question and stores it for comparison
    with student submissions.
    
    Args:
        file: Uploaded PDF or image file containing the answer key
        
    Returns:
        JSON response with extracted questions and confirmation
        {
            "success": true,
            "message": "Answer key uploaded successfully",
            "questions_extracted": 3,
            "questions": {"Q1": "answer text", "Q2": "answer text", ...}
        }
        
    Raises:
        HTTPException: If file validation or processing fails
    
    Notes:
        - By default, each page is mapped to a question (Q1, Q2, Q3, etc.)
        - Teachers can manually adjust the question mapping in the JSON file
        - The answer key is saved to both memory and answer_key.json for persistence
    """
    logger.info(f"Received answer key upload: {file.filename}")
    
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
            logger.info("Extracting text from answer key...")
            pages = await extract_text_from_document(str(file_path))
            logger.info(f"Successfully extracted text from {len(pages)} page(s)")
            
            # Combine all pages into one text block
            combined_text = "\n\n".join([page['text'] for page in pages])
            
            # Use AI to intelligently extract individual questions
            logger.info("Using AI to parse individual questions from answer key...")
            extracted_questions = await extract_questions(combined_text)
            
            # Clear existing answer key and store the extracted questions
            ANSWER_KEY_STORAGE.clear()
            ANSWER_KEY_STORAGE.update(extracted_questions)
            
            logger.info(f"Successfully extracted {len(extracted_questions)} questions from answer key")
            for q_id, q_data in extracted_questions.items():
                if isinstance(q_data, dict):
                    question_len = len(q_data.get('question', ''))
                    answer_len = len(q_data.get('answer', q_data.get('text', '')))
                    logger.info(f"  - {q_id}: Type={q_data.get('type', 'unknown')}, Question={question_len} chars, Answer={answer_len} chars")
                else:
                    logger.info(f"  - {q_id}: {len(q_data)} characters")
            
            # Save to JSON file for persistence
            save_answer_key_to_file()
            
            # Return success response
            return JSONResponse(content={
                "success": True,
                "message": "Answer key uploaded and processed successfully",
                "questions_extracted": len(ANSWER_KEY_STORAGE),
                "questions": ANSWER_KEY_STORAGE,
                "note": "You can manually edit answer_key.json to adjust question mappings if needed"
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
        logger.error(f"Unexpected error during answer key upload: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"An error occurred while processing the answer key: {str(e)}"
        )


@app.get("/answer-key-status")
async def get_answer_key_status() -> JSONResponse:
    """
    Check if an answer key has been uploaded.
    
    Returns:
        JSON response with answer key status:
        {
            "has_answer_key": true/false,
            "questions_count": int,
            "question_ids": ["Q1", "Q2", ...]
        }
    """
    return JSONResponse(content={
        "has_answer_key": len(ANSWER_KEY_STORAGE) > 0,
        "questions_count": len(ANSWER_KEY_STORAGE),
        "question_ids": list(ANSWER_KEY_STORAGE.keys())
    })


@app.post("/upload")
async def upload_file(file: UploadFile = File(...)) -> JSONResponse:
    """
    Handle student submission upload, extract text, and grade against answer key.
    
    This endpoint processes student submissions by:
    1. Extracting text from the uploaded document
    2. Comparing each question/page against the stored answer key
    3. Using AI to grade the student's work
    4. Calculating a total score
    
    Args:
        file: Uploaded PDF or image file (student submission)
        
    Returns:
        JSON response with extracted pages, AI grades, and total score:
        {
            "success": true,
            "filename": "student_submission.pdf",
            "pages": [{"page_number": 1, "text": "..."}],
            "ai_grades": [{"question_id": "Q1", "points": 8, "feedback": "..."}],
            "total_score": 85,
            "max_score": 100
        }
        
    Raises:
        HTTPException: If file validation or processing fails, or if no answer key exists
    """
    logger.info(f"Received student submission: {file.filename}")
    
    try:
        # Check if answer key exists
        if not ANSWER_KEY_STORAGE:
            raise HTTPException(
                status_code=400,
                detail="No answer key has been uploaded yet. Please upload an answer key first using the /upload-key endpoint."
            )
        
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
            logger.info("Extracting text from student submission...")
            pages = await extract_text_from_document(str(file_path))
            logger.info(f"Successfully extracted text from {len(pages)} page(s)")
            
            # Combine all pages into one text block
            combined_text = "\n\n".join([page['text'] for page in pages])
            
            # Use AI to extract student's answers (not questions - students only write answers)
            logger.info("Using AI to extract student answers from submission...")
            student_answers = await extract_student_answers(combined_text)
            
            logger.info(f"Successfully extracted {len(student_answers)} answers from student submission")
            
            # Grade each student question using AI with answer key comparison
            logger.info("Starting AI grading with answer key comparison...")
            ai_grades = []
            total_points = 0
            max_points = 0
            
            # Match student answers with answer key questions
            for question_id in sorted(student_answers.keys()):
                try:
                    student_answer_text = student_answers[question_id]
                    
                    # Get corresponding answer key
                    answer_key_data = ANSWER_KEY_STORAGE.get(question_id)
                    
                    if not answer_key_data:
                        logger.warning(f"No answer key found for {question_id}")
                        ai_grades.append({
                            "question_id": question_id,
                            "grade": {
                                "error": f"No answer key found for {question_id}",
                                "points": 0,
                                "feedback": "This question was not found in the answer key"
                            }
                        })
                        continue
                    
                    # Grade the student's answer against the answer key
                    logger.info(f"Grading {question_id}...")
                    grade_result = await grade_with_ai(
                        student_text=student_answer_text,
                        answer_key_text=answer_key_data
                    )
                    
                    # Extract metadata from answer key
                    question_type = "text"
                    question_number = question_id.replace("Q", "")
                    if isinstance(answer_key_data, dict):
                        question_type = answer_key_data.get("type", "text")
                        question_number = answer_key_data.get("number", question_number)
                    
                    ai_grades.append({
                        "question_id": question_id,
                        "question_type": question_type,
                        "question_number": question_number,
                        "grade": grade_result
                    })
                    
                    # Accumulate scores
                    if "points" in grade_result:
                        total_points += grade_result["points"]
                    if "max_points" in grade_result:
                        max_points += grade_result["max_points"]
                    
                except Exception as e:
                    logger.error(f"Error grading {question_id}: {str(e)}")
                    ai_grades.append({
                        "question_id": question_id,
                        "grade": {"error": str(e)}
                    })
            
            logger.info(f"AI grading completed: {total_points}/{max_points} points")
            
            # Return results with total score
            return JSONResponse(content={
                "success": True,
                "filename": file.filename,
                "questions_extracted": len(student_answers),
                "ai_grades": ai_grades,
                "total_score": total_points,
                "max_score": max_points if max_points > 0 else len(student_answers) * 10,
                "percentage": round((total_points / max_points * 100) if max_points > 0 else 0, 2)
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
