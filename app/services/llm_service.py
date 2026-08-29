import json
import re
import logging
import requests
from typing import List, Dict, Any, Optional, Tuple
from app.schemas.quiz_schema import MCQQuestionSchema, QuizSchema

logger = logging.getLogger(__name__)


class OllamaServiceError(Exception):
    """Base exception for Ollama LLM errors."""
    pass


class OllamaUnavailableError(OllamaServiceError):
    """Raised when Ollama server cannot be reached."""
    pass


class LLMGenerationError(OllamaServiceError):
    """Raised when LLM fails to produce valid questions after retries."""
    pass


class LLMService:
    """Service for orchestrating inference with local Ollama LLM and repairing JSON."""

    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        model: str = "llama3.2",
        timeout: int = 120,
    ):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    def check_health(self) -> Dict[str, Any]:
        """
        Checks if the Ollama service is reachable and retrieves available models.
        """
        try:
            resp = requests.get(f"{self.base_url}/api/tags", timeout=4)
            if resp.status_code == 200:
                data = resp.json()
                models = [m.get("name") for m in data.get("models", [])]
                return {
                    "available": True,
                    "models": models,
                    "configured_model": self.model,
                    "model_found": any(self.model in m for m in models),
                    "base_url": self.base_url,
                }
            return {
                "available": False,
                "error": f"HTTP {resp.status_code}",
                "base_url": self.base_url,
            }
        except Exception as e:
            return {
                "available": False,
                "error": f"Connection error: {str(e)}",
                "base_url": self.base_url,
            }

    def generate_quiz(
        self,
        context_chunks: List[str],
        question_count: int = 5,
        difficulty: str = "medium",
        options_count: int = 4,
        topic: Optional[str] = None,
        custom_instructions: Optional[str] = None,
    ) -> List[MCQQuestionSchema]:
        """
        Generates MCQs using the Ollama LLM based strictly on the provided context chunks.
        Performs iterative generation, response cleaning, JSON repair, and Pydantic validation.
        """
        # Ensure health check
        health = self.check_health()
        if not health.get("available"):
            raise OllamaUnavailableError(
                f"Ollama server is not accessible at {self.base_url}. "
                f"Please ensure Ollama is installed and running (`ollama serve`)."
            )

        context_text = "\n\n--- DOCUMENT EXCERPT ---\n\n".join(context_chunks)
        prompt = self._build_mcq_prompt(
            context=context_text,
            question_count=question_count,
            difficulty=difficulty,
            options_count=options_count,
            topic=topic,
            custom_instructions=custom_instructions,
        )

        max_attempts = 2
        last_error = None

        for attempt in range(1, max_attempts + 1):
            try:
                raw_response = self._call_ollama(prompt, temperature=0.2 if attempt == 1 else 0.4)
                questions = self._parse_and_validate_response(raw_response, expected_count=question_count)
                if questions:
                    return questions
            except Exception as e:
                logger.warning(f"LLM generation attempt {attempt} failed: {e}")
                last_error = e

        raise LLMGenerationError(
            f"Failed to generate valid quiz questions from document context: {last_error}"
        )

    def _call_ollama(self, prompt: str, temperature: float = 0.2) -> str:
        """Sends inference request to Ollama /api/generate."""
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": temperature,
                "top_p": 0.9,
                "num_predict": 3000,
            },
        }

        try:
            resp = requests.post(
                f"{self.base_url}/api/generate",
                json=payload,
                timeout=self.timeout,
            )
        except requests.exceptions.Timeout:
            raise LLMGenerationError(
                f"Ollama request timed out after {self.timeout} seconds. Consider generating fewer questions at a time."
            )
        except requests.exceptions.RequestException as e:
            raise OllamaUnavailableError(f"Network error communicating with Ollama: {str(e)}")

        if resp.status_code != 200:
            raise LLMGenerationError(f"Ollama returned HTTP error {resp.status_code}: {resp.text}")

        data = resp.json()
        return data.get("response", "").strip()

    def _build_mcq_prompt(
        self,
        context: str,
        question_count: int,
        difficulty: str,
        options_count: int,
        topic: Optional[str] = None,
        custom_instructions: Optional[str] = None,
    ) -> str:
        """Constructs a strict, unambiguous prompt for JSON MCQ generation."""
        topic_str = f"Specific Topic/Focus: {topic}\n" if topic else ""
        custom_str = f"Additional Instructions: {custom_instructions}\n" if custom_instructions else ""

        return f"""You are an expert assessment creator and psychometrician.
Generate exactly {question_count} high-quality Multiple Choice Questions (MCQs) based EXCLUSIVELY on the provided document context.

TARGET CRITERIA:
- Difficulty Level: {difficulty.upper()} (easy = direct recall/definition, medium = conceptual understanding/application, hard = deep analysis/synthesis)
- Number of Options per Question: {options_count}
- Number of Questions to Generate: {question_count}
{topic_str}{custom_str}

CRITICAL RULES:
1. Grounded Truth: Every question, correct answer, and explanation MUST be directly derived from the document text. Do NOT invent facts.
2. Plausible Distractors: Incorrect options must be plausible and relevant to the topic, not obvious nonsense.
3. Unambiguous Answer: Exactly ONE option must be completely correct.
4. No Letters in Options: Options array must contain only the raw text choices, without 'A)', 'B)', etc.
5. Strict JSON Output: You MUST respond ONLY with a valid JSON array of objects. No markdown intro, no explanations outside the JSON.

JSON SCHEMA REQUIREMENT:
[
  {{
    "question": "Clear, well-formed question text?",
    "options": [
      "Option 1",
      "Option 2",
      "Option 3",
      "Option 4"
    ],
    "correct_answer": "Option 1",
    "explanation": "Clear explanation citing the document context as to why this option is correct.",
    "difficulty": "{difficulty}",
    "source": "Brief pointer to relevant concept or document section"
  }}
]

DOCUMENT CONTEXT:
\"\"\"
{context}
\"\"\"

Respond with the JSON array now:"""

    def _parse_and_validate_response(
        self, raw_text: str, expected_count: int = 5
    ) -> List[MCQQuestionSchema]:
        """
        Extracts JSON from LLM output, handles malformed JSON repairs,
        and validates with Pydantic.
        """
        cleaned = self._clean_llm_json(raw_text)
        try:
            data = json.loads(cleaned)
        except json.JSONDecodeError as e:
            logger.warning(f"Direct JSON parse failed: {e}. Trying regex array extraction...")
            data = self._extract_json_array_via_regex(raw_text)

        if not data:
            raise ValueError(f"Could not parse valid JSON from LLM output: {raw_text[:300]}...")

        # If LLM returned a dict with 'questions' key
        if isinstance(data, dict):
            if "questions" in data and isinstance(data["questions"], list):
                data = data["questions"]
            elif "quiz" in data and isinstance(data["quiz"], list):
                data = data["quiz"]
            else:
                # Single question object
                data = [data]

        if not isinstance(data, list):
            raise ValueError(f"Expected a JSON list of questions, got {type(data)}")

        valid_questions: List[MCQQuestionSchema] = []
        for item in data:
            if not isinstance(item, dict):
                continue
            try:
                validated_q = MCQQuestionSchema(**item)
                valid_questions.append(validated_q)
            except Exception as val_err:
                logger.warning(f"Skipping malformed question object: {item}. Error: {val_err}")

        if not valid_questions:
            raise ValueError("No questions passed Pydantic schema validation.")

        return valid_questions

    @staticmethod
    def _clean_llm_json(text: str) -> str:
        """Removes markdown code fences and cleans whitespace."""
        text = text.strip()
        # Remove ```json ... ``` or ``` ... ```
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
        text = text.strip()

        # Find first '[' and last ']'
        start = text.find("[")
        end = text.rfind("]")
        if start != -1 and end != -1 and end > start:
            text = text[start : end + 1]

        return text

    @staticmethod
    def _extract_json_array_via_regex(text: str) -> Optional[List[Dict[str, Any]]]:
        """Attempts to find individual question JSON objects if the full array is broken."""
        pattern = r"\{[^{}]*\"question\"[^{}]*\"options\"[^{}]*\}"
        matches = re.findall(pattern, text, re.DOTALL)
        results = []
        for m in matches:
            try:
                obj = json.loads(m)
                results.append(obj)
            except json.JSONDecodeError:
                continue
        return results if results else None
