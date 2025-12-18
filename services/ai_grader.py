"""
AI Grader service using OpenAI GPT-5-nano.
This module provides AI-powered grading by comparing student submissions
against answer keys using OpenAI's GPT-5-nano model.
"""

import logging
import os
import json
from typing import Dict, Any, Optional

from openai import AsyncAzureOpenAI
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logger = logging.getLogger(__name__)

# Azure OpenAI API configuration
AZURE_OPENAI_KEY = os.getenv("AZURE_OPENAI_KEY")
AZURE_OPENAI_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT")
AZURE_OPENAI_DEPLOYMENT = os.getenv("AZURE_OPENAI_DEPLOYMENT", "gpt-5-nano")
AZURE_OPENAI_API_VERSION = os.getenv("AZURE_OPENAI_API_VERSION", "2024-12-01-preview")

# Initialize Azure OpenAI client
if AZURE_OPENAI_KEY and AZURE_OPENAI_ENDPOINT:
    client = AsyncAzureOpenAI(
        api_key=AZURE_OPENAI_KEY,
        azure_endpoint=AZURE_OPENAI_ENDPOINT,
        api_version=AZURE_OPENAI_API_VERSION
    )
    logger.info(f"Azure OpenAI client initialized with endpoint: {AZURE_OPENAI_ENDPOINT}")
else:
    client = None
    logger.warning("Azure OpenAI credentials not configured")


