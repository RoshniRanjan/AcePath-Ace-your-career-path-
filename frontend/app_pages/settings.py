import streamlit as st

from ui import call

health = call("GET", "/health")
st.caption("What is connected, and how to add an AI model.")

with st.grid(2, min_column_width=240):
    with st.card("AI model", icon=":material/smart_toy:"):
        if health["llm"] == "off":
            st.badge("Not connected", icon=":material/cancel:", color="orange")
            st.caption("Everything works without one, except the AI Career Assistant, rewritten bullets "
                       "and a polished cover letter.")
        else:
            st.badge(f"Connected: {health['llm']}", icon=":material/check_circle:", color="green")
    with st.card("Search", icon=":material/manage_search:"):
        if health["embeddings"] == "semantic":
            st.badge("Meaning-based search", icon=":material/check_circle:", color="green")
        else:
            st.badge("Simple search", icon=":material/info:", color="gray")
            st.caption("The small embedding model could not load, or EMBEDDINGS=hash is set in .env.")

st.subheader("Connect an AI model")
st.markdown("1. In the project folder, copy **env.example** and name the copy **.env**.\n"
            "2. Fill in **one** of the options below.\n"
            "3. Stop the backend with Ctrl+C and start it again: `uvicorn app.main:app --reload`")
ollama, groq, gemini = st.tabs(["Ollama (free, private)", "Groq (free key)", "Gemini (free key)"])
with ollama:
    st.caption("Runs on your laptop, so your resume never leaves it. Install Ollama from ollama.com, then "
               "run `ollama pull llama3.2` once.")
    st.code("LLM_BASE_URL=http://localhost:11434/v1\nLLM_MODEL=llama3.2", language="bash")
with groq:
    st.caption("Fast and free to start. Create a key in the Groq console, and copy a current model "
               "name from their models page.")
    st.code("LLM_BASE_URL=https://api.groq.com/openai/v1\nLLM_API_KEY=your-key\nLLM_MODEL=model-name-from-groq",
            language="bash")
with gemini:
    st.caption("Create a key in Google AI Studio, and copy a current model name from their docs.")
    st.code("LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai\n"
            "LLM_API_KEY=your-key\nLLM_MODEL=model-name-from-google", language="bash")

st.warning("A cloud AI model (Groq or Gemini) receives your resume text. Use Ollama to keep it on your laptop.",
           icon=":material/shield:")
st.caption("Light or dark mode: open the ⋮ menu at the top right, then Settings.")
