import sys
import os
import re

# Add script directory and project root to sys.path
sys.path.append(os.path.abspath(os.path.dirname(__file__)))
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from api.hf_client import generate_text as hf_generate
from api.abnormality_checker import detect_abnormalities_llm
from utils.pdf_utils import extract_text_from_pdf
from utils.ocr_utils import extract_text_from_image, is_tesseract_available
from fastapi import HTTPException
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Load OpenAI API Key
HF_API_TOKEN = os.getenv("HF_API_TOKEN")

# We no longer use OpenAI. All LLM calls go through BioMistral (Hugging Face Inference API).

# Temporary storage for the latest report (No database)
latest_report = None


def extract_text(file, file_extension):
    """
    Extracts text from the uploaded file based on its type (PDF or Image).
    """
    if file_extension == "pdf":
        return extract_text_from_pdf(file)
    elif file_extension in ["png", "jpg", "jpeg"]:
        if not is_tesseract_available():
            raise HTTPException(status_code=422, detail="Tesseract OCR is not installed. Install it (Windows: 'C\\\Program Files\\\Tesseract-OCR\\\tesseract.exe') and restart the app.")
        return extract_text_from_image(file)
    else:
        return None


async def process_medical_report(file):
    """
    Processes the uploaded medical report (PDF or Image),
    extracts text, and provides clear, understandable analysis for non-doctors.
    """
    global latest_report  # Store the latest uploaded report

    # Read file bytes
    contents = await file.read()

    # Determine file type and extract text
    file_extension = file.filename.split(".")[-1].lower()
    extracted_text = extract_text(contents, file_extension)

    if not extracted_text:
        # Return a more helpful error while logging details
        raise HTTPException(
            status_code=422,
            detail="No text found. Ensure the image is clear, high-contrast, and contains typed text. For handwritten text, OCR may fail."
        )

    # Prepare text for analysis (trim overly long inputs)
    max_chars = 8000
    prepared_text = extracted_text[:max_chars]

    # Create a comprehensive, layperson-friendly analysis
    try:
        # Extract key information using structured analysis
        analysis_result = analyze_medical_report_layperson(prepared_text)
        
        # Create a simple summary
        summary = create_simple_summary(analysis_result)
        
        # Create abnormalities list with clear explanations
        abnormalities = create_abnormalities_list(analysis_result)
        
    except Exception as e:
        # Fallback to basic text extraction
        summary = (prepared_text[:500] + ("..." if len(prepared_text) > 500 else "")) or "No extractable text."
        abnormalities = {"error": f"Analysis failed: {str(e)}"}

    # Store latest report in memory
    latest_report = {
        "summary": summary,
        "abnormalities": abnormalities,
        "analysis_data": analysis_result if 'analysis_result' in locals() else None,
        "file_size": len(contents) / 1024,  # KB
        "word_count": len(prepared_text.split()),
        "processing_time": "2-5 seconds"
    }

    return latest_report


def analyze_medical_report_layperson(text):
    """
    Analyzes medical report text and extracts key information in layperson terms.
    """
    analysis = {
        "patient_info": extract_patient_info(text),
        "medical_findings": extract_medical_findings(text),
        "test_results": extract_test_results(text),
        "medications": extract_medications(text),
        "recommendations": generate_recommendations(text)
    }
    return analysis


def extract_patient_info(text):
    """Extract basic patient information"""
    info = {}
    
    # Age
    age_match = re.search(r'Age:\s*(\d+)\s*(?:Yrs?|Years?)', text, re.IGNORECASE)
    if age_match:
        info["age"] = f"{age_match.group(1)} years old"
    
    # Gender
    if re.search(r'\b(Male|M|Man)\b', text, re.IGNORECASE):
        info["gender"] = "Male"
    elif re.search(r'\b(Female|F|Woman)\b', text, re.IGNORECASE):
        info["gender"] = "Female"
    
    # Marital status
    marital_match = re.search(r'Marital\s+Status:\s*(\w+)', text, re.IGNORECASE)
    if marital_match:
        info["marital_status"] = marital_match.group(1)
    
    # Visit date
    date_match = re.search(r'(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})', text)
    if date_match:
        info["visit_date"] = date_match.group(1)
    
    return info