async def extract_questions(text: str) -> Dict[str, Dict[str, Any]]:
    """
    Use AI to parse text and extract individual questions with their metadata.
    
    This function intelligently breaks down a document that may contain multiple
    questions into individual question objects with type information.
    
    Args:
        text: Extracted text from document (may contain multiple questions)
        
    Returns:
        Dictionary mapping question IDs to question objects:
        {
            "Q1": {
                "text": "question text...",
                "type": "text|checkbox|multiple_choice|fill_blank|matching",
                "number": "1"
            },
            ...
        }
    """
    logger.info("Extracting individual questions using AI...")
    
    if not client:
        logger.error("Azure OpenAI client not initialized")
        return {"Q1": {"question": text, "answer": text, "type": "text", "number": "1"}}
    
    if not text or len(text.strip()) == 0:
        logger.warning("Empty text provided for question extraction")
        return {}
    
    try:
        system_prompt = """You are an expert at analyzing educational documents and extracting individual questions.

CRITICAL: For worksheets with numbered problems (1., 2., 3., etc.), treat EACH numbered item as a SEPARATE question.
Do NOT combine multiple problems into one question.

Question Types:
- "text": Open-ended text response, short answer, or essay
- "checkbox": True/False, Yes/No, or checkbox questions
- "multiple_choice": Questions with multiple options (A, B, C, D, etc.)
- "fill_blank": Fill in the blank questions
- "matching": Matching pairs or connect items
- "math": Mathematical problems or calculations
- "other": Any other question type

For WORKSHEETS with numbered problems:
1. The title/instructions are context, NOT separate questions
2. Each numbered item (1., 2., 3., etc.) is a separate question
3. Extract the specific problem/task for each number
4. Include the expected answer if shown in the answer key

For each question found:
1. Assign sequential ID (Q1, Q2, Q3, etc.)
2. Put only the specific problem text in "question" field
3. Put the expected answer/solution in "answer" field
4. Identify the question type
5. Use the original problem number

Return structured JSON with question details."""
        
        user_prompt = f"""Analyze this document and extract ALL individual questions/problems.

Text:
{text}

ANALYSIS STEPS:
1. Read the worksheet title, instructions, and any examples carefully
2. Understand what task students are being asked to perform
3. For each numbered item, determine:
   - What is GIVEN to the student (this is typically the question)
   - What the student must PRODUCE/CALCULATE/WRITE (this is the answer)
4. The instructions will tell you the direction: are students converting A→B or B→A?

IMPORTANT: If this is a worksheet with numbered problems (1., 2., 3., etc.), extract EACH numbered item as a separate question.

Return a JSON object following this structure:
{{
    "Q1": {{
        "question": "what is given to the student / what they must work with",
        "answer": "what the student must produce / the expected result",
        "type": "math|text|checkbox|multiple_choice|fill_blank|matching|other",
        "number": "1"
    }},
    "Q2": {{
        "question": "what is given",
        "answer": "what must be produced",
        "type": "appropriate type",
        "number": "2"
    }}
}}

HOW TO DETERMINE QUESTION vs ANSWER:
- Read what the instructions ASK the student to do
- The "question" is the INPUT (what is provided/given)
- The "answer" is the OUTPUT (what they must produce/write/solve for)
- Look at the example if provided - it shows the format

RULES:
- Analyze the instructions to understand the direction of the task
- Each numbered item (1., 2., 3., etc.) is a separate question
- Extract the specific inputs and outputs for each problem
- Do NOT include worksheet title/instructions in individual questions
- Use the original problem numbers (1, 2, 3, etc.)
- Identify question type based on content (math, text, multiple_choice, etc.)
- Extract ALL numbered problems individually"""
        
        response = await client.chat.completions.create(
            model=AZURE_OPENAI_DEPLOYMENT,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            max_completion_tokens=3000
        )
        
        # Validate response content
        content = response.choices[0].message.content
        if not content or content.strip() == "":
            logger.error(f"Empty response from AI. Response object: {response}")
            logger.error(f"Finish reason: {response.choices[0].finish_reason}")
            return {"Q1": {"question": text, "answer": text, "type": "text", "number": "1"}}
        
        questions_data = json.loads(content)
        
        # Validate and normalize the structure
        normalized_questions = {}
        for q_id, q_data in questions_data.items():
            if isinstance(q_data, str):
                # Old format compatibility: convert string to object
                normalized_questions[q_id] = {
                    "question": q_data,
                    "answer": q_data,
                    "type": "text",
                    "number": q_id.replace("Q", "")
                }
            elif isinstance(q_data, dict):
                # New format with question and answer separated
                if "question" in q_data and "answer" in q_data:
                    normalized_questions[q_id] = {
                        "question": q_data.get("question", ""),
                        "answer": q_data.get("answer", ""),
                        "type": q_data.get("type", "text"),
                        "number": q_data.get("number", q_id.replace("Q", ""))
                    }
                # Backward compatibility with old "text" format
                elif "text" in q_data:
                    normalized_questions[q_id] = {
                        "question": q_data.get("text", ""),
                        "answer": q_data.get("text", ""),
                        "type": q_data.get("type", "text"),
                        "number": q_data.get("number", q_id.replace("Q", ""))
                    }
                else:
                    # Fallback
                    text_content = str(q_data)
                    normalized_questions[q_id] = {
                        "question": text_content,
                        "answer": text_content,
                        "type": "text",
                        "number": q_id.replace("Q", "")
                    }
        
        logger.info(f"Successfully extracted {len(normalized_questions)} questions")
        for q_id, q_info in normalized_questions.items():
            logger.info(f"  {q_id}: Type={q_info['type']}, Number={q_info['number']}")
        
        return normalized_questions
        
    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse AI response as JSON: {str(e)}", exc_info=True)
        return {"Q1": {"question": text, "answer": text, "type": "text", "number": "1"}}
    except Exception as e:
        logger.error(f"Error extracting questions: {str(e)}", exc_info=True)
        logger.error(f"Azure OpenAI config - Endpoint: {AZURE_OPENAI_ENDPOINT}, Deployment: {AZURE_OPENAI_DEPLOYMENT}, API Version: {AZURE_OPENAI_API_VERSION}")
        # Fallback: treat entire text as one question
        return {"Q1": {"question": text, "answer": text, "type": "text", "number": "1"}}


