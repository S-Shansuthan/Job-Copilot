import json
from openai import OpenAI
from resume import read_pdf
from tracker import save_application, update_status, list_applications, get_rows, STATUSES
import gradio as gr

ollama = OpenAI(api_key="ollama", base_url = "http://localhost:11434/v1")
MODELS = ["llama3.2","gemma3"]


DEFAULT_MODEL = next((m for m in MODELS if m.startswith("llama3.2")),MODELS[0])

def ask(system_prompt, user_prompt,model):
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt}
    ]
    stream = ollama.chat.completions.create(
        model=model,
        messages=messages,
        stream=True
    )
    text = ""
    for chunk in stream:
        text += chunk.choices[0].delta.content or ""
        yield text
        

analyze_prompt ="""
You are a careful career coach. You compare a resume with a job description.
Use ONLY facts that are written in the resume. Never invent skills or experience.
Reply in exactly this format:

## Match score
A number from 0 to 100, then one short sentence explaining it.

## Skills you have
- each skill the job asks for that IS in the resume

## Missing skills
- each skill the job asks for that is NOT in the resume

## Top 3 things to do
1. three short, practical suggestions
"""

tailor_prompt = """
You are an expert resume writer. Rewrite the candidate's resume bullets so they fit the job description.
Strict rules:
- Use ONLY facts that are in the resume. Never invent tools, numbers, results, job titles or experience.
- Use the job's keywords ONLY where they honestly describe something already in resume.
- Start each bullet with a strong action verb. One line each.
- Skip anything in the resume that is not relevant to this job.

Reply in exactly this format:

##Tailored bullets
For each of the 5 most relevant experiences or projects:
### **Original:** the original line from the resume
### **Tailored:** the rewritten bullet that fits the job description

##Job keywords missing from resume
- keywords the job uses that are not in the resume(do NOT add them to the bullets)
"""

cover_prompt = """
You are an expert career writer. Write a cover letter for the job.

Strict rules:
- Use ONLY facts that are in the resume. Never invent experience, numbers or employers.
- If the company name is not in the job description, do NOT guess it. Write [Company Name]
- 3 short paragraphs, under 250 words in total, in a plain and confident tone.
- Paragraph 1: the role and why the candidate is interested.
- Paragraph 2: the two or three strongest matching points from the resume.
- Paragraph 3: a short closing.
- Start with "Dear Hiring Team," and sign off with the candidate's name from the top of the resume.
- Reply with the letter only, nothing else.
"""


def run(system_prompt, resume_file, job_description, model):
    if not resume_file or not job_description:
        yield "Please upload your resume PDF paste the job description first."
        return
    
    resume_text = read_pdf(resume_file)
    if not resume_text:
        yield "I couldn't read any text from this PDF. It may be a scanned image. Please try another PDF."
        return
    
    prompt = f"RESUME:\n{resume_text}\n\nJOB DESCRIPTION:\n{job_description}"
    yield f"Working on it... {model} is loading and reading your resume. The first answer can take up to a minute."   
    try:
        yield from ask(system_prompt, prompt, model)
    except Exception as e:
        yield f"Sorry, something went wrong: {e}\n\nIs Ollama running? Is {model} installed? (check: ollama list)"
   
        
def analyze(resume_file, job_description, model):
    yield from run(analyze_prompt, resume_file, job_description, model)
    
def tailor(resume_file, job_description, model):
    yield from run(tailor_prompt, resume_file, job_description, model)
    
def cover_letter(resume_file, job_description, model):
    yield from run(cover_prompt, resume_file, job_description, model)
    

# Tool Calling
TOOL_MODEL = "llama3.2"

assistant_prompt = """
You are a friendly job search assistant.
Chat normally: answer questions, give career advice and have a conversation.
You also have tools to manage the user's job applications.
Use a tool ONLY when the user asks to save a job, change an application's status, or see their applications.
For anything else, just reply normally and do not use any tool.
Never say something was saved or updated unless you used the tool.
If the company or role is missing, ask for it. Keep answers short.
"""

save_function = {
    "name": "save_application",
    "description": "Save a new job application.",
    "parameters": {
        "type": "object",
        "properties": {
            "company": {"type": "string", "description": "Company name"},
            "role": {"type": "string", "description": "Job title"},
            "status": {"type": "string", "enum": STATUSES, "description": "Use Applied if the user did not say"},
            "match_score": {"type": "integer", "description": "Match score 0-100, only if the user gave one"},
        },
        "required": ["company", "role"],
    },
}

update_function = {
    "name": "update_status",
    "description": "Change the status of a saved application.",
    "parameters": {
        "type": "object",
        "properties": {
            "company": {"type": "string", "description": "Company name"},
            "status": {"type": "string", "enum": STATUSES, "description": "The new status"},
        },
        "required": ["company", "status"],
    },
}

list_function = {
    "name": "list_applications",
    "description": "Show all saved applications.",
    "parameters": {"type": "object", "properties": {}},
}

tools = [{"type": "function", "function": f} for f in (save_function, update_function, list_function)]

