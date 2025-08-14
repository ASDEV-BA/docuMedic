from fastapi import APIRouter, Form, Body, Query, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel
from typing import Optional, Dict, List
from api.report_processor import get_latest_report
import textwrap
from api.hf_client import generate_text as hf_generate, HuggingFaceInferenceError
from dotenv import load_dotenv
import os
import json
from datetime import datetime

# Load environment variables
load_dotenv()

router = APIRouter()

# OpenAI removed; using BioMistral only

# In-memory conversation storage (in production, use Redis/database)
conversation_store = {}

class ChatMessage(BaseModel):
    role: str  # "user" or "assistant"
    content: str
    timestamp: str

class ChatRequest(BaseModel):
    question: str
    session_id: Optional[str] = None

def get_conversation_history(session_id: str) -> List[ChatMessage]:
    """Retrieve conversation history for a session"""
    return conversation_store.get(session_id, [])

def add_to_conversation(session_id: str, role: str, content: str):
    """Add a message to conversation history"""
    if session_id not in conversation_store:
        conversation_store[session_id] = []
    
    message = ChatMessage(
        role=role,
        content=content,
        timestamp=datetime.now().isoformat()
    )
    conversation_store[session_id].append(message)
    
    # Keep only last 10 messages to prevent token overflow
    if len(conversation_store[session_id]) > 10:
        conversation_store[session_id] = conversation_store[session_id][-10:]

def format_conversation_context(history: List[ChatMessage]) -> str:
    """Format conversation history for the model"""
    if not history:
        return ""
    
    context_lines = ["Previous conversation:"]
    for msg in history[-6:]:  # Use last 6 messages for context
        role = "Patient" if msg.role == "user" else "Assistant"
        context_lines.append(f"{role}: {msg.content[:200]}")  # Limit length
    
    return "\n".join(context_lines) + "\n\n"

def create_patient_friendly_prompt(user_question: str, report_context: str, conversation_context: str) -> str:
    """Create a prompt that encourages patient-friendly responses"""
    
    system_instructions = """You are a compassionate medical assistant helping patients understand their health reports. Your responses should be:

🎯 COMMUNICATION STYLE:
- Use simple, everyday language that anyone can understand
- Avoid medical jargon unless absolutely necessary (then explain it)
- Be reassuring but honest about health concerns
- Structure information clearly with short sentences
- Use analogies or comparisons when helpful

📝 RESPONSE FORMAT:
- Write in a single, flowing paragraph (no bullet points unless asked)
- Start with a direct answer to their question
- Explain medical terms in parentheses: "creatinine (a waste product your kidneys filter)"
- Give practical next steps they can understand
- End with encouragement and advice to consult their doctor

🏥 MEDICAL APPROACH:
- Focus on what the patient can control (diet, lifestyle, follow-up)
- Explain WHY something is important, not just WHAT it is
- Translate numbers into meaningful context: "slightly elevated" vs "very high"
- Acknowledge their concerns and validate their feelings
- Emphasize the importance of working with their healthcare team

❌ AVOID:
- Complex medical terminology without explanation
- Alarming language that causes unnecessary worry
- Giving specific medical advice or diagnoses
- Lists or bullet points (use flowing text)
- Being dismissive of patient concerns"""

    prompt = f"""{system_instructions}

{conversation_context}Report Summary:
{report_context}

Patient Question: {user_question}

Please provide a caring, easy-to-understand response that directly addresses their question:"""

    return prompt

def build_fallback_answer(summary: str, test_results: dict, abnormalities, user_question: str) -> str:
    """Create a deterministic, intent‑aware paragraph answer without LLM.

    We classify the question to tailor the fallback so different questions yield distinct outputs
    instead of always dumping the same summary. Keeps it concise and focused.
    """
    q = (user_question or "").lower().strip()

    def classify(question: str):
        intents = set()
        if any(k in question for k in ["die", "death", "danger", "life expectancy", "survive", "serious"]):
            intents.add("prognosis")
        if any(k in question for k in ["improve", "increase", "decrease", "lower", "reduce", "diet", "food", "lifestyle", "exercise"]):
            intents.add("improvement")
        if any(k in question for k in ["what", "meaning", "mean", "explain", "interpret"]):
            intents.add("explanation")
        if any(k in question for k in ["risk", "problem", "issue", "concern"]):
            intents.add("risk")
        if any(k in question for k in ["medicine", "medication", "drug", "tablet", "dose"]):
            intents.add("medication")
        if not intents:
            intents.add("general")
        return intents

    intents = classify(q)

    # Collect abnormal tests
    abnormal_tests = []
    anemia_severe = False
    kidney_flag = False
    diabetes_flag = False
    hypertension_flag = False
    if isinstance(test_results, dict):
        for name, data in test_results.items():
            status = str(data.get("status", ""))
            val = data.get("value")
            alert = str(data.get("alert_level", ""))
            if status and status.lower() not in ("normal", "within range"):
                abnormal_tests.append((name, val, status))
            lname = name.lower()
            # Simple risk heuristics
            try:
                if lname.startswith("hemoglobin") and isinstance(val, (int, float)) and val < 8:
                    anemia_severe = True
                if lname.startswith("creatinine") and isinstance(val, (int, float)) and val >= 1.5:
                    kidney_flag = True
                if ("glucose" in lname or "blood glucose" in lname) and isinstance(val, (int, float)) and val >= 126:
                    diabetes_flag = True
            except Exception:
                pass
    # Hypertension check (could be parsed differently; fall back to abnormalities list)
    for a in (abnormalities or []):
        if isinstance(a, dict):
            t = (a.get('test') or a.get('condition') or '').lower()
            if 'pressure' in t or 'hypertension' in t:
                hypertension_flag = True

    # Core message pieces per intent
    parts = []

    if 'prognosis' in intents:
        risk_factors = []
        if anemia_severe:
            risk_factors.append("severe anemia (very low hemoglobin)")
        if diabetes_flag:
            risk_factors.append("elevated glucose (diabetes risk)")
        if hypertension_flag:
            risk_factors.append("high blood pressure")
        if kidney_flag:
            risk_factors.append("possible reduced kidney function (creatinine)")
        if risk_factors:
            parts.append("Current concerns include " + ", ".join(risk_factors) + ".")
        else:
            parts.append("No immediately life‑threatening findings are obvious in the parsed data.")
        parts.append("These findings signal areas needing medical management, not an immediate prediction of death. Prompt treatment (medical review, adherence to medications, nutrition, hydration, rest) greatly improves outcomes.")
        if anemia_severe:
            parts.append("Severe anemia can cause fatigue, breathlessness, dizziness; urgent medical guidance (and possible supplementation or transfusion evaluation) is advisable.")

    if 'risk' in intents and 'prognosis' not in intents:
        if abnormal_tests:
            highlight = ", ".join(f"{n}:{v}" for n,v,_ in abnormal_tests[:5])
            parts.append(f"Key out‑of‑range markers: {highlight}.")
        else:
            parts.append("No major abnormal markers detected in available parsed data.")
        parts.append("Addressing these reduces longer‑term cardiovascular, metabolic, and renal risk.")

    if 'improvement' in intents:
        focus = [n for n,_,_ in abnormal_tests][:5]
        if focus:
            parts.append("Priority areas to improve: " + ", ".join(focus) + ".")
        parts.append("General measures: balanced diet rich in iron & protein (for low hemoglobin), controlled carbohydrate intake (for glucose), limit sodium (for blood pressure), adequate hydration, regular moderate activity, follow prescribed medications, scheduled follow‑ups.")

    if 'explanation' in intents and abnormal_tests:
        exp_bits = []
        for n,v,s in abnormal_tests[:4]:
            exp_bits.append(f"{n} is {s.lower()} (value {v})")
        parts.append("Interpretation: " + "; ".join(exp_bits) + ".")

    if 'medication' in intents:
        parts.append("Continue prescribed medications as directed; any adjustments must be physician‑guided—do not stop or change doses abruptly.")

    if 'general' in intents and not parts:
        # Provide concise snapshot rather than full summary
        if abnormal_tests:
            snap = ", ".join(f"{n}:{v}" for n,v,_ in abnormal_tests[:4])
            parts.append(f"Snapshot of notable values: {snap}.")
        else:
            parts.append("All parsed values appear within normal limits.")

    # Add safety disclaimer once
    parts.append("This is an educational summary, not a diagnosis; seek prompt medical evaluation for symptoms like chest pain, severe breathlessness, or fainting.")

    answer = " ".join(" ".join(parts).split())
    return answer[:1200]

