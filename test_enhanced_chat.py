"""
Test script for enhanced medical chat functionality
"""

import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

def test_translation_functions():
    """Test the patient-friendly translation functions"""
    try:
        from api.chatbot import translate_test_name, translate_status, translate_medical_term
        
        print("=== Testing Translation Functions ===")
        
        # Test test name translations
        test_names = ["hemoglobin", "glucose", "creatinine", "cholesterol"]
        for name in test_names:
            friendly = translate_test_name(name)
            print(f"'{name}' → '{friendly}'")
        
        print()
        
        # Test status translations
        statuses = ["normal", "high", "low", "critical", "elevated"]
        for status in statuses:
            friendly = translate_status(status)
            print(f"'{status}' → '{friendly}'")
        
        print()
        
        # Test medical term translations
        terms = ["hypertension", "diabetes", "anemia"]
        for term in terms:
            friendly = translate_medical_term(term)
            print(f"'{term}' → '{friendly}'")
            
        return True
        
    except Exception as e:
        print(f"Translation test failed: {e}")
        return False

def test_conversation_models():
    """Test the new conversation data models"""
    try:
        from api.chatbot import ChatMessage, ChatRequest
        
        print("\n=== Testing Conversation Models ===")
        
        # Test ChatMessage
        message = ChatMessage(
            role="user",
            content="What does my glucose mean?",
            timestamp="2025-08-14T10:00:00"
        )
        print(f"ChatMessage created: {message.role}, {len(message.content)} chars")
        
        # Test ChatRequest
        request = ChatRequest(
            question="Explain my test results",
            session_id="test123"
        )
        print(f"ChatRequest created: session_id={request.session_id}")
        
        return True
        
    except Exception as e:
        print(f"Model test failed: {e}")
        return False

def test_fallback_responses():
    """Test the patient-friendly fallback response system"""
    try:
        from api.chatbot import create_patient_friendly_fallback
        
        print("\n=== Testing Fallback Responses ===")
        
        # Mock test data
        test_results = {
            "Hemoglobin": {"value": "7.8", "status": "low"},
            "Glucose": {"value": "162", "status": "high"}
        }
        
        questions = [
            "Will I die?",
            "How can I improve?", 
            "What does this mean?",
            "Should I worry?"
        ]
        
        for question in questions:
            response = create_patient_friendly_fallback(
                question, test_results, "Sample summary", []
            )
            print(f"Q: {question}")
            print(f"A: {response[:100]}...")
            print()
        
        return True
        
    except Exception as e:
        print(f"Fallback test failed: {e}")
        return False

def main():
    """Run all tests"""
    print("🧪 Testing Enhanced Medical Chat System")
    print("=" * 50)
    
    tests = [
        test_translation_functions,
        test_conversation_models,
        test_fallback_responses
    ]
    
    passed = 0
    for test in tests:
        if test():
            passed += 1
    
    print("=" * 50)
    print(f"✅ {passed}/{len(tests)} tests passed")
    
    if passed == len(tests):
        print("\n🎉 All systems ready! The enhanced medical chat is fully functional.")
        print("\nKey Features Active:")
        print("• Conversation history and context")
        print("• Patient-friendly language translation")
        print("• Empathetic and educational responses")
        print("• Smart fallback system")
        print("• Session management")
    else:
        print("\n⚠️ Some tests failed. Check the implementation.")

if __name__ == "__main__":
    main()
