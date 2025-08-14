#!/usr/bin/env python3
"""
API Test Script for DocuMedic
Tests the FastAPI backend endpoints
"""

import requests
import json
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8080")

def test_api_connection():
    """Test basic API connectivity"""
    print("🔌 Testing API connection...")
    try:
        response = requests.get(f"{API_BASE_URL}/docs", timeout=5)
        if response.status_code == 200:
            print("✅ API is running and accessible")
            return True
        else:
            print(f"❌ API returned status code: {response.status_code}")
            return False
    except requests.exceptions.RequestException as e:
        print(f"❌ Cannot connect to API: {e}")
        return False

def test_chat_endpoint():
    """Test the chat endpoint"""
    print("\n💬 Testing chat endpoint...")
    try:
        # Test with a simple question
        test_question = "What is this test about?"
        response = requests.post(
            f"{API_BASE_URL}/chat/chat/",
            data={"question": test_question},
            timeout=10
        )
        
        if response.status_code == 200:
            result = response.json()
            print("✅ Chat endpoint is working")
            print(f"Response: {result.get('response', 'No response')[:100]}...")
            return True
        else:
            print(f"❌ Chat endpoint failed: {response.status_code}")
            print(f"Error: {response.text}")
            return False
            
    except requests.exceptions.RequestException as e:
        print(f"❌ Chat endpoint error: {e}")
        return False

def test_upload_endpoint():
    """Test the upload endpoint with a dummy file"""
    print("\n📄 Testing upload endpoint...")
    try:
        # Create a dummy text file
        dummy_content = "This is a test medical report for API testing."
        files = {
            "file": ("test_report.txt", dummy_content, "text/plain")
        }
        
        response = requests.post(
            f"{API_BASE_URL}/upload/",
            files=files,
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            print("✅ Upload endpoint is working")
            if "summary" in result:
                print(f"Summary generated: {result['summary'][:100]}...")
            return True
        else:
            print(f"❌ Upload endpoint failed: {response.status_code}")
            print(f"Error: {response.text}")
            return False
            
    except requests.exceptions.RequestException as e:
        print(f"❌ Upload endpoint error: {e}")
        return False

def main():
    """Run all API tests"""
    print("🏥 DocuMedic API Test Suite")
    print("=" * 40)
    
    # Test API connection
    if not test_api_connection():
        print("\n❌ API is not accessible. Please ensure the backend is running.")
        return
    
    # Test endpoints
    chat_working = test_chat_endpoint()
    upload_working = test_upload_endpoint()
    
    # Summary
    print("\n" + "=" * 40)
    print("📊 Test Results Summary:")
    print(f"API Connection: ✅ Working")
    print(f"Chat Endpoint: {'✅ Working' if chat_working else '❌ Failed'}")
    print(f"Upload Endpoint: {'✅ Working' if upload_working else '❌ Failed'}")
    
    if chat_working and upload_working:
        print("\n🎉 All tests passed! The API is ready for use.")
    else:
        print("\n⚠️  Some tests failed. Please check the backend configuration.")

if __name__ == "__main__":
    main()