def rule_based_enrichment(user_question: str, test_results: dict, summary: str) -> str:
    """Generate a targeted snippet based on the user's question using available data.

    This is lightweight NLP: keyword/category detection to tailor the reply so different
    questions yield different focused information even without LLM.
    """
    if not user_question or not isinstance(test_results, dict):
        return ""
    q = user_question.lower()
    # Map some canonical test name variants to actual keys in test_results
    normalized_map = {}
    for name in test_results.keys():
        lower = name.lower()
        normalized_map[lower] = name
        # Add simplified versions (remove spaces, hyphens)
        normalized_map[lower.replace(" ", "").replace("-", "")] = name

    def find_tests_from_question(tokens):
        hits = []
        for token in tokens:
            if token in normalized_map:
                hits.append(normalized_map[token])
        return list(dict.fromkeys(hits))  # unique preserving order

    tokens = [t.strip("?.,:;()") for t in q.split() if t.strip()]
    exact_hits = find_tests_from_question(tokens)

    # Heuristic categories
    deficiency_markers = ["vit", "iron", "b12", "ferritin", "hemoglobin", "hb", "vitamin"]
    range_markers = ["range", "normal", "reference"]
    improve_markers = ["improve", "increase", "decrease", "lower", "reduce", "diet", "food"]
    meaning_markers = ["what", "meaning", "explain", "significance"]

    parts = []
    # Specific test values if asked
    if exact_hits:
        details = []
        for test_name in exact_hits[:5]:
            data = test_results.get(test_name, {})
            val = data.get("value")
            status = data.get("status")
            normal_range = data.get("normal_range") or data.get("range")
            piece = f"{test_name}: value {val} (status {status})"
            if normal_range:
                piece += f", expected {normal_range}"
            details.append(piece)
        if details:
            parts.append("Key values you asked about -> " + "; ".join(details) + ".")

    # Category-based augmentation
    if any(m in q for m in deficiency_markers):
        flagged = [n for n,d in test_results.items() if str(d.get("status", "")).lower() in ("low", "deficient")][:5]
        if flagged:
            parts.append("Potential deficiencies flagged: " + ", ".join(flagged) + ".")
    if any(m in q for m in range_markers) and exact_hits:
        rparts = []
        for test_name in exact_hits[:4]:
            rng = test_results.get(test_name, {}).get("normal_range")
            if rng:
                rparts.append(f"{test_name}: {rng}")
        if rparts:
            parts.append("Reference ranges -> " + "; ".join(rparts) + ".")
    if any(m in q for m in improve_markers):
        # Suggest lifestyle generically but tailored by which tests abnormal
        abnormal = [n for n,d in test_results.items() if str(d.get("status", "")).lower() not in ("normal","within range")]
        if abnormal:
            parts.append("Focus on improving: " + ", ".join(abnormal[:5]) + ". Maintain balanced diet, adequate hydration, sleep, and follow clinician guidance.")
    if any(m in q for m in meaning_markers) and exact_hits:
        parts.append("Meaning: These tests help evaluate physiological status; out-of-range values can indicate functional imbalance requiring professional correlation.")

    snippet = " ".join(parts)
    return snippet