def extract_medical_findings(text):
    """Extract medical findings and conditions"""
    findings = []
    
    # Look for common medical conditions
    conditions = [
        "HIV", "AIDS", "Diabetes", "Hypertension", "Cancer", "Tuberculosis", "TB",
        "Pneumonia", "Heart Disease", "Kidney Disease", "Liver Disease",
        "Anemia", "Infection", "Inflammation"
    ]
    
    for condition in conditions:
        if re.search(rf'\b{condition}\b', text, re.IGNORECASE):
            findings.append(condition)
    
    # Look for symptoms
    symptoms = [
        "Fever", "Cough", "Pain", "Fatigue", "Weight Loss", "Weight Gain",
        "Nausea", "Vomiting", "Diarrhea", "Constipation", "Headache",
        "Dizziness", "Shortness of Breath", "Chest Pain"
    ]
    
    for symptom in symptoms:
        if re.search(rf'\b{symptom}\b', text, re.IGNORECASE):
            findings.append(symptom)
    
    return findings


def extract_test_results(text):
    """Extract and analyze test results including vitamins, minerals, and other health markers"""
    results = {}
    
    # Common blood test patterns
    test_patterns = [
        (r'CD\s*4?\s*Count[:\s]+(\d+)', 'CD4 Count', 'cells/μL'),
        (r'Hemoglobin[:\s]+(\d+\.?\d*)', 'Hemoglobin', 'g/dL'),
        (r'White\s+Blood\s+Cells?[:\s]+(\d+\.?\d*)', 'White Blood Cells', 'cells/μL'),
        (r'Platelets?[:\s]+(\d+)', 'Platelets', 'cells/μL'),
        (r'Glucose[:\s]+(\d+\.?\d*)', 'Blood Glucose', 'mg/dL'),
        (r'Cholesterol[:\s]+(\d+\.?\d*)', 'Cholesterol', 'mg/dL'),
        (r'Blood\s+Pressure[:\s]+(\d+)/(\d+)', 'Blood Pressure', 'mmHg'),
        
        # Vitamin and Mineral Tests
        (r'Vitamin\s*D[:\s]+(\d+\.?\d*)', 'Vitamin D', 'ng/mL'),
        (r'Vitamin\s*B12[:\s]+(\d+\.?\d*)', 'Vitamin B12', 'pg/mL'),
        (r'Vitamin\s*B6[:\s]+(\d+\.?\d*)', 'Vitamin B6', 'ng/mL'),
        (r'Folate[:\s]+(\d+\.?\d*)', 'Folate', 'ng/mL'),
        (r'Iron[:\s]+(\d+\.?\d*)', 'Iron', 'μg/dL'),
        (r'Ferritin[:\s]+(\d+\.?\d*)', 'Ferritin', 'ng/mL'),
        (r'Calcium[:\s]+(\d+\.?\d*)', 'Calcium', 'mg/dL'),
        (r'Magnesium[:\s]+(\d+\.?\d*)', 'Magnesium', 'mg/dL'),
        (r'Zinc[:\s]+(\d+\.?\d*)', 'Zinc', 'μg/dL'),
        (r'Selenium[:\s]+(\d+\.?\d*)', 'Selenium', 'μg/L'),
        (r'Copper[:\s]+(\d+\.?\d*)', 'Copper', 'μg/dL'),
        
        # Additional Health Markers
        (r'Creatinine[:\s]+(\d+\.?\d*)', 'Creatinine', 'mg/dL'),
        (r'BUN[:\s]+(\d+\.?\d*)', 'BUN', 'mg/dL'),
        (r'ALT[:\s]+(\d+\.?\d*)', 'ALT', 'U/L'),
        (r'AST[:\s]+(\d+\.?\d*)', 'AST', 'U/L'),
        (r'Bilirubin[:\s]+(\d+\.?\d*)', 'Bilirubin', 'mg/dL'),
        (r'Albumin[:\s]+(\d+\.?\d*)', 'Albumin', 'g/dL'),
        (r'TSH[:\s]+(\d+\.?\d*)', 'TSH', 'μIU/mL'),
        (r'T4[:\s]+(\d+\.?\d*)', 'T4', 'μg/dL'),
        (r'T3[:\s]+(\d+\.?\d*)', 'T3', 'ng/dL'),
        (r'CRP[:\s]+(\d+\.?\d*)', 'CRP', 'mg/L'),
        (r'ESR[:\s]+(\d+)', 'ESR', 'mm/hr'),
        (r'HbA1c[:\s]+(\d+\.?\d*)', 'HbA1c', '%'),
        (r'Insulin[:\s]+(\d+\.?\d*)', 'Insulin', 'μIU/mL'),
    ]
    
    for pattern, test_name, unit in test_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            if test_name == 'Blood Pressure':
                value = f"{match.group(1)}/{match.group(2)}"
            else:
                value = match.group(1)
            
            results[test_name] = {
                "value": value,
                "unit": unit,
                "normal_range": get_normal_range(test_name),
                "status": analyze_test_value(test_name, value),
                "deficiency_risk": get_deficiency_risk(test_name, value),
                "alert_level": get_alert_level(test_name, value)
            }
    
    return results


