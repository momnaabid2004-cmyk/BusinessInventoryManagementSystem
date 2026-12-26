"""Create the chat model (LangChain interface). Add providers here only."""
from app.core.config import get_settings
from app.core.exceptions import ServiceUnavailable


def llm_configured() -> bool:
    return get_settings().active_llm_provider is not None


def create_chat_model():
    s = get_settings()
    provider = s.active_llm_provider
    if provider == "openai":
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(model=s.openai_model, api_key=s.openai_api_key,
                          timeout=s.llm_timeout_seconds, max_retries=2)
    if provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(model=s.gemini_model, api_key=s.gemini_api_key,
                                      timeout=s.llm_timeout_seconds, max_retries=2)
    raise ServiceUnavailable("AI chat is not configured. Set OPENAI_API_KEY or GEMINI_API_KEY in backend/.env; "
                             "all other screens work without it.", code="llm_not_configured")