@router.post("/chat/")
async def chat_with_ai(
    request: Request,
    # Accept question from multiple sources (form, JSON body, or query)
    question_form: Optional[str] = Form(None),
    chat_body: Optional[ChatRequest] = Body(None),
    question: Optional[str] = None,
    session_id: Optional[str] = Query(None, description="Session ID for conversation history"),
    plain: bool = Query(False, description="Return plain text response instead of JSON when true"),
) -> Dict[str, str]:
    """Enhanced chat endpoint with conversation history and patient-friendly responses.

    Features:
    - Maintains conversation history per session
    - Uses patient-friendly language and explanations
    - Passes conversation context to the model
    - Avoids medical jargon unless necessary

    Accepts the "question" via:
      - form data (question_form)
      - JSON body {"question": "...", "session_id": "..."}
      - query parameter ?question=...&session_id=...
    """
    # Extract user question from multiple sources
    user_question = None
    extracted_session_id = session_id

    if chat_body:
        user_question = chat_body.question
        extracted_session_id = chat_body.session_id or extracted_session_id
    elif question_form:
        user_question = question_form
    elif question:
        user_question = question

    # Fallback: attempt to parse raw JSON manually
    if not user_question:
        try:
            raw = await request.json()
            if isinstance(raw, dict):
                user_question = raw.get("question") or raw.get("q")
                extracted_session_id = raw.get("session_id") or extracted_session_id
        except Exception:
            pass

    if not user_question:
        err = "Please ask me a question about your medical report. I'm here to help explain your results in simple terms."
        if plain:
            return PlainTextResponse(err)
        return {"response": err, "error": err}

    # Generate session ID if not provided
    if not extracted_session_id:
        import uuid
        extracted_session_id = str(uuid.uuid4())[:8]

    # Get conversation history
    conversation_history = get_conversation_history(extracted_session_id)

    # Add user question to conversation history
    add_to_conversation(extracted_session_id, "user", user_question)

    report = get_latest_report()
    if not report:
        err = "I don't see any medical report to discuss. Please upload your report first, and then I'll be happy to explain it in simple terms."
        # Add error to conversation history
        add_to_conversation(extracted_session_id, "assistant", err)
        if plain:
            return PlainTextResponse(err)
        return {"response": err, "session_id": extracted_session_id}

    summary = report.get("summary", "")
    abnormalities = report.get("abnormalities", [])
    analysis_data = report.get("analysis_data") or {}

    # Build rich context for the model
    test_results = analysis_data.get("test_results", {})
    meds = analysis_data.get("medications", []) if isinstance(analysis_data, dict) else []

    # Create structured overview in patient-friendly terms
    structured_overview = []
    if test_results:
        structured_overview.append("Your Test Results:")
        for name, data in list(test_results.items())[:15]:  # Limit for token management
            val = data.get("value")
            status = data.get("status")
            normal_range = data.get("normal_range", "")
            
            # Translate medical terms to patient-friendly language
            friendly_name = translate_test_name(name)
            friendly_status = translate_status(status)
            
            result_line = f"- {friendly_name}: {val}"
            if friendly_status != "Normal":
                result_line += f" ({friendly_status})"
            if normal_range:
                result_line += f" [Normal range: {normal_range}]"
            structured_overview.append(result_line)

    if meds:
        structured_overview.append("Current Medications:")
        for m in meds[:10]:  # Limit medications listed
            structured_overview.append(f"- {m}")

    if abnormalities:
        structured_overview.append("Key Findings:")
        abnormality_count = 0
        for a in abnormalities:
            if abnormality_count >= 10:  # Limit findings
                break
            if isinstance(a, dict):
                condition = a.get('test') or a.get('condition') or a.get('type') or 'Finding'
                status = a.get('status') or a.get('severity') or ''
                friendly_condition = translate_medical_term(condition)
                structured_overview.append(f"- {friendly_condition}: {status}")
                abnormality_count += 1

    overview_block = "\n".join(structured_overview)
    
    # Format conversation context
    conversation_context = format_conversation_context(conversation_history[:-1])  # Exclude current question

    # Create patient-friendly prompt
    prompt = create_patient_friendly_prompt(user_question, f"{summary}\n\n{overview_block}", conversation_context)

    # Try to get AI response
    hf_token_missing = not os.getenv("HF_API_TOKEN")
    
    if not hf_token_missing:
        try:
            print(f"DEBUG: Sending prompt to HF API for question: {user_question[:50]}...")
            response_text = hf_generate(prompt, max_new_tokens=400, temperature=0.3)
            print(f"DEBUG: HF API response length: {len(response_text) if response_text else 0}")
            
            cleaned_response = clean_and_friendlify_response(response_text.strip()) if response_text else ""
            print(f"DEBUG: Cleaned response length: {len(cleaned_response) if cleaned_response else 0}")
            
            # If AI response is too short or generic, use enhanced fallback
            if not cleaned_response or len(cleaned_response) < 50 or "I'm here to help" in cleaned_response:
                print("DEBUG: AI response insufficient, using enhanced fallback")
                cleaned_response = create_patient_friendly_fallback(user_question, test_results, summary, abnormalities)
            
            # Add response to conversation history
            add_to_conversation(extracted_session_id, "assistant", cleaned_response)
            
            if plain:
                return PlainTextResponse(cleaned_response)
            return {"response": cleaned_response, "session_id": extracted_session_id}
            
        except Exception as e:
            print(f"DEBUG: HF API error: {str(e)}")
            # Enhanced fallback with conversation awareness
            fallback_response = create_patient_friendly_fallback(user_question, test_results, summary, abnormalities)
            add_to_conversation(extracted_session_id, "assistant", fallback_response)
            
            if plain:
                return PlainTextResponse(fallback_response)
            return {"response": fallback_response, "session_id": extracted_session_id, "note": "Using simplified explanation (AI temporarily unavailable)"}
    else:
        print("DEBUG: HF API token missing, using fallback")
        # Token missing - use patient-friendly fallback
        fallback_response = create_patient_friendly_fallback(user_question, test_results, summary, abnormalities)
        add_to_conversation(extracted_session_id, "assistant", fallback_response)
        
        if plain:
            return PlainTextResponse(fallback_response)
        return {"response": fallback_response, "session_id": extracted_session_id, "note": "Using simplified explanation"}