def get_normal_range(test_name):
    """Get normal ranges for common tests including vitamins and minerals"""
    ranges = {
        # Basic Tests
        "CD4 Count": "500-1500 cells/μL",
        "Hemoglobin": "12-16 g/dL (women), 14-18 g/dL (men)",
        "White Blood Cells": "4,000-11,000 cells/μL",
        "Platelets": "150,000-450,000 cells/μL",
        "Blood Glucose": "70-100 mg/dL (fasting)",
        "Cholesterol": "<200 mg/dL",
        "Blood Pressure": "<120/80 mmHg",
        
        # Vitamins
        "Vitamin D": "30-100 ng/mL (Optimal: 40-80 ng/mL)",
        "Vitamin B12": "200-900 pg/mL (Optimal: 400-800 pg/mL)",
        "Vitamin B6": "2-20 ng/mL",
        "Folate": "2-20 ng/mL",
        
        # Minerals
        "Iron": "60-170 μg/dL (women), 80-180 μg/dL (men)",
        "Ferritin": "20-250 ng/mL (women), 30-400 ng/mL (men)",
        "Calcium": "8.5-10.5 mg/dL",
        "Magnesium": "1.7-2.2 mg/dL",
        "Zinc": "70-120 μg/dL",
        "Selenium": "70-150 μg/L",
        "Copper": "70-140 μg/dL",
        
        # Health Markers
        "Creatinine": "0.6-1.2 mg/dL (women), 0.8-1.4 mg/dL (men)",
        "BUN": "7-20 mg/dL",
        "ALT": "7-55 U/L (women), 7-65 U/L (men)",
        "AST": "8-48 U/L (women), 8-60 U/L (men)",
        "Bilirubin": "0.3-1.2 mg/dL",
        "Albumin": "3.4-5.4 g/dL",
        "TSH": "0.4-4.0 μIU/mL",
        "T4": "4.5-11.2 μg/dL",
        "T3": "80-200 ng/dL",
        "CRP": "<3.0 mg/L",
        "ESR": "0-20 mm/hr (women), 0-15 mm/hr (men)",
        "HbA1c": "<5.7%",
        "Insulin": "3-25 μIU/mL (fasting)"
    }
    return ranges.get(test_name, "Consult doctor for normal range")


