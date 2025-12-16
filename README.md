# Handwritten Grader

A FastAPI web application that extracts text from handwritten documents using Azure Document Intelligence (OCR) and provides AI-powered grading capabilities with answer key support.

## Features

- 📄 **Document Upload**: Support for PDF and image files (PNG, JPG, JPEG, TIFF, BMP)
- 🔑 **Answer Key Support**: Upload and store handwritten answer keys for comparison
- 🔍 **OCR Text Extraction**: Uses Azure Document Intelligence prebuilt Read model
- 🤖 **AI Grading**: Compare student submissions against answer key with AI feedback
- 📊 **Score Calculation**: Automatic total score and percentage calculation
- 🎨 **Modern Web Interface**: Clean, responsive HTML interface with two-step workflow
- ⚡ **Async Processing**: Fully async endpoints for optimal performance
- 💾 **Persistent Storage**: Answer keys saved to JSON file for reuse
- 🔧 **Manual Adjustment**: Edit answer_key.json to customize question mappings

## Project Structure

```
handwritten_grader/
├── main.py                      # FastAPI application with routes
│                                # - POST /upload-key (answer key upload)
│                                # - POST /upload (student submission)
│                                # - GET /answer-key-status
├── services/
│   ├── azure_document.py       # Azure Document Intelligence integration
│   └── ai_grader.py            # AI grading with answer key comparison
├── templates/
│   └── index.html              # Two-step upload interface (key + submission)
├── uploads/                    # Temporary storage for uploaded files
├── answer_key.json             # Stored answer key (auto-generated)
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

# Azure OpenAI API for GPT-5-nano AI Grading
AZURE_OPENAI_KEY=your_azure_openai_api_key_here
AZURE_OPENAI_ENDPOINT=https://your-resource.cognitiveservices.azure.com/
AZURE_OPENAI_DEPLOYMENT=gpt-5-nano
AZURE_OPENAI_API_VERSION=2024-12-01-preview
```

**Important**: Replace the placeholder values with your actual Azure credentials.

### 5. Run the Application

```powershell
uvicorn main:app --reload
```

The application will start at `http://127.0.0.1:8000`

## Usage

### Step 1: Upload Answer Key

1. **Open the web interface**: Navigate to `http://127.0.0.1:8000` in your browser
2. **Upload answer key**: In the "Step 1" section, choose your answer key PDF/image
3. **Submit**: Click "Upload Answer Key"
4. **Confirmation**: You'll see a success message with the number of questions extracted

**Note**: Each page in the answer key is automatically mapped to a question (Q1, Q2, Q3, etc.)

### Step 2: Upload Student Submission

1. **Upload student file**: In the "Step 2" section, choose the student's submission
2. **Submit**: Click "Upload and Grade"
3. **View results**: See:
   - Total score and percentage
   - Question-by-question breakdown with points
   - Extracted text from each page
   - AI feedback for each answer
   - Full JSON response

### Manual Adjustment of Answer Key

After uploading an answer key, a file named `answer_key.json` is created. You can manually edit this file to:

- **Combine pages**: Merge multiple pages into one question
- **Fix OCR errors**: Correct any text extraction mistakes
- **Rename questions**: Change "Q1" to "Problem_1" or any custom ID
- **Add/remove questions**: Manually adjust the question set

**Example answer_key.json:**
```json
{
  "Q1": "The capital of France is Paris.",
  "Q2": "2 + 2 = 4",
  "Q3": "Photosynthesis is the process..."
}
```

After editing, restart the application or upload a new answer key.

## API Endpoints

### `GET /`
Returns the HTML upload interface.

### `POST /upload-key`
Upload and process an answer key document.

**Request:**
- Method: `POST`
- Content-Type: `multipart/form-data`
- Body: File field named `file`

**Response:**
```json
{
  "success": true,
  "message": "Answer key uploaded and processed successfully",
  "questions_extracted": 3,
  "questions": {
    "Q1": "Answer text for question 1...",
    "Q2": "Answer text for question 2...",
    "Q3": "Answer text for question 3..."
  },
  "note": "You can manually edit answer_key.json to adjust question mappings if needed"
}
```

### `GET /answer-key-status`
Check if an answer key has been uploaded.

**Response:**
```json
{
  "has_answer_key": true,
  "questions_count": 3,
  "question_ids": ["Q1", "Q2", "Q3"]
}
```

### `POST /upload`
Upload student submission and grade against answer key.

**Request:**
- Method: `POST`
- Content-Type: `multipart/form-data`
- Body: File field named `file`

**Response:**
```json
{
  "success": true,
  "filename": "student_submission.pdf",
  "pages": [
    {
      "page_number": 1,
      "text": "Extracted text from page 1..."
    }
  ],
  "ai_grades": [
    {
      "question_id": "Q1",
      "page_number": 1,
      "grade": {
        "points": 8,
        "max_points": 10,
        "feedback": "Good answer...",
        "notes": "Student provided detailed response.",
        "word_count": 125,
        "status": "placeholder_with_key"
      }
    }
  ],
  "total_score": 24,
  "max_score": 30,
  "percentage": 80.0,
  "total_pages": 3
}
```

### `GET /health`
Health check endpoint for monitoring.

## AI Grading with Azure OpenAI GPT-5-nano

The application uses Azure OpenAI's GPT-5-nano model for intelligent grading!

### Features

- **Answer Key Comparison**: Compares student answers against uploaded answer keys
- **Intelligent Scoring**: Awards 0-10 points with partial credit for partially correct answers
- **Detailed Feedback**: Provides specific, constructive feedback on each answer
- **Error Handling**: Gracefully handles API errors and edge cases

### Configuration

1. Get your Azure OpenAI credentials:
   - Create an Azure OpenAI resource in the [Azure Portal](https://portal.azure.com)
   - Deploy the GPT-5-nano model
   - Get your API key and endpoint

2. Add credentials to your `.env` file:
   ```env
   AZURE_OPENAI_KEY=your_api_key_here
   AZURE_OPENAI_ENDPOINT=https://your-resource.cognitiveservices.azure.com/
   AZURE_OPENAI_DEPLOYMENT=gpt-5-nano
   AZURE_OPENAI_API_VERSION=2024-12-01-preview
   ```

The AI grading is automatically active once the credentials are configured.

### How It Works

```python
# The grade_with_ai() function uses Azure OpenAI GPT-5-nano to:
# 1. Compare student text with answer key
# 2. Evaluate correctness and completeness
# 3. Award points (0-10) with justification
# 4. Provide specific feedback and improvement suggestions

result = await grade_with_ai(
    student_text="The capital of France is Paris.",
    answer_key_text="Paris is the capital of France."
)
# Returns: {"points": 10, "feedback": "Correct answer...", ...}
```

### Customization

You can adjust the grading behavior in [services/ai_grader.py](services/ai_grader.py):
- **Temperature**: Currently 0.3 for consistent grading (can be adjusted)
- **Max Completion Tokens**: 500 tokens per response
- **API Version**: 2024-12-01-preview (can be updated as new versions release)
- **Prompts**: Customize system and user prompts for different grading styles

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