async def extract_student_answers(text: str) -> Dict[str, str]:
    """
    Extract student's answers from their submission.
    
    Unlike extract_questions which processes answer keys with question/answer pairs,
    this function extracts just the answers students wrote for each numbered problem.
    
    Args:
        text: Extracted text from student's document
        
    Returns:
        Dictionary mapping question IDs to student's written answers:
        {"Q1": "student's answer for problem 1", "Q2": "answer 2", ...}
    """
    logger.info("Extracting student answers using AI...")
    
    if not client:
        logger.error("Azure OpenAI client not initialized")
        return {"Q1": text}
    
    if not text or len(text.strip()) == 0:
        logger.warning("Empty text provided for student answer extraction")
        return {}
    
    try:
        system_prompt = """You are an expert at analyzing student worksheets and extracting individual answers.

CRITICAL: Students write their answers next to numbered problems (1., 2., 3., etc.)
Your job is to extract EACH numbered answer separately - do NOT combine them into one.

Look for patterns like:
- "1. [answer]"
- "1 [answer]"
- "Problem 1: [answer]"

Extract ONLY the student's written answer for each number."""
        
        user_prompt = f"""Extract ALL individual student answers from this worksheet.

Student's Written Work:
{text}

TASK: Find every numbered problem (1., 2., 3., etc.) and extract what the student wrote for that problem.

Return a JSON object with this EXACT format:
{{
    "Q1": "student's answer for problem 1 only",
    "Q2": "student's answer for problem 2 only",
    "Q3": "student's answer for problem 3 only",
    "Q4": "student's answer for problem 4 only"
}}

CRITICAL RULES:
- Look for number patterns: "1.", "2.", "3.", etc.
- Extract EACH numbered answer SEPARATELY
- Do NOT combine multiple answers into one
- Use Q1, Q2, Q3, Q4, Q5, Q6, Q7, Q8, Q9, Q10, etc. as keys
- If 10 numbered problems exist, you must return Q1 through Q10
- Extract ONLY the student's answer (not the question/problem number itself)
- Ignore worksheet titles, instructions, and headers
- If student skipped a problem, use empty string ""

Example - If student wrote:
"1. 133604
2. 937921
3. 840562"

Return:
{{
    "Q1": "133604",
    "Q2": "937921",
    "Q3": "840562"
}}

Now extract ALL answers as separate entries. Return ONLY valid JSON."""
        
        response = await client.chat.completions.create(
            model=AZURE_OPENAI_DEPLOYMENT,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            max_completion_tokens=2000
        )
        
        # Validate response content
        content = response.choices[0].message.content
        if not content or content.strip() == "":
            logger.error(f"Empty response from AI. Response object: {response}")
            logger.error(f"Finish reason: {response.choices[0].finish_reason}")
            return {"Q1": text}
        
        # Extract JSON if wrapped in markdown code blocks
        content_clean = content.strip()
        if content_clean.startswith("```json"):
            content_clean = content_clean[7:]
        elif content_clean.startswith("```"):
            content_clean = content_clean[3:]
        if content_clean.endswith("```"):
            content_clean = content_clean[:-3]
        content_clean = content_clean.strip()
        
        student_answers = json.loads(content_clean)
        
        logger.info(f"Successfully extracted {len(student_answers)} student answers")
        for q_id, answer in student_answers.items():
            logger.info(f"  {q_id}: {len(str(answer))} characters")
        
        return student_answers
        
    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse AI response as JSON: {str(e)}", exc_info=True)
        return {"Q1": text}
    except Exception as e:
        logger.error(f"Error extracting student answers: {str(e)}", exc_info=True)
        return {"Q1": text}