def get_deficiency_risk(test_name, value):
    """Assess deficiency risk for vitamins and minerals"""
    try:
        if test_name == "Vitamin D":
            val = float(value)
            if val < 20:
                return "Critical Deficiency - High Risk"
            elif val < 30:
                return "Deficiency - Moderate Risk"
            elif val < 40:
                return "Insufficient - Low Risk"
            else:
                return "Sufficient - No Risk"
        
        elif test_name == "Vitamin B12":
            val = float(value)
            if val < 200:
                return "Critical Deficiency - High Risk"
            elif val < 300:
                return "Deficiency - Moderate Risk"
            elif val < 400:
                return "Borderline - Low Risk"
            else:
                return "Sufficient - No Risk"
        
        elif test_name == "Iron":
            val = float(value)
            if val < 40:
                return "Critical Deficiency - High Risk"
            elif val < 60:
                return "Deficiency - Moderate Risk"
            elif val < 80:
                return "Borderline - Low Risk"
            else:
                return "Sufficient - No Risk"
        
        elif test_name == "Ferritin":
            val = float(value)
            if val < 15:
                return "Critical Deficiency - High Risk"
            elif val < 30:
                return "Deficiency - Moderate Risk"
            elif val < 50:
                return "Borderline - Low Risk"
            else:
                return "Sufficient - No Risk"
        
        elif test_name == "Magnesium":
            val = float(value)
            if val < 1.5:
                return "Critical Deficiency - High Risk"
            elif val < 1.7:
                return "Deficiency - Moderate Risk"
            elif val < 1.9:
                return "Borderline - Low Risk"
            else:
                return "Sufficient - No Risk"
        
        elif test_name == "Zinc":
            val = float(value)
            if val < 60:
                return "Critical Deficiency - High Risk"
            elif val < 70:
                return "Deficiency - Moderate Risk"
            elif val < 80:
                return "Borderline - Low Risk"
            else:
                return "Sufficient - No Risk"
        
        else:
            return "Standard Range"
    
    except:
        return "Unable to assess"


def get_alert_level(test_name, value):
    """Determine alert level for test results"""
    try:
        if test_name == "Vitamin D":
            val = float(value)
            if val < 20:
                return "🚨 CRITICAL ALERT"
            elif val < 30:
                return "⚠️ HIGH ALERT"
            elif val < 40:
                return "🔶 MODERATE ALERT"
            else:
                return "✅ NORMAL"
        
        elif test_name == "Vitamin B12":
            val = float(value)
            if val < 200:
                return "🚨 CRITICAL ALERT"
            elif val < 300:
                return "⚠️ HIGH ALERT"
            elif val < 400:
                return "🔶 MODERATE ALERT"
            else:
                return "✅ NORMAL"
        
        elif test_name == "Iron":
            val = float(value)
            if val < 40:
                return "🚨 CRITICAL ALERT"
            elif val < 60:
                return "⚠️ HIGH ALERT"
            elif val < 80:
                return "🔶 MODERATE ALERT"
            else:
                return "✅ NORMAL"
        
        elif test_name == "CD4 Count":
            val = int(value)
            if val < 200:
                return "🚨 CRITICAL ALERT"
            elif val < 350:
                return "⚠️ HIGH ALERT"
            elif val < 500:
                return "🔶 MODERATE ALERT"
            else:
                return "✅ NORMAL"
        
        elif test_name == "Hemoglobin":
            val = float(value)
            if val < 8:
                return "🚨 CRITICAL ALERT"
            elif val < 10:
                return "⚠️ HIGH ALERT"
            elif val < 12:
                return "🔶 MODERATE ALERT"
            else:
                return "✅ NORMAL"
        
        else:
            return "Standard"
    
    except:
        return "Unable to assess"