def translate_test_name(test_name: str) -> str:
    """Convert medical test names to patient-friendly terms"""
    translations = {
        "hemoglobin": "Hemoglobin (oxygen-carrying protein in blood)",
        "hgb": "Hemoglobin (oxygen-carrying protein in blood)",
        "glucose": "Blood sugar",
        "creatinine": "Creatinine (kidney function marker)",
        "bun": "Blood urea nitrogen (kidney function)",
        "cholesterol": "Cholesterol (blood fat)",
        "triglycerides": "Triglycerides (blood fat)",
        "wbc": "White blood cells (infection fighters)",
        "rbc": "Red blood cells (oxygen carriers)",
        "platelet": "Platelets (blood clotting cells)",
        "sodium": "Sodium (salt level)",
        "potassium": "Potassium (important mineral)",
        "ferritin": "Iron storage protein",
    }
    
    test_lower = test_name.lower()
    for key, friendly_name in translations.items():
        if key in test_lower:
            return friendly_name
    return test_name  # Return original if no translation found

def translate_status(status: str) -> str:
    """Convert medical status terms to patient-friendly language"""
    if not status:
        return "Normal"
    
    status_lower = status.lower()
    if any(word in status_lower for word in ["normal", "within range", "ok"]):
        return "Normal"
    elif any(word in status_lower for word in ["high", "elevated", "increased"]):
        return "Higher than normal"
    elif any(word in status_lower for word in ["low", "decreased", "deficient"]):
        return "Lower than normal"
    elif any(word in status_lower for word in ["critical", "severe"]):
        return "Needs immediate attention"
    else:
        return status

def translate_medical_term(term: str) -> str:
    """Convert medical terminology to patient-friendly language"""
    translations = {
        "hypertension": "High blood pressure",
        "diabetes": "Diabetes (high blood sugar condition)",
        "anemia": "Anemia (low red blood cells)",
        "hyperlipidemia": "High cholesterol",
        "tachycardia": "Fast heart rate",
        "bradycardia": "Slow heart rate",
        "nephropathy": "Kidney problems",
        "neuropathy": "Nerve problems",
        "retinopathy": "Eye problems",
    }
    
    term_lower = term.lower()
    for medical_term, friendly_term in translations.items():
        if medical_term in term_lower:
            return friendly_term
    return term

def clean_and_friendlify_response(response: str) -> str:
    """Clean and ensure response is patient-friendly"""
    if not response:
        return ""
    
    # Remove any remaining technical jargon or improve explanations
    cleaned = response.replace("mg/dL", "mg/dL (milligrams per deciliter)")
    cleaned = cleaned.replace("mmol/L", "mmol/L (millimoles per liter)")
    
    # Ensure proper sentence structure
    sentences = cleaned.split('. ')
    if sentences:
        # Capitalize first letter of response
        sentences[0] = sentences[0][0].upper() + sentences[0][1:] if len(sentences[0]) > 0 else sentences[0]
        cleaned = '. '.join(sentences)
    
    return cleaned.strip()

def create_patient_friendly_fallback(user_question: str, test_results: dict, summary: str, abnormalities) -> str:
    """Create a patient-friendly fallback response with much more variety"""
    q = (user_question or "").lower().strip()
    
    # More specific question classification with better prioritization
    if any(word in q for word in ["die", "death", "dangerous", "serious", "life", "fatal", "survive"]):
        return create_prognosis_response(test_results, abnormalities)
    elif any(word in q for word in ["deficiency", "deficient", "lacking", "missing"]) or \
         (any(word in q for word in ["vitamin", "vitamins"]) and any(word in q for word in ["list", "what", "which", "deficient", "lacking", "missing", "low"])):
        return create_deficiency_response(test_results, q)
    elif any(word in q for word in ["improve", "better", "fix", "treat", "help", "cure", "heal"]):
        return create_improvement_response(test_results, abnormalities)
    elif any(word in q for word in ["mean", "explain", "what is", "understand", "interpret", "definition"]):
        return create_explanation_response(test_results, summary, q)
    elif any(word in q for word in ["worry", "concerned", "problem", "issue", "bad", "wrong"]):
        return create_reassurance_response(test_results, abnormalities)
    elif any(word in q for word in ["medicine", "medication", "drug", "tablet", "pill", "dose"]):
        return create_medication_response(test_results, q)
    elif any(word in q for word in ["diet", "food", "eat", "nutrition"]):
        return create_nutrition_response(test_results, q)
    elif any(word in q for word in ["exercise", "activity", "workout", "fitness"]):
        return create_exercise_response(test_results)
    elif any(word in q for word in ["doctor", "physician", "specialist", "appointment"]):
        return create_doctor_advice_response(test_results, abnormalities)
    elif any(word in q for word in ["how long", "when", "time", "duration"]):
        return create_timeline_response(test_results, q)
    else:
        return create_specific_general_response(test_results, summary, q)

def create_explanation_response(test_results: dict, summary: str, question: str) -> str:
    """Create a detailed explanation based on the specific question"""
    # Look for specific test names in the question
    specific_tests = []
    if isinstance(test_results, dict):
        for test_name, data in test_results.items():
            if any(word in question for word in test_name.lower().split()):
                specific_tests.append((test_name, data))
    
    if specific_tests:
        # Explain the specific test mentioned
        test_name, data = specific_tests[0]
        friendly_name = translate_test_name(test_name)
        value = data.get("value", "")
        status = translate_status(data.get("status", ""))
        normal_range = data.get("normal_range", "")
        
        explanation = f"Your {friendly_name} level is {value}. "
        if status != "Normal":
            explanation += f"This is {status.lower()}. "
        if normal_range:
            explanation += f"The normal range is typically {normal_range}. "
            
        # Add specific explanations based on test type
        if "hemoglobin" in test_name.lower():
            explanation += "Hemoglobin carries oxygen throughout your body. If it's low, you might feel tired or weak. If it's high, it could indicate dehydration or other conditions."
        elif "glucose" in test_name.lower():
            explanation += "This measures your blood sugar levels. High levels might suggest diabetes risk, while very low levels can cause dizziness or weakness."
        elif "cholesterol" in test_name.lower():
            explanation += "Cholesterol is a fat-like substance in your blood. High levels can increase heart disease risk, but it's manageable with diet and exercise."
        elif "creatinine" in test_name.lower():
            explanation += "This shows how well your kidneys are filtering waste from your blood. Higher levels might indicate kidney function concerns."
        
        return explanation
    else:
        # General explanation based on overall results
        if isinstance(test_results, dict) and test_results:
            normal_count = sum(1 for data in test_results.values() 
                             if str(data.get("status", "")).lower() in ("normal", "within range", "ok"))
            total_tests = len(test_results)
            
            return f"Looking at your test results, {normal_count} out of {total_tests} tests are within normal ranges. This gives us a good picture of your overall health. The tests that are outside normal ranges need attention, but most health issues are manageable with proper care. Each test tells us something different about how your body is functioning."
        else:
            return "Your medical report contains important information about your health status. Each test result helps your doctor understand how different parts of your body are working. If you have questions about specific values, I'd be happy to explain what they mean in simple terms."

