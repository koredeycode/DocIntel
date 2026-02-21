from openai import AsyncOpenAI
from app.config import settings
from app.documents.models import AnalysisResult
from app.logger import get_logger

logger = get_logger(__name__)

# Initialize Async client only if API key is present
client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY) if settings.OPENAI_API_KEY else None

ANALYSIS_PROMPT = """You are a document analysis expert. Analyze the provided document text and extract the requested structured information.

Rules:
- The summary should capture the main purpose and key points.
- List 3-7 key topics as short phrases.
- Determine the overall sentiment of the document.
- Extract any actionable items, recommendations, or next steps. If none exist, return an empty list.
"""


async def analyze_document(text: str, max_retries: int = 1) -> dict:
    """Send text to GPT-4 for analysis. Retries once on failure."""
    if not client:
        logger.error("OpenAI API key not set. Analysis cannot proceed.")
        raise ValueError("OPENAI_API_KEY environment variable is not configured.")

    # Truncate very long texts to avoid token limits 
    # TODO: Implement a more sophisticated way to handle long texts maybe text chunking
    if len(text) > 100000:
        logger.warning(f"Text truncated from {len(text)} to 100000 chars for analysis")
        truncated = text[:100000]
    else:
        truncated = text

    last_error = None
    logger.info(f"Sending document text ({len(text)} chars) to {settings.OPENAI_MODEL} for analysis")
    
    for attempt in range(max_retries + 1):
        try:
            response = await client.beta.chat.completions.parse(
                model=settings.OPENAI_MODEL,
                messages=[
                    {
                        "role": "system",
                        "content": ANALYSIS_PROMPT
                    },
                    {
                        "role": "user",
                        "content": truncated
                    }
                ],
                temperature=0.3,
                max_tokens=1500,
                response_format=AnalysisResult

            )

            result = response.choices[0].message.parsed
            logger.debug("OpenAI analysis completed successfully")
            return result.model_dump()

        except Exception as e:
            logger.warning(f"AI analysis attempt {attempt + 1} failed: {e}")
            last_error = e
            if attempt < max_retries:
                continue

    logger.error(f"AI analysis failed completely after {max_retries + 1} attempts")
    raise RuntimeError(f"AI analysis failed after {max_retries + 1} attempts: {last_error}")
