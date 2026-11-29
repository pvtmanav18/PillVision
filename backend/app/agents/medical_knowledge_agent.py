from typing import Any, Dict, Optional
from backend.app.services.medicine_catalog import retrieve_rag_context


class MedicalKnowledgeAgent:
    """RAG-grounded medical information retrieval. Never invents details when unverified."""

    def retrieve(
        self,
        query: str,
        medicine_id: Optional[str] = None,
        medicine_name: Optional[str] = None,
        language: str = "en",
    ) -> Dict[str, Any]:
        return retrieve_rag_context(
            query=query,
            medicine_id=medicine_id,
            medicine_name=medicine_name,
            language=language,
        )
