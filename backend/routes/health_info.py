"""
Health Info Routes — HealthBridge
GET /health-info          → disease library
GET /health-info/{disease} → specific disease info
"""

from fastapi import APIRouter, HTTPException

router = APIRouter()

DISEASE_LIBRARY = {
    "malaria": {
        "name": "Malaria",
        "icon": "🦟",
        "description": (
            "Malaria is caused by a parasite spread through the bite of infected mosquitoes. "
            "It is one of the most common serious illnesses in Nigeria."
        ),
        "symptoms": [
            "High fever with chills and shaking",
            "Severe headache",
            "Muscle and joint pains",
            "Vomiting and nausea",
            "Sweating after fever breaks",
            "Fatigue and weakness",
        ],
        "prevention": [
            "Sleep under an insecticide-treated mosquito net every night",
            "Use mosquito repellent on exposed skin",
            "Wear long sleeves and trousers in the evening",
            "Remove stagnant water near your home (mosquito breeding sites)",
            "Spray your room with insecticide",
        ],
        "when_to_worry": [
            "Very high fever with confusion or fits",
            "Unable to sit up or walk",
            "Vomiting everything and cannot drink",
            "Child is unconscious or has seizures",
            "Yellow eyes or dark urine",
        ],
        "treatment_note": "Malaria requires prescription anti-malarial drugs from a qualified health worker. Do not self-treat.",
    },
    "typhoid": {
        "name": "Typhoid Fever",
        "icon": "🤒",
        "description": (
            "Typhoid fever is a bacterial infection spread through contaminated food and water. "
            "It is common in areas with poor sanitation."
        ),
        "symptoms": [
            "Persistent fever lasting more than 3 days",
            "Severe headache",
            "Stomach pain and loss of appetite",
            "Weakness and tiredness",
            "Constipation or diarrhoea",
            "Rose-coloured spots on the skin (sometimes)",
        ],
        "prevention": [
            "Drink only clean, boiled or treated water",
            "Wash hands thoroughly before eating and after using the toilet",
            "Avoid street food from unhygienic places",
            "Cook food thoroughly and eat it hot",
            "Get vaccinated — ask your health worker about typhoid vaccine",
        ],
        "when_to_worry": [
            "Fever lasts more than 5 days with no improvement",
            "Severe stomach pain or bloating",
            "Bleeding from the intestines",
            "Confusion or extreme weakness",
        ],
        "treatment_note": "Typhoid requires antibiotics prescribed by a doctor. Never stop treatment early.",
    },
    "influenza": {
        "name": "Influenza (Flu)",
        "icon": "🤧",
        "description": (
            "Influenza is a viral infection that spreads through the air when an infected "
            "person coughs, sneezes, or talks. Most people recover in 1–2 weeks."
        ),
        "symptoms": [
            "Sudden fever",
            "Dry cough and sore throat",
            "Running or blocked nose",
            "Muscle aches and body pains",
            "Headache",
            "Tiredness and weakness",
        ],
        "prevention": [
            "Cover your mouth when coughing or sneezing",
            "Wash hands frequently with soap and water",
            "Avoid close contact with sick people",
            "Stay at home when you are sick",
            "Keep your home well ventilated",
        ],
        "when_to_worry": [
            "Difficulty breathing or shortness of breath",
            "Chest pain or tightness",
            "Confusion or not waking up properly",
            "Blue lips or fingertips",
            "Fever returns after seeming to improve",
        ],
        "treatment_note": "Most flu cases improve with rest and fluids. See a doctor if symptoms are severe.",
    },
    "pregnancy": {
        "name": "Pregnancy Warning Signs",
        "icon": "🤰",
        "description": (
            "Pregnancy can sometimes cause serious complications. "
            "Knowing the warning signs can save your life and your baby's life."
        ),
        "symptoms": [
            "Heavy bleeding from the vagina at any time",
            "Severe headache or blurred vision",
            "Swelling of face, hands, or feet",
            "High fever",
            "Abdominal pain or cramping",
            "Baby has stopped moving",
            "Difficulty breathing",
        ],
        "prevention": [
            "Attend all antenatal care appointments from early pregnancy",
            "Take iron, folate, and other supplements as prescribed",
            "Eat nutritious food and rest adequately",
            "Sleep under a treated mosquito net",
            "Deliver in a health facility with a trained birth attendant",
        ],
        "when_to_worry": [
            "ANY vaginal bleeding during pregnancy",
            "Severe headache with swollen face or hands",
            "Baby is not moving — count kicks every day",
            "Fever above 38°C during pregnancy",
            "Convulsions or fits",
        ],
        "treatment_note": "🚨 Any danger sign during pregnancy requires IMMEDIATE hospital attention. Do not wait.",
    },
    "infections": {
        "name": "General Infections",
        "icon": "🦠",
        "description": (
            "General infections can be caused by bacteria, viruses, or parasites. "
            "They can affect any part of the body."
        ),
        "symptoms": [
            "Fever",
            "Pain or swelling in a specific area",
            "Pus or discharge from a wound",
            "Redness, warmth around a wound",
            "General feeling of being unwell",
        ],
        "prevention": [
            "Keep wounds clean and covered",
            "Wash hands regularly with soap",
            "Do not share personal items like towels or razors",
            "Complete any antibiotic course prescribed by a doctor",
        ],
        "when_to_worry": [
            "Infection is spreading rapidly",
            "High fever with the infection",
            "Red lines spreading from a wound",
            "Pus with bad smell",
        ],
        "treatment_note": "Infections should be evaluated by a health worker. Do not use leftover antibiotics.",
    },
}


@router.get("")
@router.get("/")
async def all_diseases():
    """Return summary list of all disease information."""
    return {
        "diseases": [
            {
                "id": key,
                "name": val["name"],
                "icon": val["icon"],
                "description": val["description"][:120] + "...",
            }
            for key, val in DISEASE_LIBRARY.items()
        ]
    }


@router.get("/{disease_id}")
async def disease_detail(disease_id: str):
    """Return full information for a specific disease."""
    info = DISEASE_LIBRARY.get(disease_id.lower())
    if not info:
        raise HTTPException(status_code=404, detail=f"Disease '{disease_id}' not found")
    return {"disease_id": disease_id, **info}