def create_medication_response(test_results: dict, question: str) -> str:
    """Create medication-related response"""
    if "how long" in question:
        return "The duration of medication depends on your specific condition and how you respond to treatment. Some medications are taken for a few weeks, others might be long-term. Your doctor will monitor your progress through follow-up tests and adjust your treatment plan accordingly. Never stop taking prescribed medications without discussing it with your healthcare provider first."
    elif "side effect" in question:
        return "All medications can have side effects, but most people tolerate them well. Common side effects are usually mild and temporary. If you experience any concerning symptoms after starting a new medication, contact your doctor. They can adjust the dose or switch to a different medication if needed."
    else:
        return "Based on your test results, your doctor may prescribe medications to address any abnormal findings. It's important to take medications exactly as prescribed, at the same time each day if possible. If you have concerns about any medications, discuss them with your pharmacist or doctor rather than stopping them on your own."

def create_nutrition_response(test_results: dict, question: str) -> str:
    """Create nutrition-focused response"""
    recommendations = []
    if isinstance(test_results, dict):
        for name, data in test_results.items():
            status = str(data.get("status", "")).lower()
            if "low" in status or "deficient" in status:
                if "iron" in name.lower() or "hemoglobin" in name.lower():
                    recommendations.append("iron-rich foods like lean red meat, spinach, lentils, and fortified cereals")
                elif "glucose" in name.lower() and "low" in status:
                    recommendations.append("complex carbohydrates like whole grains, fruits, and vegetables for steady blood sugar")
                elif "protein" in name.lower():
                    recommendations.append("protein sources like fish, chicken, beans, and nuts")
            elif "high" in status:
                if "glucose" in name.lower():
                    recommendations.append("limiting refined sugars and focusing on low-glycemic foods")
                elif "cholesterol" in name.lower():
                    recommendations.append("heart-healthy foods like oats, fatty fish, and nuts while limiting saturated fats")
    
    if recommendations:
        return f"Based on your test results, consider including {' and '.join(recommendations[:3])} in your diet. A balanced diet with plenty of fruits, vegetables, whole grains, and lean proteins is always beneficial. Stay hydrated by drinking plenty of water throughout the day."
    else:
        return "Your test results suggest maintaining a balanced, nutritious diet. Focus on whole foods: plenty of vegetables, fruits, lean proteins, whole grains, and healthy fats. Limit processed foods, excessive sugar, and alcohol. Eating regular, balanced meals helps maintain stable energy levels and supports overall health."

def create_exercise_response(test_results: dict) -> str:
    """Create exercise-related response"""
    return "Regular physical activity is beneficial for almost everyone and can help improve many of the markers in your test results. Start with activities you enjoy - walking, swimming, cycling, or dancing. Aim for at least 30 minutes of moderate activity most days of the week. If you have any heart, joint, or other health conditions, check with your doctor about what types of exercise are best for you. Even small increases in activity can make a meaningful difference in your health."

def create_timeline_response(test_results: dict, question: str) -> str:
    """Create timeline-related response"""
    if "tablet" in question or "medicine" in question:
        return "Medication timelines vary greatly depending on the condition being treated. Some medications work within hours or days, while others may take weeks or months to show full benefits. Your doctor will likely schedule follow-up appointments to monitor your progress and may adjust treatment based on how you respond. Always complete the full course of treatment as prescribed."
    else:
        return "Recovery and improvement timelines depend on many factors including the specific condition, your overall health, how well you follow treatment recommendations, and individual factors like age and lifestyle. Many health improvements can be seen within weeks to months with consistent treatment and healthy lifestyle choices. Your doctor can give you a more specific timeline based on your individual situation."