async def grade_with_ai(student_text: str, answer_key_text: Optional[Any] = None) -> Dict[str, Any]:
    """
    Grade extracted text using OpenAI GPT-5-nano model.
    
    Compares student submission against answer key and provides detailed feedback.
    
    Args:
        student_text: Extracted text from student's document page
        answer_key_text: Answer key - can be string or dict with 'text', 'type', 'number' fields
        
    Returns:
        Dictionary containing grading results:
        {
            "points": int (0-10),
            "max_points": int (default 10),
            "feedback": str,
            "notes": str,
            "word_count": int,
            "status": str
        }
    """
    logger.info(f"Grading text with GPT-5-nano - Has answer key: {answer_key_text is not None}")
    logger.debug(f"Answer key type: {type(answer_key_text)}")
    
    # Check if Azure OpenAI client is initialized
    if not client:
        logger.error("Azure OpenAI credentials not configured")
        return {
            "points": 0,
            "max_points": 10,
            "feedback": "AI grading unavailable: Azure OpenAI credentials not configured",
            "notes": "Please set AZURE_OPENAI_KEY and AZURE_OPENAI_ENDPOINT in your .env file",
            "word_count": len(student_text.split()) if student_text else 0,
            "status": "error_no_api_key"
        }
    
    # Handle empty text
    if not student_text or len(student_text.strip()) == 0:
        return {
            "points": 0,
            "max_points": 10,
            "feedback": "No text found to grade",
            "notes": "The page appears to be blank or text extraction failed",
            "word_count": 0,
            "status": "empty"
        }
    
    # Calculate basic metrics
    word_count = len(student_text.split())
    
    try:
        # Extract question metadata if available
        answer_key_type = None
        answer_key_number = None
        answer_key_question = None
        if isinstance(answer_key_text, dict):
            answer_key_type = answer_key_text.get("type", "text")
            answer_key_number = answer_key_text.get("number", "")
            answer_key_question = answer_key_text.get("question", "")
            # Use "answer" field if available, otherwise fall back to "text" or full dict
            answer_key_text = answer_key_text.get("answer", answer_key_text.get("text", str(answer_key_text)))
        
        # Construct the grading prompt
        if answer_key_text:
            # Grade with answer key comparison
            system_prompt = """You are an expert teacher grading student work. Analyze the student's answer against the answer key.

For EACH incorrect or incomplete part:
1. Extract the specific wrong statement/answer
2. Explain WHY it's wrong
3. Reference what the correct answer should be

Take into account the question type when grading:
- Text questions: Focus on content accuracy and completeness
- Checkbox/True-False: Must be exactly correct (all or nothing)
- Multiple choice: Must match the correct option
- Fill-in-blank: Check for key terms/concepts
- Math: Check calculations and final answer

Be fair but thorough. Consider partial credit for partially correct answers.
Respond ONLY with valid JSON."""
            
            type_info = f"\nQuestion Type: {answer_key_type}" if answer_key_type else ""
            number_info = f"\nQuestion Number: {answer_key_number}" if answer_key_number else ""
            question_info = f"\n\nQuestion: {answer_key_question}" if answer_key_question else ""
            
            user_prompt = f"""Answer Key:{type_info}{number_info}{question_info}
Expected Answer: {answer_key_text}

Student's Answer:
{student_text}

You MUST respond with ONLY valid JSON. Do not include any text before or after the JSON.

Provide grading in this EXACT structure:

{{
    "points": 0,
    "max_points": 10,
    "correct_answers": [],
    "wrong_answers": [],
    "missing_answers": [],
    "feedback": ""
}}

Field requirements:
- points: number from 0 to 10
- max_points: always 10
- correct_answers: array of strings (each correct point student made)
- wrong_answers: array of objects, each with "question", "answer" and "reason" fields
- missing_answers: array of strings (important points not mentioned)
- feedback: string with overall assessment

Example with errors:
{{
    "points": 6,
    "max_points": 10,
    "correct_answers": ["Correctly identified photosynthesis", "Mentioned chlorophyll"],
    "wrong_answers": [
        {{
            "question": "1",
            "answer": "Plants breathe oxygen",
            "reason": "This is incorrect. Plants produce oxygen through photosynthesis and consume it during respiration, but they don't 'breathe' like animals. The correct answer is that plants take in CO2 and release O2 during photosynthesis."
        }}
    ],
    "missing_answers": ["Did not mention the role of sunlight", "Did not explain the chemical equation"],
    "feedback": "Good understanding of basic concepts but missing some key details about the process."
}}

If student is perfect, use empty arrays:
{{
    "points": 10,
    "max_points": 10,
    "correct_answers": ["All points correctly addressed"],
    "wrong_answers": [],
    "missing_answers": [],
    "feedback": "Excellent work!"
}}"""
        else:
            # Grade without answer key (general quality assessment)
            system_prompt = """You are an expert teacher evaluating student work. Provide:
1. Quality score (0-10 scale)
2. Constructive feedback on clarity, completeness, and coherence
3. Suggestions for improvement

Respond ONLY with valid JSON."""
            
            user_prompt = f"""Student's Answer:
{student_text}

Evaluate this work and provide your assessment in this exact JSON format:
{{
    "points": <number 0-10>,
    "feedback": "<detailed feedback on quality and clarity>",
    "notes": "<specific suggestions for improvement>"
}}"""
        
        # Call Azure OpenAI API
        logger.info(f"Calling Azure OpenAI GPT-5-nano API for grading...")
        logger.debug(f"System prompt length: {len(system_prompt)} chars")
        logger.debug(f"User prompt length: {len(user_prompt)} chars")
        
        response = await client.chat.completions.create(
            model=AZURE_OPENAI_DEPLOYMENT,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            max_completion_tokens=8000
        )
        
        # Parse the response
        ai_response = response.choices[0].message.content
        
        # Validate response is not empty
        if not ai_response or ai_response.strip() == "":
            logger.error(f"Empty response from AI")
            logger.error(f"Response object: {response}")
            logger.error(f"Finish reason: {response.choices[0].finish_reason}")
            logger.error(f"Full choice: {response.choices[0]}")
            return {
                "points": 5,
                "max_points": 10,
                "feedback": "AI returned empty response - possible content filter or model issue",
                "notes": f"Finish reason: {response.choices[0].finish_reason}",
                "word_count": word_count,
                "status": "error_empty_response",
                "correct_answers": [],
                "wrong_answers": [],
                "missing_answers": []
            }
        
        logger.info(f"Received GPT-5-nano response: {ai_response[:200]}...")
        
        # Extract JSON if wrapped in markdown code blocks
        ai_response_clean = ai_response.strip()
        if ai_response_clean.startswith("```json"):
            ai_response_clean = ai_response_clean[7:]  # Remove ```json
        elif ai_response_clean.startswith("```"):
            ai_response_clean = ai_response_clean[3:]  # Remove ```
        
        if ai_response_clean.endswith("```"):
            ai_response_clean = ai_response_clean[:-3]  # Remove trailing ```
        
        ai_response_clean = ai_response_clean.strip()
        logger.debug(f"Cleaned response (first 200 chars): {ai_response_clean[:200]}")
        
        result = json.loads(ai_response_clean)
        
        # Build response with new detailed format
        grading_result = {
            "points": int(result.get("points", 5)),
            "max_points": result.get("max_points", 10),
            "feedback": result.get("feedback", "AI grading completed"),
            "word_count": word_count,
            "status": "graded_with_key" if answer_key_text else "graded_without_key"
        }
        
        # Add detailed arrays if present (new format)
        if "correct_answers" in result:
            grading_result["correct_answers"] = result["correct_answers"]
        
        if "wrong_answers" in result:
            grading_result["wrong_answers"] = result["wrong_answers"]
            
        if "missing_answers" in result:
            grading_result["missing_answers"] = result["missing_answers"]
        
        # Backward compatibility: include notes if present
        if "notes" in result:
            grading_result["notes"] = result["notes"]
        
        logger.info(f"Grading complete: {grading_result['points']}/{grading_result['max_points']} points, "
                   f"{len(grading_result.get('correct_answers', []))} correct, "
                   f"{len(grading_result.get('wrong_answers', []))} wrong, "
                   f"{len(grading_result.get('missing_answers', []))} missing")
        
        return grading_result
        
    except json.JSONDecodeError as e:
        logger.error(f"===== JSON PARSE ERROR =====")
        logger.error(f"Error: {str(e)}")
        if 'ai_response' in locals():
            logger.error(f"Full raw AI response:\n{ai_response}")
            logger.error(f"Response length: {len(ai_response)} characters")
            logger.error(f"First 500 chars: {ai_response[:500]}")
        else:
            logger.error("ai_response variable not available")
        logger.error(f"===== END ERROR =====")
        return {
            "points": 5,
            "max_points": 10,
            "feedback": "AI grading completed but response format was invalid",
            "notes": f"JSON parse error: {str(e)}. Check console logs for raw response.",
            "word_count": word_count,
            "status": "error_json_parse",
            "correct_answers": [],
            "wrong_answers": [],
            "missing_answers": []
        }
    
    except Exception as e:
        logger.error(f"Error during AI grading: {str(e)}", exc_info=True)
        logger.error(f"Azure OpenAI config - Endpoint: {AZURE_OPENAI_ENDPOINT}, Deployment: {AZURE_OPENAI_DEPLOYMENT}, API Version: {AZURE_OPENAI_API_VERSION}")
        return {
            "points": 0,
            "max_points": 10,
            "feedback": f"AI grading failed: {str(e)}",
            "notes": "An error occurred during grading. Please check the console/logs for details.",
            "word_count": word_count,
            "status": "error"
        }