def analyze_test_value(test_name, value):
    """Analyze if a test value is normal, high, or low with enhanced deficiency detection"""
    try:
        if test_name == "Blood Pressure":
            systolic, diastolic = map(int, value.split('/'))
            if systolic < 120 and diastolic < 80:
                return "Normal"
            elif systolic < 130 and diastolic < 80:
                return "Elevated"
            else:
                return "High"
        
        elif test_name == "CD4 Count":
            count = int(value)
            if count >= 500:
                return "Normal"
            elif count >= 200:
                return "Low"
            else:
                return "Very Low"
        
        elif test_name == "Hemoglobin":
            hb = float(value)
            if 12 <= hb <= 16:
                return "Normal"
            elif hb < 12:
                return "Low (Anemia)"
            else:
                return "High"
        
        # Vitamin and Mineral Analysis
        elif test_name == "Vitamin D":
            val = float(value)
            if val >= 40:
                return "Optimal"
            elif val >= 30:
                return "Sufficient"
            elif val >= 20:
                return "Insufficient"
            else:
                return "Deficient"
        
        elif test_name == "Vitamin B12":
            val = float(value)
            if val >= 400:
                return "Optimal"
            elif val >= 300:
                return "Sufficient"
            elif val >= 200:
                return "Borderline"
            else:
                return "Deficient"
        
        elif test_name == "Iron":
            val = float(value)
            if val >= 80:
                return "Optimal"
            elif val >= 60:
                return "Sufficient"
            elif val >= 40:
                return "Borderline"
            else:
                return "Deficient"
        
        elif test_name == "Ferritin":
            val = float(value)
            if val >= 50:
                return "Optimal"
            elif val >= 30:
                return "Sufficient"
            elif val >= 15:
                return "Borderline"
            else:
                return "Deficient"
        
        elif test_name == "Magnesium":
            val = float(value)
            if val >= 1.9:
                return "Optimal"
            elif val >= 1.7:
                return "Sufficient"
            elif val >= 1.5:
                return "Borderline"
            else:
                return "Deficient"
        
        elif test_name == "Zinc":
            val = float(value)
            if val >= 80:
                return "Optimal"
            elif val >= 70:
                return "Sufficient"
            elif val >= 60:
                return "Borderline"
            else:
                return "Deficient"
        
        else:
            return "Check with doctor"
    
    except:
        return "Check with doctor"


def extract_medications(text):
    """Extract medication information"""
    medications = []
    
    # Look for common medication patterns
    med_patterns = [
        r'\b(Lamivudine|Stavudine|Nevirapine|Zidovudine|Efavirenz|Tenofovir)\b',
        r'\b(Aspirin|Ibuprofen|Paracetamol|Acetaminophen)\b',
        r'\b(Insulin|Metformin|Glipizide|Glimepiride)\b',
        r'\b(Lisinopril|Amlodipine|Losartan|Metoprolol)\b'
    ]
    
    for pattern in med_patterns:
        matches = re.findall(pattern, text, re.IGNORECASE)
        medications.extend(matches)
    
    return list(set(medications))  # Remove duplicates


def generate_recommendations(text):
    """Generate simple recommendations based on findings"""
    recommendations = []
    
    # Check for urgent conditions
    if re.search(r'\b(Emergency|Urgent|Critical|Severe)\b', text, re.IGNORECASE):
        recommendations.append("🚨 URGENT: Seek immediate medical attention")
    
    # Check for follow-up needed
    if re.search(r'\b(Follow.?up|Re.?check|Monitor|Review)\b', text, re.IGNORECASE):
        recommendations.append("📅 Schedule follow-up appointment")
    
    # Check for lifestyle changes
    if re.search(r'\b(Diet|Exercise|Lifestyle|Smoking|Alcohol)\b', text, re.IGNORECASE):
        recommendations.append("💪 Consider lifestyle modifications")
    
    # Default recommendations
    if not recommendations:
        recommendations = [
            "👨‍⚕️ Schedule appointment with your doctor",
            "📋 Bring this report to your next visit",
            "❓ Ask questions about any unclear results"
        ]
    
    return recommendations