def create_deficiency_response(test_results: dict, question: str = "") -> str:
    """Create detailed deficiency-specific response with vitamin analysis"""
    
    # Check if they're asking specifically for a list
    asking_for_list = any(word in question.lower() for word in ["list", "what", "which", "tell me"])
    
    # Analyze test results for deficiencies
    vitamin_deficiencies = []
    mineral_deficiencies = []
    other_deficiencies = []
    
    if isinstance(test_results, dict):
        for name, data in test_results.items():
            status = str(data.get("status", "")).lower()
            value = data.get("value", "")
            name_lower = name.lower()
            
            if "low" in status or "deficient" in status or "below" in status:
                # Vitamin deficiencies
                if "vitamin d" in name_lower or "25-hydroxy" in name_lower:
                    vitamin_deficiencies.append(f"Vitamin D (current: {value}) - important for bone health and immune function")
                elif "vitamin b12" in name_lower or "cobalamin" in name_lower:
                    vitamin_deficiencies.append(f"Vitamin B12 (current: {value}) - essential for nerve function and red blood cell formation")
                elif "folate" in name_lower or "folic acid" in name_lower:
                    vitamin_deficiencies.append(f"Folate/Vitamin B9 (current: {value}) - important for DNA synthesis and red blood cell formation")
                elif "vitamin b6" in name_lower or "pyridoxine" in name_lower:
                    vitamin_deficiencies.append(f"Vitamin B6 (current: {value}) - needed for protein metabolism and brain function")
                elif "thiamine" in name_lower or "vitamin b1" in name_lower:
                    vitamin_deficiencies.append(f"Vitamin B1/Thiamine (current: {value}) - essential for energy metabolism")
                elif "riboflavin" in name_lower or "vitamin b2" in name_lower:
                    vitamin_deficiencies.append(f"Vitamin B2/Riboflavin (current: {value}) - important for energy production")
                elif "niacin" in name_lower or "vitamin b3" in name_lower:
                    vitamin_deficiencies.append(f"Vitamin B3/Niacin (current: {value}) - supports digestive and nervous systems")
                elif "vitamin c" in name_lower or "ascorbic" in name_lower:
                    vitamin_deficiencies.append(f"Vitamin C (current: {value}) - antioxidant that supports immune system and collagen production")
                elif "vitamin a" in name_lower or "retinol" in name_lower:
                    vitamin_deficiencies.append(f"Vitamin A (current: {value}) - important for vision and immune function")
                elif "vitamin e" in name_lower or "tocopherol" in name_lower:
                    vitamin_deficiencies.append(f"Vitamin E (current: {value}) - antioxidant that protects cells")
                elif "vitamin k" in name_lower:
                    vitamin_deficiencies.append(f"Vitamin K (current: {value}) - essential for blood clotting and bone health")
                
                # Mineral deficiencies
                elif "iron" in name_lower or "ferritin" in name_lower:
                    mineral_deficiencies.append(f"Iron (current: {value}) - essential for oxygen transport and energy")
                elif "zinc" in name_lower:
                    mineral_deficiencies.append(f"Zinc (current: {value}) - important for immune function and wound healing")
                elif "magnesium" in name_lower:
                    mineral_deficiencies.append(f"Magnesium (current: {value}) - needed for muscle and nerve function")
                elif "calcium" in name_lower:
                    mineral_deficiencies.append(f"Calcium (current: {value}) - essential for bone and teeth health")
                elif "potassium" in name_lower:
                    mineral_deficiencies.append(f"Potassium (current: {value}) - important for heart and muscle function")
                elif "selenium" in name_lower:
                    mineral_deficiencies.append(f"Selenium (current: {value}) - antioxidant that supports thyroid function")
                
                # Other important nutrients
                elif "hemoglobin" in name_lower:
                    other_deficiencies.append(f"Hemoglobin (current: {value}) - may indicate iron deficiency anemia")
                elif "albumin" in name_lower:
                    other_deficiencies.append(f"Albumin (current: {value}) - may indicate protein deficiency")
                elif "total protein" in name_lower:
                    other_deficiencies.append(f"Protein levels (current: {value}) - important for muscle maintenance and healing")
    
    # Build comprehensive response
    if asking_for_list:
        response_parts = []
        
        if vitamin_deficiencies:
            response_parts.append(f"**Vitamin Deficiencies Found:** {'; '.join(vitamin_deficiencies)}")
        
        if mineral_deficiencies:
            response_parts.append(f"**Mineral Deficiencies Found:** {'; '.join(mineral_deficiencies)}")
        
        if other_deficiencies:
            response_parts.append(f"**Other Nutritional Concerns:** {'; '.join(other_deficiencies)}")
        
        if not response_parts:
            return "Good news! I don't see any clear vitamin or mineral deficiencies in your current test results. Your nutrient levels appear to be within acceptable ranges. However, not all vitamins are typically tested in routine blood work. If you're concerned about specific vitamins (like Vitamin D, B12, or others), you can ask your doctor about additional testing."
        
        response = " ".join(response_parts)
        response += " These deficiencies can usually be addressed through dietary changes, supplements, or treating underlying conditions that affect nutrient absorption. Your doctor can recommend the best approach for your specific situation."
        return response
    
    else:
        # General deficiency response
        all_deficiencies = vitamin_deficiencies + mineral_deficiencies + other_deficiencies
        
        if all_deficiencies:
            main_concerns = all_deficiencies[:3]  # Limit to top 3
            return f"Based on your test results, you appear to have deficiencies in: {'; '.join(main_concerns)}. These nutrient deficiencies can often be improved through targeted dietary changes, high-quality supplements, or addressing underlying health conditions that affect nutrient absorption. Your doctor can help create a specific plan to address these deficiencies, which typically involves both dietary modifications and possibly supplements for a few months until levels normalize."
        else:
            return "I don't see clear signs of vitamin or mineral deficiencies in your current test results. However, routine blood tests don't always check for every vitamin and mineral. If you're experiencing symptoms like fatigue, frequent infections, or other concerns, your doctor can order more comprehensive nutrient testing to check levels of Vitamin D, B12, folate, and other important vitamins and minerals."

def create_specific_general_response(test_results: dict, summary: str, question: str) -> str:
    """Create a more specific general response based on the question content"""
    # Analyze the question for specific health concerns
    if "health" in question and "overall" in question:
        return analyze_overall_health(test_results)
    elif any(word in question for word in ["normal", "ok", "fine", "good"]):
        return assess_normal_status(test_results)
    elif "what" in question and "do" in question:
        return create_action_plan(test_results)
    else:
        return create_personalized_summary(test_results, summary)

def create_prognosis_response(test_results: dict, abnormalities) -> str:
    """Create a reassuring response about prognosis"""
    concerns = []
    if isinstance(test_results, dict):
        for name, data in test_results.items():
            status = str(data.get("status", "")).lower()
            if status not in ("normal", "within range", "ok"):
                friendly_name = translate_test_name(name)
                concerns.append(friendly_name)
    
    if concerns:
        concern_list = ", ".join(concerns[:3])
        return f"I understand you're worried about your health. Looking at your results, there are some areas that need attention like {concern_list}. While these findings are important to address, they are manageable with proper medical care. Many people live healthy lives while managing similar conditions. The key is working closely with your doctor to create a treatment plan. Please don't let worry overwhelm you - focus on the positive steps you can take to improve your health."
    else:
        return "Based on your test results, I don't see any immediately concerning findings. Your results appear to be mostly within normal ranges. Remember, medical reports can sometimes look confusing, but having regular check-ups and following your doctor's advice are the best ways to maintain good health. If you have specific concerns, it's always best to discuss them directly with your healthcare provider."

