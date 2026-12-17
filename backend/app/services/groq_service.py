import json
from groq import Groq
from ..config import settings

class GroqService:
    def __init__(self):
        self.client = Groq(api_key=settings.GROQ_API_KEY) if settings.GROQ_API_KEY else None

    def extract(self, content: str):
        if not self.client:
            return {"facts": [], "commitments": [], "blockers": [], "configured": False, "error": "GROQ_API_KEY is not configured"}
        prompt = """Analyze this client interaction. Return ONLY valid JSON with keys facts (strings), commitments (objects: title, description, responsible_person, deadline, priority), blockers (strings), concerns (strings). Never invent exact dates or owners. Preserve uncertainty."""
        try:
            result = self.client.chat.completions.create(model=settings.GROQ_MODEL, messages=[{"role":"system","content":prompt},{"role":"user","content":content}], response_format={"type":"json_object"}, temperature=0.1, max_tokens=1200)
            data=json.loads(result.choices[0].message.content)
            data["configured"]=True
            return data
        except Exception as exc:
            return {"facts": [], "commitments": [], "blockers": [], "concerns": [], "configured": True, "error": str(exc)}

    def answer(self, question: str, evidence: str, commitments: str):
        if not self.client:
            return "GROQ_API_KEY is not configured. The remembered evidence and commitments below are verified application data, but an AI-generated answer cannot be produced."
        prompt="Answer strictly from verified commitments and retrieved evidence. Clearly separate facts, evidence, and recommendations. Say when information is unavailable. Do not invent interactions."
        try:
            result=self.client.chat.completions.create(model=settings.GROQ_MODEL,messages=[{"role":"system","content":prompt},{"role":"user","content":f"Question: {question}\n\nCommitments:\n{commitments}\n\nRetrieved evidence:\n{evidence}"}],temperature=0.2,max_tokens=1000)
            return result.choices[0].message.content
        except Exception as exc:
            return f"The AI answer could not be generated: {exc}"
