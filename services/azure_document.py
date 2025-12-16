"""
Azure Document Intelligence service for OCR and text extraction.
Uses the Azure AI Document Intelligence SDK (formerly Form Recognizer) 
to extract text from uploaded documents.
"""

import logging
import os
from typing import List, Dict, Any

from azure.core.credentials import AzureKeyCredential
from azure.ai.formrecognizer import DocumentAnalysisClient
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logger = logging.getLogger(__name__)

# Azure Document Intelligence configuration
AZURE_ENDPOINT = os.getenv("AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT")
AZURE_KEY = os.getenv("AZURE_DOCUMENT_INTELLIGENCE_KEY")


def get_document_analysis_client() -> DocumentAnalysisClient:
    """
    Create and return an Azure Document Analysis client.
    
    Returns:
        DocumentAnalysisClient instance
        
    Raises:
        ValueError: If Azure credentials are not configured
    """
    if not AZURE_ENDPOINT or not AZURE_KEY:
        raise ValueError(
            "Azure Document Intelligence credentials not found. "
            "Please set AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT and "
            "AZURE_DOCUMENT_INTELLIGENCE_KEY environment variables."
        )
    
    credential = AzureKeyCredential(AZURE_KEY)
    client = DocumentAnalysisClient(endpoint=AZURE_ENDPOINT, credential=credential)
    return client


async def extract_text_from_document(file_path: str) -> List[Dict[str, Any]]:
    """
    Extract text from a document using Azure Document Intelligence.
    Uses the prebuilt Read/OCR model for text extraction.
    
    Args:
        file_path: Path to the document file (PDF or image)
        
    Returns:
        List of dictionaries containing page number and extracted text:
        [
            {"page_number": 1, "text": "extracted text from page 1"},
            {"page_number": 2, "text": "extracted text from page 2"},
            ...
        ]
        
    Raises:
        Exception: If text extraction fails
    """
    logger.info(f"Starting text extraction for file: {file_path}")
    
    try:
        # Get Azure client
        client = get_document_analysis_client()
        
        # Open and read the document file
        with open(file_path, "rb") as document_file:
            # Use the prebuilt-read model for OCR
            # This is an async operation that returns a poller
            poller = client.begin_analyze_document(
                model_id="prebuilt-read",
                document=document_file
            )
            
            # Wait for the analysis to complete
            logger.info("Waiting for Azure Document Intelligence analysis to complete...")
            result = poller.result()
        
        # Extract text per page
        pages_data = []
        
        for page_num, page in enumerate(result.pages, start=1):
            # Collect all text from lines on this page
            page_text_lines = []
            
            # Extract text from all lines on the page
            if hasattr(result, 'content'):
                # Build page text from content and page boundaries
                # The 'content' field contains all text in reading order
                page_content = []
                
                for line in page.lines:
                    page_content.append(line.content)
                
                page_text = "\n".join(page_content)
            else:
                page_text = ""
            
            pages_data.append({
                "page_number": page_num,
                "text": page_text
            })
            
            logger.info(f"Extracted {len(page_text)} characters from page {page_num}")
        
        logger.info(f"Successfully extracted text from {len(pages_data)} page(s)")
        return pages_data
    
    except ValueError as ve:
        # Configuration error
        logger.error(f"Configuration error: {str(ve)}")
        raise
    
    except Exception as e:
        # Log and re-raise the exception
        logger.error(f"Error extracting text from document: {str(e)}", exc_info=True)
        raise Exception(f"Failed to extract text from document: {str(e)}")


# Alternative async implementation using asyncio for true async support
# Note: The Azure SDK's begin_analyze_document is synchronous but uses polling
# This wrapper makes it compatible with FastAPI's async endpoints
async def extract_text_async(file_path: str) -> List[Dict[str, Any]]:
    """
    Async wrapper for text extraction.
    
    This function provides async compatibility with FastAPI.
    The Azure SDK currently uses synchronous polling, so we wrap it
    to maintain async compatibility in the FastAPI endpoint.
    
    Args:
        file_path: Path to the document file
        
    Returns:
        List of page data with extracted text
    """
    # For now, this calls the synchronous version
    # In the future, if Azure SDK adds native async support, update here
    return await extract_text_from_document(file_path)