def create_doctor_advice_response(test_results: dict, abnormalities) -> str:
    """Create advice about seeing a doctor"""
    urgent_findings = []
    if isinstance(test_results, dict):
        for name, data in test_results.items():
            status = str(data.get("status", "")).lower()
            if any(word in status for word in ["critical", "severe", "very high", "very low"]):
                urgent_findings.append(translate_test_name(name))
    
    if urgent_findings:
        return f"Based on your results showing {', '.join(urgent_findings[:2])}, I recommend contacting your doctor soon to discuss these findings. They may want to see you sooner than your next regular appointment. Don't panic, but these values should be addressed promptly to ensure the best care for your health."
    else:
        return "Your results should be reviewed with your doctor during your next appointment. They can provide personalized advice based on your complete medical history and current findings. If you have any symptoms that concern you, don't hesitate to call your doctor's office. They're the best resource for medical advice tailored to your specific situation."

def analyze_overall_health(test_results: dict) -> str:
    """Analyze overall health status"""
    if not isinstance(test_results, dict) or not test_results:
        return "To assess your overall health, I'd need to see your test results. Once you upload your medical report, I can give you a better picture of your health status."
    
    normal_count = sum(1 for data in test_results.values() 
                      if str(data.get("status", "")).lower() in ("normal", "within range", "ok"))
    total_tests = len(test_results)
    percentage = int((normal_count / total_tests) * 100) if total_tests > 0 else 0
    
    if percentage >= 80:
        return f"Your overall health picture looks quite good! {normal_count} out of {total_tests} tests ({percentage}%) are within normal ranges. The few areas that need attention can likely be managed with lifestyle changes or simple treatments. Keep up the good work with your health habits!"
    elif percentage >= 60:
        return f"Your health status is mixed, with {normal_count} out of {total_tests} tests ({percentage}%) in normal ranges. There are several areas that would benefit from attention, but with proper medical care and lifestyle adjustments, these can often be improved significantly."
    else:
        return f"Your test results show that {total_tests - normal_count} out of {total_tests} tests need attention. While this might seem concerning, many health issues are very treatable when caught early. Working closely with your healthcare team will be important for getting these values back to healthy ranges."

def assess_normal_status(test_results: dict) -> str:
    """Assess what's normal vs abnormal"""
    if not isinstance(test_results, dict) or not test_results:
        return "I'd need to see your test results to tell you what's normal and what isn't."
    
    normal_tests = []
    abnormal_tests = []
    
    for name, data in test_results.items():
        status = str(data.get("status", "")).lower()
        friendly_name = translate_test_name(name)
        if status in ("normal", "within range", "ok"):
            normal_tests.append(friendly_name)
        else:
            abnormal_tests.append(f"{friendly_name} ({translate_status(status)})")
    
    response = ""
    if normal_tests:
        response += f"The good news: {', '.join(normal_tests[:4])} are all normal. "
    if abnormal_tests:
        response += f"Areas needing attention: {', '.join(abnormal_tests[:4])}. "
    
    if not abnormal_tests:
        response += "Overall, your results look good!"
    else:
        response += "These findings are common and usually manageable with proper care."
    
    return response

def create_action_plan(test_results: dict) -> str:
    """Create an action plan based on results"""
    actions = []
    
    if isinstance(test_results, dict):
        for name, data in test_results.items():
            status = str(data.get("status", "")).lower()
            if status not in ("normal", "within range", "ok"):
                if "hemoglobin" in name.lower() or "iron" in name.lower():
                    actions.append("Consider iron-rich foods and discuss iron supplements with your doctor")
                elif "glucose" in name.lower() and "high" in status:
                    actions.append("Focus on blood sugar management through diet and exercise")
                elif "cholesterol" in name.lower() and "high" in status:
                    actions.append("Adopt heart-healthy eating habits and increase physical activity")
                elif "blood pressure" in name.lower():
                    actions.append("Monitor blood pressure regularly and reduce sodium intake")
    
    if actions:
        action_list = ". ".join(actions[:3])
        return f"Based on your results, here's what you can do: {action_list}. Most importantly, schedule a follow-up with your doctor to discuss these findings and create a personalized treatment plan."
    else:
        return "Your results look good overall! Continue with healthy lifestyle habits: balanced nutrition, regular exercise, adequate sleep, stress management, and routine medical check-ups. Prevention is always the best medicine."

def create_personalized_summary(test_results: dict, summary: str) -> str:
    """Create a personalized summary"""
    if not isinstance(test_results, dict) or not test_results:
        return "I'd be happy to explain your medical report once you upload it. Each person's results are unique, and I can provide personalized insights based on your specific test values."
    
    key_findings = []
    for name, data in list(test_results.items())[:5]:  # Limit to first 5 tests
        value = data.get("value", "")
        status = data.get("status", "")
        friendly_name = translate_test_name(name)
        
        if status and status.lower() not in ("normal", "within range", "ok"):
            key_findings.append(f"Your {friendly_name} is {value} ({translate_status(status)})")
        else:
            key_findings.append(f"Your {friendly_name} is {value} (normal)")
    
    findings_text = ". ".join(key_findings)
    return f"Here's your personalized summary: {findings_text}. This gives you a snapshot of your current health status. Each of these values tells us something important about how your body is functioning right now."

def create_improvement_response(test_results: dict, abnormalities) -> str:
    """Create practical improvement advice"""
    focus_areas = []
    if isinstance(test_results, dict):
        for name, data in test_results.items():
            status = str(data.get("status", "")).lower()
            if "low" in status or "deficient" in status:
                if "hemoglobin" in name.lower() or "iron" in name.lower():
                    focus_areas.append("iron levels (eat iron-rich foods like spinach, lean meat)")
                elif "glucose" in name.lower():
                    focus_areas.append("blood sugar (balanced diet, regular exercise)")
                elif "cholesterol" in name.lower():
                    focus_areas.append("cholesterol (heart-healthy diet, exercise)")
    
    if focus_areas:
        improvements = " and ".join(focus_areas[:3])
        return f"There are several positive steps you can take to improve your health. Based on your results, focus on {improvements}. Additionally, make sure you're getting enough sleep, staying hydrated, and taking any prescribed medications as directed. Small, consistent changes often make the biggest difference over time. Your doctor can provide specific guidance tailored to your situation, so be sure to discuss these areas during your next visit."
    else:
        return "The good news is that your test results don't show major areas needing immediate improvement. To maintain good health, continue with a balanced diet rich in fruits and vegetables, regular physical activity appropriate for your fitness level, adequate sleep, and staying hydrated. Regular check-ups with your healthcare provider are also important for preventing future health issues."