def create_simple_summary(analysis):
    """Create a simple, understandable summary"""
    summary_parts = []
    
    # Patient info
    if analysis["patient_info"]:
        info = analysis["patient_info"]
        summary_parts.append("👤 **Patient Information:**")
        if "age" in info:
            summary_parts.append(f"   • Age: {info['age']}")
        if "gender" in info:
            summary_parts.append(f"   • Gender: {info['gender']}")
        if "visit_date" in info:
            summary_parts.append(f"   • Visit Date: {info['visit_date']}")
    
    # Medical findings
    if analysis["medical_findings"]:
        summary_parts.append("\n🏥 **Medical Findings:**")
        for finding in analysis["medical_findings"]:
            summary_parts.append(f"   • {finding}")
    
    # Test results
    if analysis["test_results"]:
        summary_parts.append("\n🔬 **Test Results:**")
        for test, data in analysis["test_results"].items():
            status_emoji = "✅" if data["status"] == "Normal" else "⚠️"
            summary_parts.append(f"   • {test}: {data['value']} {data['unit']} {status_emoji} ({data['status']})")
    
    # Medications
    if analysis["medications"]:
        summary_parts.append("\n💊 **Current Medications:**")
        for med in analysis["medications"]:
            summary_parts.append(f"   • {med}")
    
    return "\n".join(summary_parts)


def create_abnormalities_list(analysis):
    """Create a list of abnormalities with clear explanations including deficiency alerts"""
    abnormalities = []
    
    # Check test results for abnormalities
    for test, data in analysis["test_results"].items():
        if data["status"] != "Normal":
            # Determine severity based on alert level and deficiency risk
            severity = "High"
            if "🚨 CRITICAL ALERT" in data.get("alert_level", ""):
                severity = "Critical"
            elif "⚠️ HIGH ALERT" in data.get("alert_level", ""):
                severity = "High"
            elif "🔶 MODERATE ALERT" in data.get("alert_level", ""):
                severity = "Medium"
            elif "Very Low" in data["status"] or "Deficient" in data["status"]:
                severity = "High"
            elif "Low" in data["status"] or "Borderline" in data["status"]:
                severity = "Medium"
            
            abnormality = {
                "type": "Test Result",
                "test": test,
                "value": f"{data['value']} {data['unit']}",
                "status": data["status"],
                "normal_range": data["normal_range"],
                "deficiency_risk": data.get("deficiency_risk", "Standard Range"),
                "alert_level": data.get("alert_level", "Standard"),
                "explanation": create_deficiency_explanation(test, data),
                "severity": severity,
                "recommendation": create_deficiency_recommendation(test, data)
            }
            abnormalities.append(abnormality)
    
    # Check for concerning medical findings
    concerning_conditions = ["HIV", "AIDS", "Cancer", "Tuberculosis", "TB", "Heart Disease"]
    for condition in analysis["medical_findings"]:
        if condition in concerning_conditions:
            abnormality = {
                "type": "Medical Condition",
                "condition": condition,
                "severity": "High",
                "explanation": f"Diagnosed with {condition}. This requires ongoing medical management.",
                "recommendation": f"Follow your doctor's treatment plan for {condition}."
            }
            abnormalities.append(abnormality)
    
    # If no abnormalities found
    if not abnormalities:
        abnormalities.append({
            "type": "Information",
            "message": "No significant abnormalities detected in this report.",
            "severity": "Low",
            "recommendation": "Continue with regular health check-ups."
        })
    
    return abnormalities


