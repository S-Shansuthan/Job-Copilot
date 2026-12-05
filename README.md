# Job Copilot

An AI job application helper that runs fully on your own computer with [Ollama](https://ollama.com). Your resume never leaves your laptop.

Upload your resume (PDF), paste a job description, and use the tabs:

- **Analyze**: match score, skills you have, and skills you are missing
- **Tailor resume**: resume bullets rewritten for the job, without inventing experience
- **Cover letter**: an editable cover letter draft
- **Assistant**: a normal chat that uses tools only when needed, to save, update and list your job applications (stored in a local SQLite file)
- **Mock interview**: one interview question at a time, with feedback and a score

## Run it

1. Install [Ollama](https://ollama.com), then pull the models:

   ```bash
   ollama pull llama3.2
   ollama pull gemma3
   ```

2. Install the Python packages:

   ```bash
   pip install gradio openai pypdf
   ```

3. Start the app:

   ```bash
   python app.py
   ```

## Files

| File | What it does |
|---|---|
| `app.py` | The web page (Gradio) and all the AI features |
| `resume.py` | Reads the text from your resume PDF |
| `tracker.py` | The SQLite functions that the AI calls as tools |

## How the AI is used

- Ollama is used through the OpenAI-compatible Python client, so switching models only means changing the model name.
- Each feature has its own system prompt, and every prompt tells the model to use only facts from the resume.
- The Assistant uses tool calling: the model decides when a message needs a tool, and the Python code runs it. Tool calling needs a model that supports it, so that tab always uses `llama3.2`.

## Notes

- Small local models can make mistakes. Always read the results before using them in a real application.
- Scanned PDFs (images with no text) can't be read.