async def grade_multiple_pages(pages_data: list) -> list:
    """
    Grade multiple pages of extracted text.
    
    This is a convenience function to grade all pages from a document.
    
    Args:
        pages_data: List of page dictionaries with 'page_number' and 'text' keys
        
    Returns:
        List of grading results, one per page
    """
    logger.info(f"Grading {len(pages_data)} page(s)")
    
    results = []
    for page in pages_data:
        try:
            grade_result = await grade_with_ai(page["text"])
            results.append({
                "page_number": page["page_number"],
                "grade": grade_result
            })
        except Exception as e:
            logger.error(f"Error grading page {page['page_number']}: {str(e)}")
            results.append({
                "page_number": page["page_number"],
                "grade": {
                    "error": str(e),
                    "status": "failed"
                }
            })
    
    return results


def validate_api_configuration() -> bool:
    """
    Validate that API credentials are configured.
    
    Returns:
        True if credentials are set, False otherwise
    """
    if not AZURE_OPENAI_KEY or not AZURE_OPENAI_ENDPOINT:
        logger.warning(
            "Azure OpenAI credentials not configured. "
            "Set AZURE_OPENAI_KEY and AZURE_OPENAI_ENDPOINT environment variables for AI grading."
        )
        return False
    return True


# ============================================================================
# CONFIGURATION GUIDE FOR AZURE OPENAI GPT-5-NANO
# ============================================================================
"""
Azure OpenAI GPT-5-nano AI Grading is now ACTIVE!

Configuration:
1. Set up your Azure OpenAI credentials in .env file:
   AZURE_OPENAI_KEY=your_api_key_here
   AZURE_OPENAI_ENDPOINT=https://your-resource.cognitiveservices.azure.com/
   AZURE_OPENAI_DEPLOYMENT=gpt-5-nano
   AZURE_OPENAI_API_VERSION=2024-12-01-preview

2. The grade_with_ai() function uses Azure OpenAI GPT-5-nano to:
   - Compare student answers against answer keys
   - Provide detailed feedback and scoring (0-10 points)
   - Handle edge cases (empty text, API errors)
   - Return structured JSON responses

Features:
- Answer key comparison for accurate grading
- Partial credit for partially correct answers
- Constructive feedback with specific suggestions
- Fallback to quality assessment if no answer key
- Comprehensive error handling and logging

API Configuration:
- Deployment: gpt-5-nano
- Temperature: 0.3 (consistent grading)
- Max completion tokens: 500
- Response format: JSON
- API Version: 2024-12-01-preview

Usage:
- With answer key: grade_with_ai(student_text, answer_key_text)
- Without answer key: grade_with_ai(student_text)

The system automatically handles API errors and provides meaningful feedback
to users if issues occur during grading.
"""