def create_explanation_response(test_results: dict, summary: str) -> str:
    """Create a simple explanation of results"""
    if isinstance(test_results, dict) and test_results:
        key_tests = list(test_results.keys())[:3]
        explanations = []
        for test in key_tests:
            data = test_results[test]
            friendly_name = translate_test_name(test)
            value = data.get("value", "")
            status = translate_status(data.get("status", ""))
            explanations.append(f"{friendly_name} is {value} which is {status}")
        
        explanation_text = ". ".join(explanations)
        return f"Let me explain your key results in simple terms. {explanation_text}. These tests help your doctor understand how different parts of your body are working. If any values are outside the normal range, it doesn't necessarily mean something is seriously wrong - it just means that area needs attention or monitoring. Your doctor is the best person to interpret these results in the context of your overall health."
    else:
        return "Your medical report contains information about various tests that check how well your body is functioning. Each test measures something specific, like how well your kidneys are working or what your blood sugar levels are. Think of it like a report card for your body's different systems. Your healthcare provider can explain what each result means for your specific situation and health goals."

def create_reassurance_response(test_results: dict, abnormalities) -> str:
    """Create a reassuring but honest response"""
    return "It's completely natural to feel concerned when looking at medical results - many people feel the same way. What's important to remember is that having some values outside the normal range doesn't mean you're in immediate danger. Many conditions can be managed very effectively with proper care. Your doctor has seen these types of results many times and knows how to help you. Focus on the fact that you're being proactive about your health by getting tested and seeking to understand your results. That's already a positive step toward better health."

def create_general_response(test_results: dict, summary: str) -> str:
    """Create a general helpful response"""
    return "I'm here to help you understand your medical report in simple terms. Your test results give valuable information about your health, and it's great that you're taking an active interest in understanding them. Each test tells us something different about how your body is working. If you have specific questions about any particular test or result, feel free to ask, and I'll do my best to explain it clearly. Remember, your healthcare provider is always the best source for medical advice and treatment decisions."

    report = get_latest_report()
    if not report:
        err = "No medical report found. Upload a report first so I can base answers on real data."
        if plain:
            return PlainTextResponse(err)
        return {"response": err, "error": err}

    summary = report.get("summary", "")
    abnormalities = report.get("abnormalities", [])
    analysis_data = report.get("analysis_data") or {}

    # Build rich context
    test_results = analysis_data.get("test_results", {})
    meds = analysis_data.get("medications", []) if isinstance(analysis_data, dict) else []

    structured_overview = []
    if test_results:
        structured_overview.append("Key Test Results (name=value/status):")
        for name, data in list(test_results.items())[:25]:  # cap to avoid token bloat
            val = data.get("value")
            status = data.get("status")
            structured_overview.append(f"- {name}: {val} ({status})")
    if meds:
        structured_overview.append("Medications:")
        for m in meds:
            structured_overview.append(f"- {m}")
    if abnormalities:
        structured_overview.append("Abnormalities / Findings:")
        if isinstance(abnormalities, list):
            for a in abnormalities[:20]:
                if isinstance(a, dict):
                    t = a.get('test') or a.get('condition') or a.get('type') or 'Finding'
                    status = a.get('status') or a.get('severity') or ''
                    structured_overview.append(f"- {t}: {status}")
                else:
                    structured_overview.append(f"- {str(a)[:120]}")
        else:
            structured_overview.append(str(abnormalities)[:300])

    overview_block = "\n".join(structured_overview)

    system_instructions = (
        "You are a helpful medical report assistant. Provide clear, concise, empathetic answers in a SINGLE COHESIVE PARAGRAPH unless the user explicitly asks for lists or formatting. "
        "Avoid JSON, bullet points, headings, tables, or markdown unless requested. Use layman-friendly language. "
        "If unsure, advise consulting a healthcare professional. Base answers ONLY on the provided report context; do not invent results."
    )

    prompt = f"""{system_instructions}\n\nReport Summary:\n{summary}\n\nContext:\n{overview_block}\n\nUser Question: {user_question}\n\nAnswer:"""

    # If token missing, skip LLM directly to fallback
    hf_token_missing = not os.getenv("HF_API_TOKEN")
    if not hf_token_missing:
        try:
            response_text = hf_generate(prompt, max_new_tokens=350, temperature=0.25)
            cleaned = " ".join(response_text.strip().split())
            # If model output too generic or empty, enrich
            enrich = rule_based_enrichment(user_question, test_results, summary)
            if not cleaned or (enrich and len(cleaned) < 140):
                if cleaned:
                    cleaned = f"{cleaned} {enrich}".strip()
                else:
                    cleaned = enrich or build_fallback_answer(summary, test_results, abnormalities, user_question)
            elif enrich:
                # Append enrichment only if it adds new test names not already present
                existing_lower = cleaned.lower()
                add_if = []
                for token in enrich.split():
                    if token.lower().rstrip(':,;.') in [t.lower().rstrip(':,;.') for t in user_question.split()] and token.lower() not in existing_lower:
                        add_if.append(token)
                if add_if:
                    cleaned = f"{cleaned} {enrich}".strip()
            if plain:
                return PlainTextResponse(cleaned)
            return {"response": cleaned}
        except Exception:
            # Fall back to deterministic answer with rule-based enrichment
            fallback = rule_based_enrichment(user_question, test_results, summary) or build_fallback_answer(summary, test_results, abnormalities, user_question)
            if plain:
                return PlainTextResponse(fallback)
            return {"response": fallback, "note": "Fallback answer used (LLM unavailable)."}
    # Token missing path
    fallback = build_fallback_answer(summary, test_results, abnormalities, user_question)
    if plain:
        return PlainTextResponse(fallback)
    return {"response": fallback, "note": "Fallback answer used (HF_API_TOKEN missing)."}
