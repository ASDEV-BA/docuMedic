# DocuMedic Frontend - Streamlit Application

A professional, medical-grade Streamlit frontend for the DocuMedic FastAPI backend that provides AI-powered medical report analysis and chatbot functionality.

## Features

### 🏥 Professional Medical Interface
- Clean, professional design optimized for medical use
- Responsive layout with medical-themed styling
- Intuitive navigation with tabbed interface
- Real-time API status monitoring

### 📄 File Upload & Processing
- Support for PDF and image formats (PNG, JPG, JPEG)
- Drag-and-drop file upload interface
- File validation and size checking
- Real-time processing status with progress indicators

### 📊 Report Analysis Display
- Structured display of AI-generated summaries
- Highlighted abnormality detection
- Expandable sections for detailed viewing
- Professional medical report formatting

### 💬 Medical Chatbot Interface
- Interactive chat interface for medical queries
- Context-aware responses based on uploaded reports
- Chat history management
- Professional medical terminology support

### 🔒 Security & Error Handling
- Comprehensive error handling for API failures
- Connection status monitoring
- Session state management
- Secure file handling

## Installation

1. **Install Dependencies**
   ```bash
   pip install -r requirements.txt
   ```

2. **Set Environment Variables**
   Create a `.env` file in the project root:
   ```env
   API_BASE_URL=http://localhost:8080
   OPENAI_API_KEY=your_openai_api_key_here
   ```

3. **Run the Frontend**
   ```bash
   streamlit run frontend.py
   ```

## Usage

### Starting the Application

1. **Start the FastAPI Backend**
   ```bash
   cd api
   python main.py
   ```

2. **Start the Streamlit Frontend**
   ```bash
   streamlit run frontend.py
   ```

3. **Access the Application**
   - Frontend: http://localhost:8501
   - Backend API: http://localhost:8080
   - API Documentation: http://localhost:8080/docs

### Using the Application

1. **Upload Medical Report**
   - Navigate to the "Upload & Analyze" tab
   - Select a PDF or image file
   - Click "Analyze Report" to process

2. **View Results**
   - Switch to "Report Results" tab
   - Review the AI-generated summary
   - Check detected abnormalities

3. **Chat with AI Assistant**
   - Go to "Medical Chat" tab
   - Ask questions about your report
   - Get AI-powered medical insights

## Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `API_BASE_URL` | FastAPI backend URL | `http://localhost:8080` |
| `OPENAI_API_KEY` | OpenAI API key for AI features | Required |

### Customization

The application can be customized by modifying:

- **Styling**: Edit the CSS in the `frontend.py` file
- **Configuration**: Modify `config.py` for app settings
- **API Endpoints**: Update API calls in the main functions

## File Structure

```
├── frontend.py          # Main Streamlit application
├── config.py           # Configuration settings
├── requirements.txt    # Python dependencies
├── FRONTEND_README.md  # This file
└── .env               # Environment variables (create this)
```

## API Integration

The frontend integrates with the following FastAPI endpoints:

- `POST /upload/` - Upload and process medical reports
- `POST /chat/chat/` - Chat with AI assistant

### Error Handling

The application includes comprehensive error handling for:
- Network connectivity issues
- API response errors
- File upload failures
- Invalid file formats

## Development

### Adding New Features

1. **New API Endpoints**: Update the API calls in `frontend.py`
2. **UI Components**: Add new Streamlit components as needed
3. **Styling**: Modify the CSS for custom styling

### Testing

1. **Local Testing**: Run both backend and frontend locally
2. **API Testing**: Use the FastAPI docs at `/docs`
3. **Frontend Testing**: Test all UI components and interactions

## Troubleshooting

### Common Issues

1. **API Connection Failed**
   - Check if the FastAPI backend is running
   - Verify the `API_BASE_URL` in your `.env` file
   - Check network connectivity

2. **File Upload Issues**
   - Ensure file format is supported (PDF, PNG, JPG, JPEG)
   - Check file size (max 50MB)
   - Verify file is not corrupted

3. **Chat Not Working**
   - Ensure a report is uploaded first
   - Check OpenAI API key configuration
   - Verify backend chatbot endpoint is working

### Debug Mode

Enable debug mode by setting:
```python
# In frontend.py
st.set_page_config(debug=True)
```

## Security Considerations

- All file uploads are processed securely
- No sensitive data is stored locally
- API keys are managed through environment variables
- Session state is managed securely by Streamlit

## Performance

- Optimized for medical report processing
- Efficient file handling and display
- Responsive UI for various screen sizes
- Minimal memory footprint

## Support

For issues and questions:
1. Check the troubleshooting section
2. Review the FastAPI backend logs
3. Verify environment configuration
4. Test with sample medical reports

## License

This frontend is part of the DocuMedic project and follows the same licensing terms as the main application.