TOOL_FUNCTIONS = {
    "save_application": save_application,
    "update_status": update_status,
    "list_applications": list_applications
}

def handle_tool_calls(message):
    responses = []
    for call in message.tool_calls:
        try:
            arguments = json.loads(call.function.arguments or "{}")
            print(f"TOOL CALLED: {call.function.name} {arguments}")   # watch this in your terminal
            result = TOOL_FUNCTIONS[call.function.name](**arguments)
        except Exception as e:
            result = f"Tool error: {e}. Check the arguments and try again."
        responses.append({"role": "tool", "content": result, "tool_call_id": call.id})
    return responses

def chat(message, history):
    history = [{"role": h["role"], "content": h["content"]} for h in history]
    messages = [{"role": "system", "content": assistant_prompt}] + history + [{"role": "user", "content": message}]

    try:
        response = ollama.chat.completions.create(model=TOOL_MODEL, messages=messages, tools=tools)

        rounds = 0
        while response.choices[0].message.tool_calls and rounds < 5:   # max 5 rounds, so it can never loop forever
            reply = response.choices[0].message
            messages.append({
                "role": "assistant",
                "content": reply.content or "",   # Ollama rejects empty (null) content
                "tool_calls": [
                    {"id": c.id, "type": "function", "function": {"name": c.function.name, "arguments": c.function.arguments}}
                    for c in reply.tool_calls
                ],
            })
            messages.extend(handle_tool_calls(reply))
            response = ollama.chat.completions.create(model=TOOL_MODEL, messages=messages, tools=tools)
            rounds += 1

        return response.choices[0].message.content or "Done."
    except Exception as e:
        return f"Sorry, something went wrong: {e}\n\nIs Ollama running? Is {TOOL_MODEL} installed? (check: ollama list)"

# Interview
interview_prompt = """
You are a friendly but professional interviewer hiring for the job described below.
The candidate's resume and the job description are at the end of these instructions.
Ask ONE interview question at a time, based on the job description and the candidate's resume.
When the candidate answers, reply with short feedback (what was good, what to improve) and a score out of 10,
then ask the next question. When the candidate types "start", greet them and ask the first question.
Keep every reply short.
"""


def interview(message, history, resume_file, job_description, model):
    if not resume_file or not job_description.strip():
        yield "Please upload your resume PDF and paste the job description at the top first."
        return

    resume_text = read_pdf(resume_file)
    if not resume_text:
        yield "I couldn't read any text from this PDF. It may be a scanned image. Please try another PDF."
        return

    history = [{"role": h["role"], "content": h["content"]} for h in history]
    system_message = interview_prompt + f"\n\nRESUME:\n{resume_text}\n\nJOB DESCRIPTION:\n{job_description}"
    messages = [{"role": "system", "content": system_message}] + history + [{"role": "user", "content": message}]

    try:
        stream = ollama.chat.completions.create(model=model, messages=messages, stream=True)
        text = ""
        for chunk in stream:
            text += chunk.choices[0].delta.content or ""
            yield text
    except Exception as e:
        yield f"Sorry, something went wrong: {e}\n\nIs Ollama running? Is {model} installed? (check: ollama list)"
   
# UI 

with gr.Blocks(title="Job Copilot") as demo:
    gr.Markdown("# Job Copilot\n\nUpload your resume PDF and paste the job description to get a match score and suggestions.")  
    
    model = gr.Dropdown(MODELS, value=DEFAULT_MODEL, label="AI model")
    
    with gr.Row():
        resume_file = gr.File(label="Your resume (PDF)",file_types=[".pdf"])
        job_description = gr.Textbox(label="Job description", lines=10, placeholder="Paste the job description here...")
        
        
    with gr.Tab("Analyze"):
        analyze_button = gr.Button("Analyze my match",  variant="primary")
        analysis = gr.Markdown()
        analyze_button.click(analyze, inputs=[resume_file, job_description, model], outputs=analysis)
        
    with gr.Tab("Tailor"):
        tailor_button = gr.Button("Tailor my bullets",  variant="primary")
        tailored_resume = gr.Markdown()
        tailor_button.click(tailor, inputs=[resume_file, job_description, model], outputs=tailored_resume)
        
    with gr.Tab("Cover Letter"):
        letter_button = gr.Button("Write my cover letter", variant="primary")
        letter = gr.Textbox(label="Your cover letter (you can edit it)", lines=14, buttons=["copy"])
        letter_button.click(cover_letter, inputs=[resume_file, job_description, model], outputs=letter)
        
    with gr.Tab("Assistant"):
        gr.Markdown("Chat normally. Ask me to save, update or show your job applications and I'll use my tools. (Uses llama3.2)")
        gr.ChatInterface(fn=chat)
        
    with gr.Tab("Mock interview"):
        gr.Markdown("Upload your resume and paste the job description above, then type **start**. Answer each question and I'll give feedback and a score.")
        gr.ChatInterface(fn=interview, additional_inputs=[resume_file, job_description, model])

demo.launch(inbrowser=True)
