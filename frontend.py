import streamlit as st
import requests
import json
import io
import base64
from datetime import datetime
import time
from typing import Optional, Dict, Any
import os
from dotenv import load_dotenv
import plotly.express as px
import plotly.graph_objects as go

# Load environment variables
load_dotenv()

# Configuration
API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8080")
SUPPORTED_FORMATS = ["pdf", "png", "jpg", "jpeg"]

# Page configuration
st.set_page_config(
    page_title="DocuMedic - Medical Report Analyzer",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for professional medical styling
st.markdown("""
<style>
    /* GLOBAL TEXT VISIBILITY RESET - HIGHEST PRIORITY */
    *:not(textarea), *:not(textarea)::before, *:not(textarea)::after {
        color: #1a1a1a !important;
    }
    
    /* Ensure textareas are excluded from global rule and have proper styling */
    textarea, .stTextArea textarea, .stTextArea > div > div > textarea {
        background-color: #ffffff !important;
        color: #1a1a1a !important;
        border: 2px solid #e0e0e0 !important;
    }
    
    /* Specific overrides for elements that should stay colored */
    .stButton > button, .stButton > button *, 
    .metric-card, .metric-card *, 
    .highlight-box, .highlight-box *,
    .main-header, .main-header * {
        color: white !important;
    }
    
    /* Main application background */
    .stApp {
        background-color: #ffffff !important;
    }
    
    /* BEAUTIFUL MAIN HEADER */
    .main-header {
        background: linear-gradient(135deg, #1e3c72 0%, #2a5298 50%, #667eea 100%);
        padding: 2rem;
        border-radius: 20px;
        color: white !important;
        text-align: center;
        margin-bottom: 2rem;
        box-shadow: 0 8px 32px rgba(30, 60, 114, 0.3);
        position: relative;
        overflow: hidden;
    }
    
    .main-header::before {
        content: '';
        position: absolute;
        top: 0;
        left: 0;
        right: 0;
        bottom: 0;
        background: linear-gradient(45deg, rgba(255,255,255,0.1) 0%, transparent 50%, rgba(255,255,255,0.1) 100%);
        pointer-events: none;
    }
    
    .main-header * {
        color: white !important;
        position: relative;
        z-index: 1;
    }
    
    /* ENHANCED UPLOAD SECTION */
    .upload-section {
        background: linear-gradient(135deg, #f8fbff 0%, #e8f4fd 100%);
        padding: 2.5rem;
        border-radius: 20px;
        border: 3px dashed #90caf9;
        text-align: center;
        margin: 1.5rem 0;
        box-shadow: 0 4px 20px rgba(144, 202, 249, 0.1);
        transition: all 0.3s ease;
    }
    
    .upload-section:hover {
        border-color: #42a5f5;
        background: linear-gradient(135deg, #e8f4fd 0%, #bbdefb 100%);
        transform: translateY(-2px);
        box-shadow: 0 6px 25px rgba(144, 202, 249, 0.2);
    }
    
    /* Main container and background fixes */
    .main .block-container {
        background: rgba(255, 255, 255, 0.95) !important;
        padding: 2rem !important;
        border-radius: 20px !important;
        margin: 20px !important;
        box-shadow: 0 10px 40px rgba(0,0,0,0.1) !important;
        backdrop-filter: blur(10px) !important;
        border: 1px solid rgba(255, 255, 255, 0.2) !important;
    }
    
    /* BEAUTIFUL STREAMLIT STYLING OVERRIDES */
    .stApp {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%) !important;
        min-height: 100vh !important;
    }
    
    /* All content containers with animations */
    .element-container {
        background-color: transparent !important;
        animation: fadeInUp 0.6s ease-out !important;
    }
    
    @keyframes fadeInUp {
        from {
            opacity: 0;
            transform: translateY(30px);
        }
        to {
            opacity: 1;
            transform: translateY(0);
        }
    }
    
    /* ENHANCED REPORT CARD STYLING */
    .report-card {
        background: linear-gradient(135deg, #ffffff 0%, #f8f9fa 100%);
        padding: 2rem;
        border-radius: 15px;
        box-shadow: 0 8px 25px rgba(0,0,0,0.1);
        margin: 1.5rem 0;
        border-left: 6px solid #2980b9;
        color: #1a1a1a !important;
        transition: all 0.3s ease;
    }
    
    .report-card:hover {
        transform: translateY(-5px);
        box-shadow: 0 12px 35px rgba(0,0,0,0.15);
    }
    
    .abnormality-card {
        background: #f8f9fa;
        border: 1px solid #dee2e6;
        border-radius: 8px;
        padding: 1rem;
        margin: 0.5rem 0;
        color: #1a1a1a !important;
        box-shadow: 0 1px 3px rgba(0,0,0,0.1);
    }
    
    .abnormality-card.error {
        background: #fff;
        border: 1px solid #fed7d7;
        color: #1a1a1a !important;
    }
    
    .abnormality-card.warning {
        background: #fff;
        border: 1px solid #ff9800;
        color: #1a1a1a !important;
    }
    
    .abnormality-card.info {
        background: #fff;
        border: 1px solid #93c5fd;
        color: #1a1a1a !important;
    }
    
    .report-metrics {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
        gap: 1rem;
        margin: 1rem 0;
    }
    
    .metric-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        padding: 1.5rem;
        border-radius: 12px;
        text-align: center;
        box-shadow: 0 4px 15px rgba(0,0,0,0.1);
    }
    
    .metric-value {
        font-size: 2rem;
        font-weight: bold;
        margin-bottom: 0.5rem;
    }
    
    .metric-label {
        font-size: 0.9rem;
        opacity: 0.9;
    }
    
    .summary-content {
        background: #ffffff;
        border: 1px solid #e9ecef;
        border-radius: 10px;
        padding: 1.5rem;
        margin: 1rem 0;
        box-shadow: 0 2px 8px rgba(0,0,0,0.05);
        color: #1a1a1a !important;
    }
    
    .summary-content * {
        color: #1a1a1a !important;
    }
    
    .summary-section {
        margin-bottom: 1.5rem;
        padding-bottom: 1rem;
        border-bottom: 1px solid #f1f3f4;
    }
    
    .summary-section:last-child {
        border-bottom: none;
        margin-bottom: 0;
    }
    
    .section-title {
        color: #2c3e50;
        font-weight: 600;
        margin-bottom: 0.5rem;
        display: flex;
        align-items: center;
        gap: 0.5rem;
    }
    
    .section-content {
        color: #555;
        line-height: 1.6;
    }
    
    .chart-container {
        background: #ffffff;
        border: 1px solid #e9ecef;
        border-radius: 10px;
        padding: 1.5rem;
        margin: 1rem 0;
        box-shadow: 0 2px 8px rgba(0,0,0,0.05);
    }
    
    .status-indicator {
        display: inline-block;
        width: 12px;
        height: 12px;
        border-radius: 50%;
        margin-right: 8px;
    }
    
    .status-success { background: #28a745; }
    .status-warning { background: #ffc107; }
    .status-error { background: #dc3545; }
    .status-info { background: #17a2b8; }
    
    .progress-bar {
        background: #e9ecef;
        border-radius: 10px;
        height: 8px;
        overflow: hidden;
        margin: 0.5rem 0;
    }
    
    .progress-fill {
        height: 100%;
        background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
        border-radius: 10px;
        transition: width 0.3s ease;
    }
    
    .highlight-box {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        padding: 1rem;
        border-radius: 8px;
        margin: 1rem 0;
        text-align: center;
    }
    
    .highlight-box h4 {
        margin: 0 0 0.5rem 0;
        font-size: 1.1rem;
    }
    
    .highlight-box p {
        margin: 0;
        opacity: 0.9;
    }
    
    .chat-message {
        padding: 1.5rem;
        margin: 0.8rem 0;
        border-radius: 12px;
        box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        font-size: 1rem;
        line-height: 1.6;
    }
    
    .user-message {
        background: #f8faff;
        border: 1px solid #e3f2fd;
        border-left: 4px solid #2196f3;
        color: #1a1a1a !important;
    }
    
    .user-message strong {
        color: #1976d2 !important;
        font-weight: 600;
    }
    
    .ai-message {
        background: #faf5ff;
        border: 1px solid #f3e5f5;
        border-left: 4px solid #9c27b0;
        color: #1a1a1a !important;
    }
    
    .ai-message strong {
        color: #7b1fa2 !important;
        font-weight: 600;
    }
    
    /* Ensure all text in chat messages is visible */
    .chat-message * {
        color: #1a1a1a !important;
    }
    
    /* Button styling for better visibility */
    .stButton > button {
        color: white !important;
        font-weight: 500 !important;
        border-radius: 8px !important;
        border: none !important;
        padding: 0.5rem 1rem !important;
    }
    
    .stButton > button[kind="primary"] {
        background: linear-gradient(90deg, #4CAF50 0%, #45a049 100%) !important;
        color: white !important;
    }
    
    .stButton > button[kind="secondary"] {
        background: linear-gradient(90deg, #f44336 0%, #da190b 100%) !important;
        color: white !important;
    }
    
    /* BEAUTIFUL FILE UPLOADER DESIGN */
    .stFileUploader, 
    .stFileUploader > div,
    .stFileUploader > div > div,
    .stFileUploader section,
    .stFileUploader section > div,
    [data-testid="stFileUploader"],
    [data-testid="stFileUploader"] > div,
    [data-testid="stFileUploader"] section {
        background: linear-gradient(135deg, #f8fbff 0%, #e3f2fd 100%) !important;
        color: #1a1a1a !important;
        border: 3px dashed #2196f3 !important;
        border-radius: 16px !important;
        padding: 30px !important;
        transition: all 0.3s ease !important;
        box-shadow: 0 4px 20px rgba(33, 150, 243, 0.1) !important;
    }
    
    .stFileUploader:hover,
    [data-testid="stFileUploader"]:hover {
        border-color: #1976d2 !important;
        background: linear-gradient(135deg, #e3f2fd 0%, #bbdefb 100%) !important;
        box-shadow: 0 6px 25px rgba(33, 150, 243, 0.2) !important;
        transform: translateY(-2px) !important;
    }
    
    .stFileUploader label,
    .stFileUploader span,
    .stFileUploader p,
    [data-testid="stFileUploader"] label,
    [data-testid="stFileUploader"] span,
    [data-testid="stFileUploader"] p {
        color: #1565c0 !important;
        background-color: transparent !important;
        font-weight: 500 !important;
        font-size: 1.1rem !important;
    }
    
    /* Beautiful file upload drag area */
    .stFileUploader > div > div > div {
        background: transparent !important;
        color: #1565c0 !important;
        border: none !important;
        border-radius: 12px !important;
        text-align: center !important;
    }
    
    /* ALL INPUT AND INTERACTIVE ELEMENTS - COMPREHENSIVE FIX */
    
    /* Select boxes */
    .stSelectbox > div > div,
    .stSelectbox > div > div > div,
    [data-testid="stSelectbox"] > div > div {
        background-color: #ffffff !important;
        color: #1a1a1a !important;
        border: 2px solid #e0e0e0 !important;
    }
    
    /* Number inputs */
    .stNumberInput > div > div > input,
    [data-testid="stNumberInput"] input {
        background-color: #ffffff !important;
        color: #1a1a1a !important;
        border: 2px solid #e0e0e0 !important;
    }
    
    /* Date inputs */
    .stDateInput > div > div > input,
    [data-testid="stDateInput"] input {
        background-color: #ffffff !important;
        color: #1a1a1a !important;
        border: 2px solid #e0e0e0 !important;
    }
    
    /* Text inputs */
    .stTextInput > div > div > input,
    [data-testid="stTextInput"] input {
        background-color: #ffffff !important;
        color: #1a1a1a !important;
        border: 2px solid #e0e0e0 !important;
    }
    
    /* Sliders */
    .stSlider,
    [data-testid="stSlider"] {
        background-color: transparent !important;
    }
    
    /* Radio buttons */
    .stRadio > label,
    [data-testid="stRadio"] label {
        color: #1a1a1a !important;
    }
    
    /* Checkboxes */
    .stCheckbox > label,
    [data-testid="stCheckbox"] label {
        color: #1a1a1a !important;
    }
    
    /* Ensure all labels are visible */
    label, .stLabel, [data-testid="stWidgetLabel"] {
        color: #1a1a1a !important;
        background-color: transparent !important;
    }
    
    /* CONTAINER AND LAYOUT FIXES */
    
    /* Expanders */
    .streamlit-expanderHeader,
    .streamlit-expanderContent,
    [data-testid="stExpander"] > div,
    [data-testid="stExpander"] summary {
        background-color: #ffffff !important;
        color: #1a1a1a !important;
    }
    
    /* Columns */
    .stColumn,
    [data-testid="column"] {
        background-color: transparent !important;
    }
    
    /* BEAUTIFUL TABS STYLING */
    .stTabs [data-baseweb="tab-list"] {
        background: linear-gradient(135deg, #f5f7fa 0%, #c3cfe2 100%) !important;
        border-radius: 15px !important;
        padding: 8px !important;
        margin-bottom: 20px !important;
        box-shadow: 0 4px 15px rgba(0,0,0,0.1) !important;
    }
    
    .stTabs [data-baseweb="tab"] {
        background-color: transparent !important;
        color: #1a1a1a !important;
        border-radius: 10px !important;
        padding: 12px 20px !important;
        margin: 0 4px !important;
        font-weight: 500 !important;
        transition: all 0.3s ease !important;
        border: none !important;
    }
    
    .stTabs [data-baseweb="tab"]:hover {
        background: rgba(33, 150, 243, 0.1) !important;
        color: #2196f3 !important;
    }
    
    .stTabs [data-baseweb="tab"][aria-selected="true"] {
        background: linear-gradient(135deg, #2196f3 0%, #1976d2 100%) !important;
        color: white !important;
        box-shadow: 0 4px 15px rgba(33, 150, 243, 0.3) !important;
    }
    
    .stTabs [data-baseweb="tab-panel"] {
        background-color: #ffffff !important;
        color: #1a1a1a !important;
        border-radius: 15px !important;
        padding: 30px !important;
        box-shadow: 0 4px 20px rgba(0,0,0,0.05) !important;
        margin-top: 10px !important;
    }
    
    /* Sidebar */
    .css-1d391kg,
    .stSidebar > div {
        background: linear-gradient(145deg, #f8f9fa 0%, #e9ecef 50%, #f8f9fa 100%) !important;
        border-right: 2px solid rgba(0,0,0,0.1) !important;
        box-shadow: 2px 0 10px rgba(0,0,0,0.1) !important;
    }
    
    /* Sidebar content styling */
    .stSidebar .stMarkdown,
    .stSidebar h1, .stSidebar h2, .stSidebar h3, .stSidebar h4, .stSidebar h5, .stSidebar h6,
    .stSidebar p, .stSidebar li, .stSidebar span, .stSidebar div {
        color: #2c3e50 !important;
    }
    
    /* Sidebar specific elements */
    .stSidebar .stSuccess {
        background-color: rgba(40, 167, 69, 0.1) !important;
        border: 1px solid #28a745 !important;
        color: #155724 !important;
    }
    
    .stSidebar .stWarning {
        background-color: rgba(255, 193, 7, 0.1) !important;
        border: 1px solid #ffc107 !important;
        color: #856404 !important;
    }
    
    .stSidebar .stError {
        background-color: rgba(220, 53, 69, 0.1) !important;
        border: 1px solid #dc3545 !important;
        color: #721c24 !important;
    }
    
    .stSidebar .stInfo {
        background-color: rgba(23, 162, 184, 0.1) !important;
        border: 1px solid #17a2b8 !important;
        color: #0c5460 !important;
    }
    
    /* Metrics */
    .metric-container,
    [data-testid="metric-container"] {
        background-color: #ffffff !important;
        color: #1a1a1a !important;
    }
    
    /* Help text for all widgets */
    .stHelp, [data-testid="stTooltipHoverTarget"] {
        color: #666 !important;
    }
    
    /* BEAUTIFUL UPLOAD BUTTON STYLING */
    .stFileUploader button,
    [data-testid="stFileUploader"] button {
        background: linear-gradient(135deg, #2196f3 0%, #1976d2 100%) !important;
        color: white !important;
        border: none !important;
        border-radius: 12px !important;
        padding: 12px 24px !important;
        font-weight: 600 !important;
        font-size: 1rem !important;
        box-shadow: 0 4px 15px rgba(33, 150, 243, 0.3) !important;
        transition: all 0.3s ease !important;
        text-transform: none !important;
        cursor: pointer !important;
    }
    
    .stFileUploader button:hover,
    [data-testid="stFileUploader"] button:hover {
        background: linear-gradient(135deg, #1976d2 0%, #1565c0 100%) !important;
        box-shadow: 0 6px 20px rgba(33, 150, 243, 0.4) !important;
        transform: translateY(-2px) !important;
    }
    
    /* TEXT AREA FIXES - HIGHEST PRIORITY - OVERRIDE GLOBAL RULE */
    textarea, 
    .stTextArea textarea, 
    .stTextArea > div > div > textarea,
    textarea[aria-label],
    input[type="text"],
    input[type="email"],
    input[type="password"] {
        background-color: #ffffff !important;
        color: #1a1a1a !important;
        border: 2px solid #e0e0e0 !important;
        border-radius: 8px !important;
        padding: 10px !important;
    }
    
    textarea:focus, 
    .stTextArea textarea:focus, 
    .stTextArea > div > div > textarea:focus,
    textarea[aria-label]:focus,
    input:focus {
        background-color: #ffffff !important;
        color: #1a1a1a !important;
        border-color: #2196f3 !important;
        box-shadow: 0 0 0 2px rgba(33, 150, 243, 0.2) !important;
        outline: none !important;
    }
    
    /* Placeholder text visibility */
    textarea::placeholder,
    .stTextArea textarea::placeholder,
    .stTextArea > div > div > textarea::placeholder,
    input::placeholder {
        color: #666 !important;
        opacity: 0.7 !important;
    }
    
    /* TEXT AREA FIXES - HIGHEST PRIORITY */
    .stTextArea textarea, 
    .stTextArea > div > div > textarea,
    textarea[aria-label], 
    textarea {
        background-color: #ffffff !important;
        color: #1a1a1a !important;
        border: 2px solid #e0e0e0 !important;
        border-radius: 8px !important;
        padding: 10px !important;
    }
    
    .stTextArea textarea:focus, 
    .stTextArea > div > div > textarea:focus,
    textarea:focus {
        background-color: #ffffff !important;
        color: #1a1a1a !important;
        border-color: #2196f3 !important;
        box-shadow: 0 0 0 2px rgba(33, 150, 243, 0.2) !important;
        outline: none !important;
    }
    
    /* Text area styling */
    .stTextArea > div > div > textarea {
        color: #1a1a1a !important;
        background-color: white !important;
        border: 2px solid #e0e0e0 !important;
        border-radius: 8px !important;
    }
    
    .stTextArea > div > div > textarea:focus {
        border-color: #2196f3 !important;
        box-shadow: 0 0 0 2px rgba(33, 150, 243, 0.2) !important;
    }
    
    /* Placeholder text visibility */
    .stTextArea > div > div > textarea::placeholder {
        color: #666 !important;
        opacity: 0.7 !important;
    }
    
    /* Help text styling */
    .stTextArea > label > div[data-testid="stMarkdownContainer"] > p {
        color: #666 !important;
        font-size: 0.85rem !important;
    }
    
    .chat-message strong {
        font-weight: 600 !important;
    }
    
    .loading-spinner {
        text-align: center;
        padding: 2rem;
    }
    
    .error-message {
        background: #ffebee;
        color: #c62828;
        padding: 1rem;
        border-radius: 8px;
        border-left: 4px solid #f44336;
    }
    
    .success-message {
        background: #e8f5e8;
        color: #2e7d32;
        padding: 1rem;
        border-radius: 8px;
        border-left: 4px solid #4caf50;
    }
    
    .sidebar .sidebar-content {
        background: #f8f9fa;
    }
    
    .stButton > button {
        background: linear-gradient(90deg, #2980b9 0%, #3498db 100%);
        color: white;
        border: none;
        border-radius: 25px;
        padding: 0.5rem 2rem;
        font-weight: bold;
    }
    
    .stButton > button:hover {
        background: linear-gradient(90deg, #1f4e79 0%, #2980b9 100%);
        transform: translateY(-2px);
        box-shadow: 0 4px 8px rgba(0,0,0,0.2);
    }
    
    /* COMPREHENSIVE TEXT VISIBILITY FIXES */
    
    /* All text elements - force dark text */
    .stMarkdown, .stText, .stCaption, .stMarkdown p, .stMarkdown div, 
    .stText p, .stText div, .stCaption p, .stCaption div {
        color: #1a1a1a !important;
    }
    
    /* Headers and titles */
    h1, h2, h3, h4, h5, h6, .stMarkdown h1, .stMarkdown h2, .stMarkdown h3, 
    .stMarkdown h4, .stMarkdown h5, .stMarkdown h6 {
        color: #1a1a1a !important;
    }
    
    /* All paragraph and span text */
    p, span, div, .stMarkdown p, .stMarkdown span, .stMarkdown div {
        color: #1a1a1a !important;
    }
    
    /* Streamlit specific containers */
    .element-container, .stMarkdown > div, [data-testid="stMarkdownContainer"],
    [data-testid="stMarkdownContainer"] > div, [data-testid="stMarkdownContainer"] p {
        color: #1a1a1a !important;
    }
    
    /* Tab content */
    .stTabs [data-baseweb="tab-list"], .stTabs [data-baseweb="tab"],
    .stTabs [data-baseweb="tab-panel"] {
        color: #1a1a1a !important;
    }
    
    /* Improve text area visibility */
    .stTextArea textarea {
        color: #1a1a1a !important;
        background-color: #ffffff !important;
        border: 1px solid #ddd !important;
    }
    
    /* Improve button text visibility */
    .stButton > button {
        color: white !important;
        font-weight: 500 !important;
    }
    
    /* Ensure expander text is visible */
    .streamlit-expanderHeader {
        color: #1a1a1a !important;
    }
    
    /* Force visibility for all nested elements */
    * {
        color: #1a1a1a !important;
    }
    
    /* Override for specific colored elements that should remain colored */
    .stButton > button, .metric-card, .metric-card *, .highlight-box, .highlight-box * {
        color: white !important;
    }
        font-weight: 600 !important;
    }
    
    /* Make sure all markdown content is visible */
    .element-container .markdown-text-container {
        color: #1a1a1a !important;
    }
</style>
""", unsafe_allow_html=True)

# Initialize session state
if 'chat_history' not in st.session_state:
    st.session_state.chat_history = []
if 'current_report' not in st.session_state:
    st.session_state.current_report = None
if 'uploaded_file' not in st.session_state:
    st.session_state.uploaded_file = None
if 'chat_session_id' not in st.session_state:
    import uuid
    st.session_state.chat_session_id = str(uuid.uuid4())[:8]

def display_header():
    """Display the main header with title and description"""
    st.markdown("""
    <div class="main-header">
        <h1>🏥 DocuMedic - Medical Report Analyzer</h1>
        <p>AI-Powered Medical Report Analysis and Chatbot Assistant</p>
    </div>
    """, unsafe_allow_html=True)

def upload_file() -> Optional[Dict[str, Any]]:
    """Handle file upload and processing"""
    
    # Beautiful upload header
    st.markdown("""
    <div style="
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 2rem;
        border-radius: 20px;
        text-align: center;
        margin-bottom: 2rem;
        color: white;
        box-shadow: 0 8px 32px rgba(102, 126, 234, 0.3);
    ">
        <h2 style="color: white; margin: 0; font-size: 2rem;">📄 Upload Medical Report</h2>
        <p style="color: rgba(255,255,255,0.9); margin: 0.5rem 0 0 0; font-size: 1.1rem;">
            Upload your medical report for AI-powered analysis and insights
        </p>
    </div>
    """, unsafe_allow_html=True)
    
    # Upload instructions
    st.markdown("""
    <div style="
        background: linear-gradient(135deg, #f8fbff 0%, #e3f2fd 100%);
        padding: 1.5rem;
        border-radius: 15px;
        border-left: 5px solid #2196f3;
        margin-bottom: 2rem;
    ">
        <h4 style="color: #1565c0; margin: 0 0 1rem 0;">📋 Instructions</h4>
        <ul style="color: #424242; margin: 0; padding-left: 1.5rem;">
            <li>Upload clear, high-quality medical reports</li>
            <li>Supported formats: PDF, PNG, JPG, JPEG</li>
            <li>Maximum file size: 200MB</li>
            <li>For best results, ensure text is clearly visible</li>
        </ul>
    </div>
    """, unsafe_allow_html=True)
    
    uploaded_file = st.file_uploader(
        "📁 Choose your medical report file",
        type=SUPPORTED_FORMATS,
        help="Drag and drop your file here or click 'Browse files' to select"
    )
    
    if uploaded_file is not None:
        # Beautiful success message
        st.markdown("""
        <div style="
            background: linear-gradient(135deg, #e8f5e8 0%, #c8e6c9 100%);
            padding: 1.5rem;
            border-radius: 15px;
            border-left: 5px solid #4caf50;
            margin: 1rem 0;
            text-align: center;
        ">
            <h4 style="color: #2e7d32; margin: 0 0 0.5rem 0;">✅ File Successfully Uploaded!</h4>
            <p style="color: #388e3c; margin: 0;">Your medical report is ready for analysis</p>
        </div>
        """, unsafe_allow_html=True)
        
        # Display file info in beautiful cards
        file_details = {
            "Filename": uploaded_file.name,
            "File size": f"{uploaded_file.size / 1024:.2f} KB",
            "File type": uploaded_file.type
        }
        
        col1, col2 = st.columns(2)
        with col1:
            st.markdown("""
            <div style="
                background: linear-gradient(135deg, #fff3e0 0%, #ffe0b2 100%);
                padding: 1.5rem;
                border-radius: 12px;
                border-left: 4px solid #ff9800;
            ">
                <h5 style="color: #e65100; margin: 0 0 1rem 0;">📋 File Information</h5>
            </div>
            """, unsafe_allow_html=True)
            for key, value in file_details.items():
                st.write(f"• {key}: {value}")
        
        with col2:
            if uploaded_file.type.startswith('image'):
                st.image(uploaded_file, caption="Uploaded Image", use_column_width=True)
        
        # Process button
        if st.button("🔍 Analyze Report", type="primary"):
            return process_uploaded_file(uploaded_file)
    
    return None

def process_uploaded_file(file) -> Optional[Dict[str, Any]]:
    """Process the uploaded file through the API"""
    with st.spinner("🔄 Analyzing medical report..."):
        try:
            # Show processing steps
            progress_bar = st.progress(0)
            status_text = st.empty()
            
            # Update progress
            status_text.text("📤 Uploading file...")
            progress_bar.progress(25)
            
            # Prepare file for upload
            files = {"file": (file.name, file.getvalue(), file.type)}
            
            status_text.text("🔍 Processing document...")
            progress_bar.progress(50)
            
            # Make API request
            response = requests.post(f"{API_BASE_URL}/upload/", files=files, timeout=60)
            
            status_text.text("📊 Analyzing content...")
            progress_bar.progress(75)
            
            if response.status_code == 200:
                result = response.json()
                st.session_state.current_report = result
                st.session_state.uploaded_file = file
                
                progress_bar.progress(100)
                status_text.text("✅ Analysis complete!")
                
                st.success("✅ Report analyzed successfully!")
                return result
            else:
                progress_bar.progress(100)
                status_text.text("❌ Analysis failed")
                
                st.error(f"❌ Error processing file: {response.status_code}")
                st.error(response.text)
                return None
                
        except requests.exceptions.RequestException as e:
            progress_bar.progress(100)
            status_text.text("❌ Connection error")
            
            st.error(f"❌ Connection error: {str(e)}")
            return None
        except Exception as e:
            progress_bar.progress(100)
            status_text.text("❌ Unexpected error")
            
            st.error(f"❌ Unexpected error: {str(e)}")
            return None

def display_report_summary(report_data: Dict[str, Any]):
    """Display the analyzed report summary with enhanced visualizations and clear diagnosis"""
    st.markdown("### 📊 Report Analysis Results")
    
    # Status indicator
    abnormalities = report_data.get("abnormalities", [])
    has_errors = any("error" in str(ab).lower() or "failed" in str(ab).lower() 
                    for ab in (abnormalities if isinstance(abnormalities, list) else [abnormalities]))
    
    if has_errors:
        st.markdown("""
        <div style="background: #fff5f5; border: 1px solid #fed7d7; border-radius: 8px; padding: 1rem; margin-bottom: 1rem;">
            <div style="display: flex; align-items: center; gap: 0.5rem;">
                <span class="status-indicator status-error"></span>
                <strong style="color: #c53030;">Analysis Completed with Issues</strong>
            </div>
            <p style="color: #c53030; margin: 0.5rem 0 0 0;">Some parts of the analysis encountered errors. Please review the abnormalities section below.</p>
        </div>
        """, unsafe_allow_html=True)
    else:
        st.markdown("""
        <div style="background: #f0fff4; border: 1px solid #9ae6b4; border-radius: 8px; padding: 1rem; margin-bottom: 1rem;">
            <div style="display: flex; align-items: center; gap: 0.5rem;">
                <span class="status-indicator status-success"></span>
                <strong style="color: #2f855a;">Analysis Completed Successfully</strong>
            </div>
            <p style="color: #2f855a; margin: 0.5rem 0 0 0;">Your medical report has been analyzed successfully. Review the results below.</p>
        </div>
        """, unsafe_allow_html=True)
    
    # Summary section with enhanced formatting
    with st.expander("📋 Report Summary", expanded=True):
        summary = report_data.get("summary", "No summary available")
        
        # Display summary in a well-formatted card
        st.markdown("""
        <div class="summary-content">
        """, unsafe_allow_html=True)
        
        if isinstance(summary, str) and summary != "No summary available":
            # Display the structured summary
            st.markdown(summary)
        else:
            st.warning("No detailed summary available for this report.")
        
        st.markdown("</div>", unsafe_allow_html=True)
    
    # Enhanced Abnormalities section with clear diagnosis
    abnormalities = report_data.get("abnormalities", [])
    if abnormalities:
        with st.expander("⚠️ Medical Findings & Diagnosis", expanded=True):
            st.markdown("#### 🔍 Analysis Results")
            
            if isinstance(abnormalities, list):
                for i, abnormality in enumerate(abnormalities, 1):
                    # Handle structured abnormality data
                    if isinstance(abnormality, dict):
                        # Determine card styling based on type and severity
                        if abnormality.get("type") == "Information":
                            card_class = "info"
                            icon = "ℹ️"
                            severity = "Info"
                        elif abnormality.get("severity") == "High":
                            card_class = "error"
                            icon = "🚨"
                            severity = "High Priority"
                        elif abnormality.get("severity") == "Medium":
                            card_class = "warning"
                            icon = "⚠️"
                            severity = "Medium Priority"
                        else:
                            card_class = "info"
                            icon = "ℹ️"
                            severity = "Low Priority"
                        
                        # Display structured abnormality
                        st.markdown(f"""
                        <div class="abnormality-card {card_class}">
                            <div style="display: flex; align-items: center; gap: 0.5rem; margin-bottom: 0.5rem;">
                                {icon} <strong>{abnormality.get('type', 'Finding')} {i}</strong> 
                                <span style="background: {'#dc3545' if card_class == 'error' else '#ffc107' if card_class == 'warning' else '#17a2b8'}; color: white; padding: 0.2rem 0.5rem; border-radius: 12px; font-size: 0.7rem;">{severity}</span>
                            </div>
                            <div style="margin-left: 1.5rem;">
                        """, unsafe_allow_html=True)
                        
                        # Display different types of findings
                        if abnormality.get("type") == "Test Result":
                            # Check if it's a vitamin/mineral deficiency
                            test_name = abnormality.get('test', 'Unknown')
                            is_vitamin_mineral = any(nutrient in test_name for nutrient in ['Vitamin', 'Iron', 'Ferritin', 'Magnesium', 'Zinc', 'Calcium', 'Selenium', 'Copper'])
                            
                            if is_vitamin_mineral:
                                st.markdown(f"""
                                **🔬 Test:** {abnormality.get('test', 'Unknown')}  
                                **📊 Value:** {abnormality.get('value', 'Unknown')}  
                                **📈 Status:** {abnormality.get('status', 'Unknown')}  
                                **📏 Normal Range:** {abnormality.get('normal_range', 'Unknown')}  
                                **⚠️ Deficiency Risk:** {abnormality.get('deficiency_risk', 'Unknown')}  
                                **🚨 Alert Level:** {abnormality.get('alert_level', 'Unknown')}  
                                **💡 Explanation:** {abnormality.get('explanation', 'No explanation available')}  
                                **🎯 Recommendation:** {abnormality.get('recommendation', 'Consult your doctor')}
                                """)
                            else:
                                st.markdown(f"""
                                **Test:** {abnormality.get('test', 'Unknown')}  
                                **Value:** {abnormality.get('value', 'Unknown')}  
                                **Status:** {abnormality.get('status', 'Unknown')}  
                                **Normal Range:** {abnormality.get('normal_range', 'Unknown')}  
                                **Explanation:** {abnormality.get('explanation', 'No explanation available')}  
                                **Recommendation:** {abnormality.get('recommendation', 'Consult your doctor')}
                                """)
                        elif abnormality.get("type") == "Medical Condition":
                            st.markdown(f"""
                            **Condition:** {abnormality.get('condition', 'Unknown')}  
                            **Explanation:** {abnormality.get('explanation', 'No explanation available')}  
                            **Recommendation:** {abnormality.get('recommendation', 'Follow doctor\'s advice')}
                            """)
                        elif abnormality.get("type") == "Information":
                            st.markdown(f"""
                            **Message:** {abnormality.get('message', 'No message')}  
                            **Recommendation:** {abnormality.get('recommendation', 'Continue monitoring')}
                            """)
                        else:
                            st.write(abnormality)
                        
                        st.markdown("</div></div>", unsafe_allow_html=True)
                    else:
                        # Handle simple string abnormalities
                        abnormality_str = str(abnormality)
                        if "error" in abnormality_str.lower() or "failed" in abnormality_str.lower():
                            card_class = "error"
                            icon = "❌"
                            severity = "Critical"
                        else:
                            card_class = "info"
                            icon = "ℹ️"
                            severity = "Information"
                        
                        st.markdown(f"""
                        <div class="abnormality-card {card_class}">
                            <div style="display: flex; align-items: center; gap: 0.5rem; margin-bottom: 0.5rem;">
                                {icon} <strong>Finding {i}</strong>
                                <span style="background: {'#dc3545' if card_class == 'error' else '#17a2b8'}; color: white; padding: 0.2rem 0.5rem; border-radius: 12px; font-size: 0.7rem;">{severity}</span>
                            </div>
                            <div style="margin-left: 1.5rem;">
                                {abnormality}
                            </div>
                        </div>
                        """, unsafe_allow_html=True)
            else:
                # Handle single abnormality or error message
                abnormality_str = str(abnormalities)
                if "error" in abnormality_str.lower() or "failed" in abnormality_str.lower():
                    card_class = "error"
                    icon = "❌"
                    severity = "Critical"
                else:
                    card_class = "info"
                    icon = "ℹ️"
                    severity = "Information"
                
                st.markdown(f"""
                <div class="abnormality-card {card_class}">
                    <div style="display: flex; align-items: center; gap: 0.5rem; margin-bottom: 0.5rem;">
                        {icon} <strong>Analysis Result</strong>
                        <span style="background: {'#dc3545' if card_class == 'error' else '#17a2b8'}; color: white; padding: 0.2rem 0.5rem; border-radius: 12px; font-size: 0.7rem;">{severity}</span>
                    </div>
                    <div style="margin-left: 1.5rem;">
                        {abnormalities}
                    </div>
                </div>
                """, unsafe_allow_html=True)
                
                # Add helpful information for errors
                if "error" in abnormality_str.lower() or "failed" in abnormality_str.lower():
                    st.info("💡 **Troubleshooting Tips:**\n- Check if the API service is running\n- Verify the uploaded file format\n- Try uploading a different file\n- Contact support if the issue persists")
                    
                    # Special handling for LLM analysis failures
                    if "LLM analysis failed" in abnormality_str or "Inference API failed" in abnormality_str:
                        st.warning("🤖 **AI Analysis Issue Detected**")
                        st.markdown("""
                        The AI analysis service encountered an issue. This could be due to:
                        
                        **Possible Causes:**
                        - High server load or temporary service interruption
                        - Complex document format that exceeded processing limits
                        - Network connectivity issues
                        
                        **Recommended Actions:**
                        - Wait a few minutes and try again
                        - Check your internet connection
                        - Try with a simpler document format
                        - Contact technical support if the issue persists
                        """)
                        
                        # Add retry button
                        if st.button("🔄 Retry Analysis", type="secondary"):
                            st.info("Please re-upload your document to retry the analysis.")
    
    # ---------- Enhanced Quality & Coverage Section ----------
    analysis_data = report_data.get("analysis_data") or {}
    test_results = analysis_data.get("test_results") if isinstance(analysis_data, dict) else {}

    # Classify tests for metrics
    critical_tests = []
    high_priority_tests = []
    moderate_tests = []
    normal_tests = []
    if isinstance(test_results, dict):
        for test, data in test_results.items():
            alert = str(data.get("alert_level", ""))
            status = str(data.get("status", ""))
            if "CRITICAL" in alert.upper():
                critical_tests.append(test)
            elif "HIGH" in alert.upper():
                high_priority_tests.append(test)
            elif "MODERATE" in alert.upper():
                moderate_tests.append(test)
            else:
                # treat explicitly Normal status as normal
                if status.lower() == "normal":
                    normal_tests.append(test)
                else:
                    normal_tests.append(test)

    total_tests = len(test_results) if test_results else 0
    abnormal_total = len(critical_tests) + len(high_priority_tests) + len(moderate_tests)
    # Weighted risk index (0-100)
    if total_tests > 0:
        weighted = 3*len(critical_tests) + 2*len(high_priority_tests) + 1*len(moderate_tests)
        max_weight = 3*total_tests
        risk_index = (weighted / max_weight) * 100
    else:
        risk_index = 0

    # Data completeness heuristic (simple proxy)
    word_count = report_data.get("word_count") if isinstance(report_data.get("word_count"), (int,float)) else None
    completeness = None
    if total_tests and word_count:
        # assume roughly 40 words per test in a detailed report; cap 100
        expected = total_tests * 40
        completeness = min(100, (word_count / expected) * 100)

    with st.expander("📊 Report Quality & Coverage", expanded=False):
        colA, colB, colC, colD, colE = st.columns(5)
        with colA:
            st.metric("Tests Parsed", total_tests)
        with colB:
            st.metric("Abnormal Tests", abnormal_total)
        with colC:
            st.metric("Critical", len(critical_tests))
        with colD:
            st.metric("Risk Index", f"{risk_index:.0f}%")
        with colE:
            if completeness is not None:
                st.metric("Data Coverage", f"{completeness:.0f}%")
            else:
                st.metric("Data Coverage", "—")

        # Secondary metrics row
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            if "processing_time" in report_data:
                processing_time = report_data["processing_time"]
                st.caption(f"⏱ Processing: {processing_time}")
        with col2:
            if "file_size" in report_data:
                file_size = report_data["file_size"]
                if isinstance(file_size, (int,float)):
                    st.caption(f"📦 Size: {file_size:.1f} KB")
        with col3:
            if word_count:
                st.caption(f"📝 Words: {int(word_count):,}")
        with col4:
            if "confidence" in report_data:
                confidence = report_data["confidence"]
                if isinstance(confidence, (int,float)):
                    st.caption(f"🎯 Confidence: {confidence:.0f}%")

        # Compact distribution bar
        if total_tests > 0:
            dist_html = f"""
            <div style='margin-top:0.5rem;'>
              <div style='font-size:0.8rem; margin-bottom:4px;'>Status Distribution</div>
              <div style='display:flex; height:14px; width:100%; border-radius:7px; overflow:hidden; background:#2a2d32;'>
                <div style='flex:{len(critical_tests)}; background:#dc3545;' title='Critical: {len(critical_tests)}'></div>
                <div style='flex:{len(high_priority_tests)}; background:#ff9800;' title='High: {len(high_priority_tests)}'></div>
                <div style='flex:{len(moderate_tests)}; background:#ffc107;' title='Moderate: {len(moderate_tests)}'></div>
                <div style='flex:{len(normal_tests)}; background:#28a745;' title='Normal: {len(normal_tests)}'></div>
              </div>
              <div style='display:flex; justify-content:space-between; font-size:0.6rem; margin-top:2px;'>
                <span>Critical</span><span>High</span><span>Moderate</span><span>Normal</span>
              </div>
            </div>
            """
            st.markdown(dist_html, unsafe_allow_html=True)

        # Show top abnormal tests table
        if abnormal_total:
            st.markdown("**Key Abnormal Tests**")
            rows = []
            for test in critical_tests + high_priority_tests + moderate_tests:
                data = test_results.get(test, {})
                rows.append({
                    "Test": test,
                    "Value": data.get("value"),
                    "Status": data.get("status"),
                    "Alert": data.get("alert_level")
                })
            if rows:
                try:
                    import pandas as pd
                    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
                except Exception:
                    # fallback simple text
                    for r in rows:
                        st.write(f"{r['Test']}: {r['Value']} ({r['Status']}) - {r['Alert']}")
        else:
            st.caption("All parsed tests within normal ranges or none detected.")
    
    # Add special section for vitamin and mineral deficiencies
    if abnormalities and isinstance(abnormalities, list):
        vitamin_deficiencies = [ab for ab in abnormalities if isinstance(ab, dict) and 
                              ab.get("type") == "Test Result" and 
                              any(nutrient in ab.get('test', '') for nutrient in ['Vitamin', 'Iron', 'Ferritin', 'Magnesium', 'Zinc', 'Calcium', 'Selenium', 'Copper'])]
        
        if vitamin_deficiencies:
            with st.expander("🥬 Vitamin & Mineral Analysis", expanded=True):
                st.markdown("#### 🔬 Nutrient Status Overview")
                
                # Group by severity
                critical_deficiencies = [d for d in vitamin_deficiencies if "🚨 CRITICAL ALERT" in str(d.get('alert_level', ''))]
                high_alert_deficiencies = [d for d in vitamin_deficiencies if "⚠️ HIGH ALERT" in str(d.get('alert_level', ''))]
                moderate_alert_deficiencies = [d for d in vitamin_deficiencies if "🔶 MODERATE ALERT" in str(d.get('alert_level', ''))]
                
                if critical_deficiencies:
                    st.markdown("🚨 **CRITICAL DEFICIENCIES - IMMEDIATE ACTION REQUIRED**")
                    for deficiency in critical_deficiencies:
                        st.markdown(f"""
                        <div style="border: 2px solid #f44336; border-radius: 8px; padding: 1rem; margin: 0.5rem 0; background: transparent;">
                            <strong style="color: #c62828;">{deficiency.get('test')}</strong><br>
                            <span style="color: #c62828;">{deficiency.get('alert_level')}</span><br>
                            <span style="color: #c62828;">{deficiency.get('recommendation')}</span>
                        </div>
                        """, unsafe_allow_html=True)
                
                if high_alert_deficiencies:
                    st.markdown("⚠️ **HIGH PRIORITY DEFICIENCIES**")
                    for deficiency in high_alert_deficiencies:
                        st.markdown(f"""
                        <div style="border: 2px solid #ff9800; border-radius: 8px; padding: 1rem; margin: 0.5rem 0; background: transparent;">
                            <strong style="color: #ef6c00;">{deficiency.get('test')}</strong><br>
                            <span style="color: #ef6c00;">{deficiency.get('alert_level')}</span><br>
                            <span style="color: #ef6c00;">{deficiency.get('recommendation')}</span>
                        </div>
                        """, unsafe_allow_html=True)
                
                if moderate_alert_deficiencies:
                    st.markdown("🔶 **MODERATE PRIORITY DEFICIENCIES**")
                    for deficiency in moderate_alert_deficiencies:
                        st.markdown(f"""
                        <div style="border: 2px solid #ffc107; border-radius: 8px; padding: 1rem; margin: 0.5rem 0; background: transparent;">
                            <strong style="color: #f57f17;">{deficiency.get('test')}</strong><br>
                            <span style="color: #f57f17;">{deficiency.get('alert_level')}</span><br>
                            <span style="color: #f57f17;">{deficiency.get('recommendation')}</span>
                        </div>
                        """, unsafe_allow_html=True)
                
                # Add general nutrition advice
                st.markdown("#### 🥗 General Nutrition Tips")
                st.markdown("""
                **For Vitamin Deficiencies:**
                - Eat a balanced diet with plenty of fruits and vegetables
                - Consider supplements under medical supervision
                - Get regular sunlight exposure for Vitamin D
                
                **For Mineral Deficiencies:**
                - Include lean meats, nuts, and seeds in your diet
                - Choose whole grains over refined grains
                - Consider mineral supplements with doctor's guidance
                
                **Important:** Always consult your healthcare provider before starting any supplements.
                """)
    
    # Add chart visualizations section
    with st.expander("📊 Health Analysis Charts", expanded=False):
        st.markdown("#### 📈 Comprehensive Health Insights")
        
        # Create meaningful health charts based on available data
        if "summary" in report_data and report_data["summary"] != "No summary available":
            summary_text = str(report_data["summary"])
            
            # Check if we have test results data
            if "analysis_data" in report_data and report_data["analysis_data"]:
                analysis_data = report_data["analysis_data"]
                
                # 1. Deficiency Overview Chart
                if "test_results" in analysis_data and analysis_data["test_results"]:
                    st.markdown("#### 🥬 Nutrient & Health Status Overview")
                    
                    # Create deficiency categories
                    critical_tests = []
                    high_priority_tests = []
                    moderate_tests = []
                    normal_tests = []
                    
                    for test, data in analysis_data["test_results"].items():
                        if "🚨 CRITICAL ALERT" in str(data.get("alert_level", "")):
                            critical_tests.append(test)
                        elif "⚠️ HIGH ALERT" in str(data.get("alert_level", "")):
                            high_priority_tests.append(test)
                        elif "🔶 MODERATE ALERT" in str(data.get("alert_level", "")):
                            moderate_tests.append(test)
                        else:
                            normal_tests.append(test)
                    
                    # Display deficiency summary
                    col1, col2, col3, col4 = st.columns(4)
                    with col1:
                        st.metric("🚨 Critical", len(critical_tests), delta="Immediate Action")
                    with col2:
                        st.metric("⚠️ High Priority", len(high_priority_tests), delta="Prompt Attention")
                    with col3:
                        st.metric("🔶 Moderate", len(moderate_tests), delta="Follow-up")
                    with col4:
                        st.metric("✅ Normal", len(normal_tests), delta="Good Health")
                    
                    # Pie chart for status distribution
                    status_counts = {
                        "Critical": len(critical_tests),
                        "High Priority": len(high_priority_tests),
                        "Moderate": len(moderate_tests),
                        "Normal": len(normal_tests)
                    }
                    fig_pie = px.pie(
                        names=list(status_counts.keys()),
                        values=list(status_counts.values()),
                        title="Health Status Distribution",
                        color_discrete_sequence=px.colors.qualitative.Set3
                    )
                    st.plotly_chart(fig_pie, use_container_width=True)
                    
                    # Bar chart for nutrient values
                    if 'test_results' in analysis_data:
                        nutrient_data = {}
                        for test, data in analysis_data["test_results"].items():
                            if any(nutrient in test for nutrient in ['Vitamin', 'Iron', 'Ferritin', 'Magnesium', 'Zinc', 'Calcium']):
                                try:
                                    value = float(data["value"].split()[0])
                                    nutrient_data[test] = value
                                except:
                                    continue
                        if nutrient_data:
                            fig_bar = px.bar(x=list(nutrient_data.keys()), y=list(nutrient_data.values()), title="Nutrient Test Values")
                            st.plotly_chart(fig_bar, use_container_width=True)
                    
                    # Health Analysis Guide
                    st.markdown("""
                    <div style='background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); padding: 20px; border-radius: 15px; margin: 20px 0; color: white;'>
                        <h3 style='margin: 0 0 15px 0; color: white;'>📊 How to Use Your Health Analysis</h3>
                        <div style='display: grid; grid-template-columns: 1fr 1fr; gap: 15px;'>
                            <div>
                                <h4 style='color: #ffeb3b; margin: 0 0 10px 0;'>🎯 Health Score</h4>
                                <p style='margin: 0; font-size: 0.9em;'>Your overall health score is calculated based on the percentage of normal vs abnormal test results in your medical report.</p>
                            </div>
                            <div>
                                <h4 style='color: #ffeb3b; margin: 0 0 10px 0;'>💬 Smart Chat</h4>
                                <p style='margin: 0; font-size: 0.9em;'>Ask specific questions like "What vitamins am I deficient in?" or "How can I improve my health?" for personalized advice.</p>
                            </div>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
                    
                    # Gauge chart for health score
                    try:
                        if "test_results" in analysis_data and analysis_data["test_results"]:
                            total_tests = len(analysis_data["test_results"])
                            abnormal_tests = len([t for t in analysis_data["test_results"].values() if t.get("status") != "Normal"])
                            health_score = max(0, 100 - (abnormal_tests / total_tests * 100)) if total_tests > 0 else 50
                        else:
                            # Fallback calculation based on available data
                            total_items = len(critical_tests) + len(high_priority_tests) + len(moderate_tests) + len(normal_tests)
                            if total_items > 0:
                                health_score = (len(normal_tests) / total_items) * 100
                                # Penalize critical and high priority issues
                                health_score -= (len(critical_tests) * 20)
                                health_score -= (len(high_priority_tests) * 10)
                                health_score -= (len(moderate_tests) * 5)
                                health_score = max(0, min(100, health_score))
                            else:
                                health_score = 75  # Default score when no data available
                    except Exception as e:
                        st.warning(f"Health score calculation issue: {str(e)}")
                        health_score = 50  # Safe fallback
                    if health_score >= 80:
                        health_color = "#28a745"
                        health_status = "Excellent"
                    elif health_score >= 60:
                        health_color = "#ffc107"
                        health_status = "Good"
                    elif health_score >= 40:
                        health_color = "#fd7e14"
                        health_status = "Fair"
                    else:
                        health_color = "#dc3545"
                        health_status = "Poor"
                    
                    fig_gauge = go.Figure(go.Indicator(
                        mode = "gauge+number+delta",
                        value = health_score,
                        title = {'text': f"Overall Health Score<br><span style='font-size:0.8em;color:gray'>Status: {health_status}</span>"},
                        delta = {'reference': 75, 'increasing': {'color': "#28a745"}, 'decreasing': {'color': "#dc3545"}},
                        gauge = {
                            'axis': {'range': [0, 100], 'tickwidth': 1, 'tickcolor': "darkblue"},
                            'bar': {'color': health_color},
                            'bgcolor': "white",
                            'borderwidth': 2,
                            'bordercolor': "gray",
                            'steps': [
                                {'range': [0, 40], 'color': '#ffcccb'},
                                {'range': [40, 60], 'color': '#ffe5b4'},
                                {'range': [60, 80], 'color': '#fff3cd'},
                                {'range': [80, 100], 'color': '#d4edda'}
                            ],
                            'threshold': {
                                'line': {'color': "red", 'width': 4},
                                'thickness': 0.75,
                                'value': 90
                            }
                        }
                    ))
                    fig_gauge.update_layout(
                        font = {'color': "darkblue", 'family': "Arial"},
                        height=400
                    )
                    st.plotly_chart(fig_gauge, use_container_width=True)
                    
                    # Add health score explanation
                    st.markdown(f"""
                    <div style='background: linear-gradient(135deg, {health_color}20, #ffffff); padding: 15px; border-radius: 10px; border-left: 4px solid {health_color}; margin: 10px 0;'>
                        <h4 style='color: {health_color}; margin: 0 0 10px 0;'>🏥 Health Score Interpretation</h4>
                        <p style='margin: 5px 0;'><strong>Your Score: {health_score:.1f}/100 ({health_status})</strong></p>
                        <ul style='margin: 10px 0; padding-left: 20px;'>
                            <li><strong>80-100:</strong> Excellent health - Most test results are normal</li>
                            <li><strong>60-79:</strong> Good health - Minor issues that need attention</li>
                            <li><strong>40-59:</strong> Fair health - Several abnormalities requiring care</li>
                            <li><strong>0-39:</strong> Poor health - Multiple critical issues need immediate attention</li>
                        </ul>
                    </div>
                    """, unsafe_allow_html=True)
                
                else:
                    st.info("📊 Upload a medical report with test results to see detailed health analysis charts.")
            else:
                st.info("📊 Upload a medical report to see comprehensive health analysis and deficiency charts.")
        else:
            st.info("📊 Upload a medical report to see detailed health analysis and deficiency charts.")
    
    # Dynamic Suggested Actions based on actual report findings
    if abnormalities and isinstance(abnormalities, list):
        with st.expander("🎯 Dynamic Action Plan", expanded=True):
            st.markdown("#### 📋 Personalized Action Summary")
            
            # Analyze findings to create dynamic recommendations
            critical_findings = [ab for ab in abnormalities if isinstance(ab, dict) and ab.get('severity') == 'Critical']
            high_findings = [ab for ab in abnormalities if isinstance(ab, dict) and ab.get('severity') == 'High']
            medium_findings = [ab for ab in abnormalities if isinstance(ab, dict) and ab.get('severity') == 'Medium']
            
            # Create executive summary
            st.markdown("#### 📊 Executive Summary")
            total_findings = len(abnormalities)
            st.markdown(f"""
            **Report Analysis Complete**  
            • Total Findings: {total_findings}  
            • Critical Issues: {len(critical_findings)}  
            • High Priority: {len(high_findings)}  
            • Moderate Issues: {len(medium_findings)}
            """)
            
            # Priority-based action plan
            st.markdown("#### 🚨 Immediate Actions (Next 24-48 hours)")
            if critical_findings:
                for finding in critical_findings:
                    if finding.get("type") == "Test Result":
                        st.markdown(f"""
                        <div style="border: 2px solid #f44336; border-radius: 8px; padding: 1rem; margin: 0.5rem 0; background: transparent;">
                            <strong>🚨 URGENT: {finding.get('test')}</strong><br>
                            <span>Status: {finding.get('status')}</span><br>
                            <span>Action: {finding.get('recommendation')}</span>
                        </div>
                        """, unsafe_allow_html=True)
            else:
                st.success("✅ No critical issues requiring immediate action.")
            
            st.markdown("#### ⚠️ High Priority Actions (Next 1-2 weeks)")
            if high_findings:
                for finding in high_findings:
                    if finding.get("type") == "Test Result":
                        st.markdown(f"""
                        <div style="border: 2px solid #ff9800; border-radius: 8px; padding: 1rem; margin: 0.5rem 0; background: transparent;">
                            <strong>⚠️ HIGH PRIORITY: {finding.get('test')}</strong><br>
                            <span>Status: {finding.get('status')}</span><br>
                            <span>Action: {finding.get('recommendation')}</span>
                        </div>
                        """, unsafe_allow_html=True)
            else:
                st.info("ℹ️ No high priority issues detected.")
            
            st.markdown("#### 🔶 Follow-up Actions (Next 1-3 months)")
            if medium_findings:
                for finding in medium_findings:
                    if finding.get("type") == "Test Result":
                        st.markdown(f"""
                        <div style="border: 2px solid #ffc107; border-radius: 8px; padding: 1rem; margin: 0.5rem 0; background: transparent;">
                            <strong>🔶 MODERATE: {finding.get('test')}</strong><br>
                            <span>Status: {finding.get('status')}</span><br>
                            <span>Action: {finding.get('recommendation')}</span>
                        </div>
                        """, unsafe_allow_html=True)
            else:
                st.info("ℹ️ No moderate priority issues detected.")
            
            # Overall health recommendations
            st.markdown("#### 💡 Overall Health Recommendations")
            
            # Generate dynamic recommendations based on findings
            recommendations = []
            
            if critical_findings:
                recommendations.append("🚨 **Immediate Medical Consultation Required**")
                recommendations.append("• Schedule emergency appointment with your primary care physician")
                recommendations.append("• Bring this report and any previous test results")
                recommendations.append("• Be prepared to discuss symptoms and concerns")
            
            if high_findings:
                recommendations.append("📋 **Prompt Medical Follow-up**")
                recommendations.append("• Schedule appointment within 1-2 weeks")
                recommendations.append("• Prepare questions about treatment options")
                recommendations.append("• Consider specialist consultation if recommended")
            
            if any("Vitamin" in str(ab.get('test', '')) for ab in abnormalities):
                recommendations.append("🥬 **Nutrition & Supplementation**")
                recommendations.append("• Consult nutritionist or dietitian")
                recommendations.append("• Review current diet and identify gaps")
                recommendations.append("• Consider supplements under medical supervision")
            
            if any("Iron" in str(ab.get('test', '')) or "Anemia" in str(ab.get('status', '')) for ab in abnormalities):
                recommendations.append("🩸 **Iron Management**")
                recommendations.append("• Increase iron-rich foods in diet")
                recommendations.append("• Consider iron supplements with doctor's guidance")
                recommendations.append("• Monitor for improvement in symptoms")
            
            if not recommendations:
                recommendations = [
                    "✅ **Maintain Current Health**",
                    "• Continue with regular check-ups",
                    "• Maintain healthy lifestyle habits",
                    "• Monitor any new symptoms"
                ]
            
            for rec in recommendations:
                st.markdown(rec)
            
            # Next steps summary
            st.markdown("#### 📅 Next Steps Timeline")
            st.markdown("""
            **This Week:**
            - Review all findings with healthcare provider
            - Begin any immediate treatments recommended
            
            **This Month:**
            - Follow up on high priority issues
            - Implement lifestyle changes if recommended
            
            **Next 3 Months:**
            - Schedule follow-up testing if needed
            - Monitor progress and symptom improvement
            """)
            
            # Add chat promotion call-to-action
            st.markdown("---")
            st.markdown("""
            <div style='background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); padding: 25px; border-radius: 15px; margin: 20px 0; text-align: center;'>
                <h3 style='color: white; margin: 0 0 15px 0;'>💬 Have Questions About Your Results?</h3>
                <p style='color: white; margin: 0 0 20px 0; font-size: 1.1em;'>Get personalized explanations about your medical report!</p>
                <div style='background: rgba(255,255,255,0.2); padding: 15px; border-radius: 10px; margin: 15px 0;'>
                    <p style='color: white; margin: 0; font-size: 0.95em;'>
                        ✨ Ask questions like: <strong>"What vitamins am I deficient in?"</strong> or <strong>"How can I improve my health?"</strong><br>
                        🎯 Get specific, personalized answers based on your actual test results<br>
                        🩺 Understand your health in simple, easy-to-follow language
                    </p>
                </div>
                <p style='color: #ffeb3b; margin: 0; font-size: 1.05em; font-weight: bold;'>👆 Switch to the "Medical Chat" tab above to start asking questions!</p>
            </div>
            """, unsafe_allow_html=True)

def chat_interface():
    """Enhanced chat interface with conversation history and patient-friendly responses"""
    st.markdown("### 💬 Patient-Friendly Medical Assistant")
    
    # Add helpful intro message
    if not st.session_state.chat_history:
        st.markdown("""
        <div style="background: #e8f4fd; border: 1px solid #bbdefb; border-left: 4px solid #2196f3; padding: 1.5rem; margin-bottom: 1rem; border-radius: 8px; color: #1a1a1a;">
            <strong style="color: #1565c0; font-size: 1.1rem;">👋 Hi! I'm here to help explain your medical report in simple terms.</strong><br><br>
            <span style="color: #2e2e2e;">I'll avoid medical jargon and explain everything clearly. Feel free to ask about specific test results, what they mean, or what you can do to improve your health.</span>
        </div>
        """, unsafe_allow_html=True)
    
    # Display session info with better styling
    st.markdown(f"""
    <div style="background: #f5f5f5; padding: 0.5rem 1rem; border-radius: 5px; margin-bottom: 1rem; border: 1px solid #e0e0e0;">
        <span style="color: #666; font-size: 0.9rem;">💬 Conversation ID: <code style="background: #eeeeee; padding: 2px 6px; border-radius: 3px; color: #333;">{st.session_state.chat_session_id}</code></span>
    </div>
    """, unsafe_allow_html=True)
    
    # Display chat history with improved formatting
    if st.session_state.chat_history:
        st.markdown("""
        <h4 style="color: #1a1a1a; margin-bottom: 1rem; font-weight: 600;">💬 Our Conversation:</h4>
        """, unsafe_allow_html=True)
        
        for i, message in enumerate(st.session_state.chat_history):
            if message["role"] == "user":
                st.markdown(f"""
                <div class="chat-message user-message">
                    <strong>You:</strong> {message["content"]}
                </div>
                """, unsafe_allow_html=True)
            else:
                # Add patient-friendly styling for AI responses
                st.markdown(f"""
                <div class="chat-message ai-message">
                    <strong>🩺 Your Medical Assistant:</strong> {message["content"]}
                </div>
                """, unsafe_allow_html=True)
    
    # Enhanced chat input with better prompts
    st.markdown("""
    <div style="
        background-color: #f8f9fa; 
        padding: 15px; 
        border-radius: 10px; 
        border-left: 4px solid #28a745;
        margin: 10px 0;
    ">
        <h4 style="color: #1a1a1a !important; margin: 0 0 10px 0;">Ask Your Question</h4>
        <p style="color: #495057 !important; margin: 0; font-size: 14px;">
            I'm here to help you understand your medical report in simple terms.
        </p>
    </div>
    """, unsafe_allow_html=True)
    
    user_question = st.text_area(
        "What would you like to know about your medical report?",
        placeholder="Examples:\n• What do my blood test results mean?\n• Should I be worried about anything?\n• How can I improve my health?\n• What does hemoglobin do in my body?",
        height=100,
        help="Ask any question about your medical report and I'll explain it in simple, easy-to-understand language."
    )
    
    # Action buttons
    col1, col2, col3 = st.columns([1, 1, 3])
    with col1:
        send_button = st.button("💬 Ask", type="primary")
    
    with col2:
        if st.button("🗑️ New Chat"):
            st.session_state.chat_history = []
            import uuid
            st.session_state.chat_session_id = str(uuid.uuid4())[:8]
            st.rerun()
    
    # Handle chat submission
    if send_button and user_question.strip():
        if not st.session_state.current_report:
            st.error("❌ I need to see your medical report first. Please upload it in the 'Upload & Analyze' tab, then come back here to chat!")
            return
        
        # Add user message to history
        st.session_state.chat_history.append({
            "role": "user",
            "content": user_question,
            "timestamp": datetime.now().isoformat()
        })
        
        # Get AI response with conversation history
        with st.spinner("🤖 I'm reading your report and thinking about your question..."):
            try:
                # Send request with session ID for conversation history
                payload = {
                    "question": user_question,
                    "session_id": st.session_state.chat_session_id
                }
                
                response = requests.post(
                    f"{API_BASE_URL}/chat/chat/?plain=1",
                    json=payload,
                    timeout=60
                )

                if response.status_code == 200:
                    content_type = response.headers.get("Content-Type", "")
                    if "text/plain" in content_type:
                        ai_response = response.text.strip() or "I'm sorry, I couldn't generate a response. Please try rephrasing your question."
                    else:
                        try:
                            response_data = response.json()
                            ai_response = response_data.get("response", "I'm sorry, I couldn't generate a response. Please try rephrasing your question.")
                            # Update session ID if provided by backend
                            if "session_id" in response_data:
                                st.session_state.chat_session_id = response_data["session_id"]
                        except Exception:
                            ai_response = response.text.strip() or "I'm sorry, I couldn't generate a response. Please try rephrasing your question."
                    
                    # Add friendly response to history
                    st.session_state.chat_history.append({
                        "role": "assistant",
                        "content": ai_response,
                        "timestamp": datetime.now().isoformat()
                    })
                else:
                    # Patient-friendly error message
                    error_msg = "I'm having trouble right now. Please try again in a moment, or rephrase your question. If this continues, you can always discuss your results directly with your doctor."
                    st.session_state.chat_history.append({
                        "role": "assistant",
                        "content": error_msg,
                        "timestamp": datetime.now().isoformat()
                    })
                
                st.rerun()
                
            except requests.exceptions.RequestException as e:
                # Patient-friendly connection error
                error_msg = "I'm having trouble connecting right now. Please check your internet connection and try again. In the meantime, you can always bring your questions to your next doctor's appointment."
                st.session_state.chat_history.append({
                    "role": "assistant",
                    "content": error_msg,
                    "timestamp": datetime.now().isoformat()
                })
                st.rerun()
    
    # Add helpful tips
    if st.session_state.chat_history:
        st.markdown("---")
        with st.expander("💡 Tips for Better Conversations", expanded=False):
            st.markdown("""
            **Get Better Answers:**
            - Ask specific questions about individual test results
            - Use simple language - I'll explain medical terms
            - Ask follow-up questions if something isn't clear
            
            **Example Questions:**
            - "What does it mean that my cholesterol is high?"
            - "Should I change my diet based on these results?"
            - "Are any of my results concerning?"
            - "What can I do to improve my iron levels?"
            
            **Remember:** I provide educational information to help you understand your results. Always discuss important health decisions with your doctor.
            """)
    
    # Quick question buttons for common queries
    if st.session_state.current_report and not st.session_state.chat_history:
        st.markdown("#### 🚀 Quick Start Questions")
        st.markdown("*Click any question below to see how the AI can help you understand your report:*")
        
        # Row 1: Basic understanding
        col1, col2, col3 = st.columns(3)
        quick_questions_row1 = [
            "What do my main results mean?",
            "Are there any concerning findings?",
            "How can I improve my health?"
        ]
        
        for i, (col, question) in enumerate(zip([col1, col2, col3], quick_questions_row1)):
            with col:
                if st.button(question, key=f"quick_q_basic_{i}", use_container_width=True):
                    st.session_state.chat_history.append({
                        "role": "user", 
                        "content": question,
                        "timestamp": datetime.now().isoformat()
                    })
                    st.rerun()
        
        # Row 2: Specific health concerns
        col4, col5, col6 = st.columns(3)
        quick_questions_row2 = [
            "What vitamins am I deficient in?",
            "How long will I need to take tablets?",
            "What deficiencies are there, list me"
        ]
        
        for i, (col, question) in enumerate(zip([col4, col5, col6], quick_questions_row2)):
            with col:
                if st.button(question, key=f"quick_q_specific_{i}", use_container_width=True):
                    st.session_state.chat_history.append({
                        "role": "user", 
                        "content": question,
                        "timestamp": datetime.now().isoformat()
                    })
                    st.rerun()

def sidebar_info():
    """Display information in the sidebar"""
    st.sidebar.markdown("## ℹ️ About DocuMedic")
    st.sidebar.markdown("""
    **DocuMedic** is an AI-powered medical report analyzer that helps healthcare professionals and patients understand medical reports more effectively.
    
    ### Features:
    - 📄 **PDF & Image Processing**: Upload medical reports in PDF or image formats
    - 🤖 **AI Analysis**: Automatic summarization and abnormality detection
    - 💬 **Medical Chatbot**: Ask questions about your reports
    - 🔒 **Secure**: Your data is processed securely
    
    ### Supported Formats:
    - PDF documents
    - PNG images
    - JPG/JPEG images
    """)
    
    st.sidebar.markdown("---")
    
    # API Status
    st.sidebar.markdown("### 🔌 API Status")
    try:
        response = requests.get(f"{API_BASE_URL}/docs", timeout=5)
        if response.status_code == 200:
            st.sidebar.success("✅ API Connected")
        else:
            st.sidebar.warning("⚠️ API Response Error")
    except:
        st.sidebar.error("❌ API Not Connected")
    
    st.sidebar.markdown("---")
    
    # Current session info
    if st.session_state.current_report:
        st.sidebar.markdown("### 📋 Current Report")
        st.sidebar.success("✅ Report Loaded")
        st.sidebar.info(f"Chat messages: {len(st.session_state.chat_history)}")
    else:
        st.sidebar.markdown("### 📋 Current Report")
        st.sidebar.warning("⚠️ No Report Loaded")

def main():
    """Main application function"""
    display_header()
    
    # Sidebar
    sidebar_info()
    
    # Main content area
    tab1, tab2, tab3 = st.tabs(["📄 Upload & Analyze", "📊 Report Results", "💬 Medical Chat"])
    
    with tab1:
        st.markdown("### Step 1: Upload Your Medical Report")
        
        # Add explanation of the new analysis system
        with st.expander("ℹ️ How the New Analysis Works", expanded=False):
            st.markdown("""
            **🎯 What's New in DocuMedic:**
            
            **🔍 Smart Analysis:** Instead of just showing raw text, DocuMedic now:
            - **Extracts key information** like patient details, test results, and medications
            - **Identifies medical conditions** and explains them in simple terms
            - **Highlights abnormal test results** with clear explanations
            - **Provides actionable recommendations** for next steps
            
            **📋 What You'll See:**
            - **Clear patient summary** with age, gender, visit date
            - **Medical findings** in simple language
            - **Test results** with normal ranges and status
            - **Medication list** if any are mentioned
            - **Priority-based findings** (High/Medium/Low priority)
            
            **💡 For Non-Doctors:**
            - All medical terms are explained in simple language
            - Abnormal results are clearly marked and explained
            - Recommendations tell you what to do next
            - No more confusing medical jargon!
            """)
        
        result = upload_file()
        
        if result and not st.session_state.current_report:
            st.session_state.current_report = result
    
    with tab2:
        if st.session_state.current_report:
            display_report_summary(st.session_state.current_report)
        else:
            st.info("📋 Please upload a medical report in the 'Upload & Analyze' tab to view results.")
    
    with tab3:
        if st.session_state.current_report:
            chat_interface()
        else:
            st.info("💬 Please upload a medical report first to start chatting with the AI assistant.")
    
    # Footer
    st.markdown("---")
    st.markdown("""
    <div style="text-align: center; color: #666; padding: 1rem;">
        <p>🏥 DocuMedic - Medical Report Analyzer | Powered by AI</p>
        <p><small>For medical professionals and patients</small></p>
    </div>
    """, unsafe_allow_html=True)

if __name__ == "__main__":
    main()