def create_deficiency_explanation(test, data):
    """Create detailed explanation for test results including deficiency context"""
    status = data["status"]
    deficiency_risk = data.get("deficiency_risk", "")
    alert_level = data.get("alert_level", "")
    
    if "Vitamin" in test:
        if "Deficient" in status or "Critical Deficiency" in deficiency_risk:
            return f"Your {test} level is critically low. This can cause fatigue, weakness, and other health issues. Immediate supplementation is recommended."
        elif "Insufficient" in status or "Deficiency" in deficiency_risk:
            return f"Your {test} level is below optimal range. This may cause mild symptoms and should be addressed through diet or supplements."
        elif "Borderline" in status:
            return f"Your {test} level is at the lower end of normal. Consider improving your diet or taking supplements to reach optimal levels."
    
    elif test == "Iron":
        if "Deficient" in status:
            return f"Your iron level is critically low, indicating iron deficiency anemia. This causes fatigue, weakness, and shortness of breath."
        elif "Borderline" in status:
            return f"Your iron level is below optimal. Consider iron-rich foods or supplements to prevent anemia."
    
    elif test == "Ferritin":
        if "Deficient" in status:
            return f"Your ferritin (iron storage) is critically low. This means your body has very little iron reserves."
        elif "Borderline" in status:
            return f"Your ferritin level is below optimal. This may indicate early iron deficiency."
    
    elif test == "Magnesium":
        if "Deficient" in status:
            return f"Your magnesium level is critically low. This can cause muscle cramps, anxiety, and heart rhythm issues."
        elif "Borderline" in status:
            return f"Your magnesium level is below optimal. Consider magnesium-rich foods or supplements."
    
    elif test == "Zinc":
        if "Deficient" in status:
            return f"Your zinc level is critically low. This can weaken your immune system and cause skin problems."
        elif "Borderline" in status:
            return f"Your zinc level is below optimal. This may affect your immune function and wound healing."
    
    else:
        # Generic explanation for other tests
        if "Very Low" in status or "Critical" in deficiency_risk:
            return f"Your {test} level is critically low. This requires immediate medical attention."
        elif "Low" in status or "Deficiency" in deficiency_risk:
            return f"Your {test} level is below normal range. This should be discussed with your doctor."
        else:
            return f"Your {test} level is {status.lower()}. Normal range is {data['normal_range']}."
    
    return f"The {test} level is {status.lower()}. Normal range is {data['normal_range']}."


def create_deficiency_recommendation(test, data):
    """Create specific recommendations for addressing deficiencies"""
    status = data["status"]
    deficiency_risk = data.get("deficiency_risk", "")
    
    if "Vitamin" in test:
        if "Deficient" in status or "Critical Deficiency" in deficiency_risk:
            return f"🚨 URGENT: Consult your doctor immediately for {test} supplementation. This requires medical supervision."
        elif "Insufficient" in status or "Deficiency" in deficiency_risk:
            return f"📋 Schedule appointment with your doctor for {test} testing and supplementation guidance."
        elif "Borderline" in status:
            return f"💊 Consider {test} supplements or increase {test}-rich foods in your diet."
    
    elif test == "Iron":
        if "Deficient" in status:
            return f"🚨 URGENT: See your doctor immediately for iron deficiency anemia treatment. This requires medical intervention."
        elif "Borderline" in status:
            return f"🍖 Increase iron-rich foods (red meat, spinach, beans) or consider iron supplements with doctor's guidance."
    
    elif test == "Ferritin":
        if "Deficient" in status:
            return f"🚨 URGENT: Consult your doctor for iron supplementation. Your iron stores are critically low."
        elif "Borderline" in status:
            return f"🍖 Focus on iron-rich diet and consider iron supplements to rebuild your iron stores."
    
    elif test == "Magnesium":
        if "Deficient" in status:
            return f"🚨 URGENT: See your doctor for magnesium supplementation. Low magnesium can cause serious health issues."
        elif "Borderline" in status:
            return f"🥜 Increase magnesium-rich foods (nuts, seeds, dark chocolate) or consider magnesium supplements."
    
    elif test == "Zinc":
        if "Deficient" in status:
            return f"🚨 URGENT: Consult your doctor for zinc supplementation. Low zinc weakens your immune system."
        elif "Borderline" in status:
            return f"🦪 Increase zinc-rich foods (oysters, meat, nuts) or consider zinc supplements."
    
    else:
        # Generic recommendations for other tests
        if "Very Low" in status or "Critical" in deficiency_risk:
            return f"🚨 URGENT: Seek immediate medical attention for your {test} level."
        elif "Low" in status or "Deficiency" in deficiency_risk:
            return f"📋 Schedule appointment with your doctor to discuss {test} results and treatment options."
        else:
            return f"Consult your doctor about this {test} result."
    
    return "Consult your doctor about this result."


def get_latest_report():
    """
    Returns the latest uploaded medical report stored in memory.
    """
    return latest_report