from langchain_groq import ChatGroq
import os

class LLM_utils:
    @staticmethod
    def initialize():
        try:
            llm = ChatGroq(
                groq_api_key=os.getenv("GROQ_API_KEY"),
                model_name="llama-3.1-8b-instant",
                temperature=0.1,
                max_tokens=2048
            )
            print("llm done")
            return llm, True
        except Exception as e:
            raise RuntimeError(f"Erreur LLM : {e}")
        
