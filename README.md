# Handwritten Grader

A FastAPI web application that extracts text from handwritten documents using Azure Document Intelligence (OCR) and provides AI-powered grading capabilities.

## Features

- 📄 **Document Upload**: Support for PDF and image files (PNG, JPG, JPEG, TIFF, BMP)
- 🔍 **OCR Text Extraction**: Uses Azure Document Intelligence prebuilt Read model
- 🤖 **AI Grading**: Placeholder for Claude Haiku 4.5 integration (ready for implementation)
- 🎨 **Modern Web Interface**: Clean, responsive HTML interface for file uploads
- ⚡ **Async Processing**: Fully async endpoints for optimal performance
- 📊 **JSON Results**: Returns structured data with page-by-page text and grades

## Project Structure

```
handwritten_grader/
├── main.py                      # FastAPI application with routes
├── services/
│   ├── azure_document.py       # Azure Document Intelligence integration
│   └── ai_grader.py            # AI grading logic (placeholder)
├── templates/
│   └── index.html              # Upload form and results display
├── uploads/                    # Temporary storage for uploaded files
├── requirements.txt            # Python dependencies
├── .env                        # Environment variables (create this)
└── README.md                   # This file
```

## Prerequisites

- Python 3.8 or higher
- Azure subscription with Document Intelligence resource
- (Future) Anthropic API key for Claude Haiku integration

## Setup Instructions

### 1. Clone or Download the Project

```powershell
cd c:\Projects\grading-application\handwritten_grader
```

### 2. Create a Virtual Environment

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 3. Install Dependencies

```powershell
pip install -r requirements.txt
```

### 4. Configure Azure Document Intelligence

#### Create an Azure Document Intelligence Resource:

1. Go to [Azure Portal](https://portal.azure.com)
2. Create a new "Azure AI Document Intelligence" resource
3. Note your **Endpoint** and **Key** from the resource

#### Set Environment Variables:

Create a `.env` file in the project root:

```env
# Azure Document Intelligence Configuration
AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT=https://your-resource.cognitiveservices.azure.com/
AZURE_DOCUMENT_INTELLIGENCE_KEY=your_api_key_here

# Future: Anthropic API for Claude Haiku (optional for now)
# ANTHROPIC_API_KEY=your_anthropic_key_here
```

**Important**: Replace the placeholder values with your actual Azure credentials.

### 5. Run the Application

```powershell
uvicorn main:app --reload
```

The application will start at `http://127.0.0.1:8000`

## Usage

1. **Open the web interface**: Navigate to `http://127.0.0.1:8000` in your browser
2. **Upload a document**: Click "Choose File" and select a PDF or image
3. **Submit**: Click "Upload and Grade"
4. **View results**: See extracted text and AI grading results on the page

## API Endpoints

### `GET /`
Returns the HTML upload interface.

### `POST /upload`
Accepts file uploads and returns OCR + grading results.

**Request:**
- Method: `POST`
- Content-Type: `multipart/form-data`
- Body: File field named `file`

**Response:**
```json
{
  "success": true,
  "filename": "document.pdf",
  "pages": [
    {
      "page_number": 1,
      "text": "Extracted text from page 1..."
    }
  ],
  "ai_grades": [
    {
      "page_number": 1,
      "grade": {
        "grade": "B+",
        "feedback": "Good work...",
        "notes": "Text contains approximately 150 words.",
        "word_count": 150,
        "status": "placeholder"
      }
    }
  ],
  "total_pages": 1
}
```

### `GET /health`
Health check endpoint for monitoring.

## Integrating Claude Haiku 4.5

The AI grading functionality is currently a placeholder. To integrate Claude Haiku:

### 1. Install Anthropic SDK

```powershell
pip install anthropic
```

### 2. Add API Key to `.env`

```env
ANTHROPIC_API_KEY=your_anthropic_key_here
```

### 3. Update `services/ai_grader.py`

Replace the placeholder `grade_with_ai()` function with actual Claude API calls. Detailed implementation guide is included in the file comments.

**Example implementation:**

```python
from anthropic import AsyncAnthropic

async def grade_with_ai(text: str) -> Dict[str, Any]:
    client = AsyncAnthropic(api_key=ANTHROPIC_API_KEY)
    
    prompt = f"""You are a teacher grading handwritten work. 
    Analyze the following text and provide:
    1. A grade (A-F)
    2. Detailed feedback
    3. Notes on completeness
    
    Text: {text}
    
    Respond in JSON format."""
    
    message = await client.messages.create(
        model="claude-3-haiku-20240307",
        max_tokens=1024,
        messages=[{"role": "user", "content": prompt}]
    )
    
    # Parse and return response
    return parse_ai_response(message.content[0].text)
```

## Development

### Running in Development Mode

```powershell
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### Testing the API with curl

```powershell
curl -X POST "http://127.0.0.1:8000/upload" -F "file=@test_document.pdf"
```

## Configuration

### Environment Variables

| Variable | Description | Required |
|----------|-------------|----------|
| `AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT` | Azure Document Intelligence endpoint URL | Yes |
| `AZURE_DOCUMENT_INTELLIGENCE_KEY` | Azure Document Intelligence API key | Yes |
| `ANTHROPIC_API_KEY` | Anthropic API key for Claude | No (future) |

### Allowed File Types

- PDF: `.pdf`
- Images: `.png`, `.jpg`, `.jpeg`, `.tiff`, `.bmp`

### File Size Limits

The default FastAPI limit is 10MB. To change this, modify `main.py`:

```python
app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    max_upload_size=50_000_000  # 50MB
)
```

## Error Handling

The application includes comprehensive error handling:

- **Invalid file types**: Returns 400 error
- **Azure API errors**: Logged and returned as 500 errors
- **Missing credentials**: Validation errors on startup
- **File processing errors**: Graceful error messages to user

## Logging

Logs are configured to output to console with timestamps:

```
2025-12-16 10:30:45 - main - INFO - File saved successfully: uploads/20251216_103045_document.pdf
2025-12-16 10:30:46 - services.azure_document - INFO - Starting text extraction...
2025-12-16 10:30:50 - services.azure_document - INFO - Successfully extracted text from 3 page(s)
```

## Security Considerations

- **Temporary files**: Uploaded files are automatically deleted after processing
- **Environment variables**: Keep `.env` file out of version control
- **API keys**: Never commit API keys to repository
- **File validation**: Only allowed file types are accepted

## Troubleshooting

### "Azure credentials not found" error

Ensure your `.env` file exists and contains valid credentials:

```env
AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT=https://...
AZURE_DOCUMENT_INTELLIGENCE_KEY=...
```

### Module import errors

Reinstall dependencies:

```powershell
pip install -r requirements.txt --force-reinstall
```

### Port already in use

Change the port:

```powershell
uvicorn main:app --reload --port 8001
```

## Future Enhancements

- [ ] Integrate Claude Haiku 4.5 for real AI grading
- [ ] Add user authentication
- [ ] Store results in database
- [ ] Batch document processing
- [ ] Export results to PDF/CSV
- [ ] Custom grading rubrics
- [ ] Multi-language support

## License

This project is for educational purposes.

## Support

For issues or questions:
1. Check the troubleshooting section
2. Review Azure Document Intelligence documentation
3. Check FastAPI documentation

## Credits

- **FastAPI**: Modern web framework
- **Azure Document Intelligence**: OCR and document analysis
- **Claude Haiku**: AI grading (future integration)
