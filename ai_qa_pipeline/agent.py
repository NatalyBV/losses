import os
import sys
import time
import subprocess
from typing import TypedDict
from dotenv import load_dotenv
from langgraph.graph import StateGraph, END
from google import genai
from groq import Groq

load_dotenv()

TARGET_TEST_FILE = os.getenv("TARGET_TEST_FILE", "tests/test_losses.py")
GROQ_MODEL = "openai/gpt-oss-20b"


class AgentState(TypedDict):
    file_path: str
    base_code: str
    new_scenarios: str
    generated_tests: str
    test_output: str
    passed: bool
    attempts: int


gemini_client = genai.Client()
groq_client = Groq()


def analyst_node(state: AgentState):
    print("🔍 [Агент 1: Analyst] Аналізую існуючий файл тестів...", flush=True)
    with open(state["file_path"], "r", encoding="utf-8") as f:
        code = f.read()

    prompt = f"""Ти Senior QA Automation Engineer. Проаналізуй цей файл тестів:
```python
{code}
```
Запропонуй 2 нових коротких тест-кейси (наприклад, граничне значення або негативну перевірку), яких тут ще немає. Опиши їх максимально стисло (до 5 рядків)."""

    try:
        response = gemini_client.models.generate_content(
            model="gemini-4-hydrogen",
            contents=prompt,
        )
        scenarios = response.text
        print("✅ Відповідь отримано від Gemini.", flush=True)
    except Exception as e:
        print(f"⚠️ Gemini тимчасово перевантажений ({e.__class__.__name__}), перемикаюсь на Groq...", flush=True)
        fallback = groq_client.chat.completions.create(
            messages=[{"role": "user", "content": prompt}],
            model=GROQ_MODEL,
            temperature=0.3,
        )
        scenarios = fallback.choices[0].message.content

    return {"base_code": code, "new_scenarios": scenarios, "attempts": 0}


def coder_node(state: AgentState):
    attempt = state["attempts"] + 1
    print(f"✍️ [Агент 2: Groq Coder] Генерую нові тести (спроба {attempt})...", flush=True)

    error_context = ""
    if state.get("test_output") and not state.get("passed", True):
        short_error = state["test_output"][-1500:]
        error_context = f"\nПОМИЛКА ПОПЕРЕДНЬОГО ЗАПУСКУ:\n{short_error}\nВиправ її!"

    sample_code = state["base_code"][:2500]

    prompt = f"""Ти Python QA Automation інженер (Playwright + Pytest).
Напиши ТІЛЬКИ 2 нові тестові функції (def test_...) для додавання в кінець існуючого файлу.
ПРАВИЛА:
- НЕ повторюй існуючі тести та імпорти (вони вже є у файлі).
- Використовуй ті самі фікстури та локатори, що й у прикладі нижче.
- Поверни ТІЛЬКИ чистий валідний Python-код нових функцій без ```python.

Приклад структури та фікстур з файлу:
{sample_code}

Нові сценарії, які треба написати:
{state['new_scenarios']}
{error_context}"""

    chat_completion = groq_client.chat.completions.create(
        messages=[{"role": "user", "content": prompt}],
        model=GROQ_MODEL,
        temperature=0.1,
    )
    raw_code = chat_completion.choices[0].message.content
    new_tests = raw_code.replace("```python", "").replace("```", "").strip()

    full_code = state["base_code"].rstrip() + "\n\n\n" + new_tests + "\n"
    with open(state["file_path"], "w", encoding="utf-8") as f:
        f.write(full_code)

    return {"generated_tests": new_tests, "attempts": attempt}


def runner_node(state: AgentState):
    print("🧪 [Агент 3: Pytest Runner] Піднімаю локальний сервер і запускаю тести...", flush=True)

    server = subprocess.Popen(
        [sys.executable, "-m", "http.server", "8000"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )
    time.sleep(1.5)

    try:
        result = subprocess.run(
            ["pytest", "-p", "no:cacheprovider", "--base-url", "http://localhost:8000", state["file_path"]],
            capture_output=True,
            text=True
        )
    finally:
        server.terminate()

    passed = result.returncode == 0
    output = result.stdout + "\n" + result.stderr
    status = "✅ УСПІХ!" if passed else "❌ Є ПОМИЛКИ"
    print(f"Результат прогону: {status}", flush=True)
    return {"test_output": output, "passed": passed}


def should_continue(state: AgentState):
    if state["passed"] or state["attempts"] >= 3:
        return END
    return "coder"


workflow = StateGraph(AgentState)
workflow.add_node("analyst", analyst_node)
workflow.add_node("coder", coder_node)
workflow.add_node("runner", runner_node)

workflow.set_entry_point("analyst")
workflow.add_edge("analyst", "coder")
workflow.add_edge("coder", "runner")
workflow.add_conditional_edges("runner", should_continue)

app = workflow.compile()

if __name__ == "__main__":
    print("🚀 Запускаю мультиагентний пайплайн...", flush=True)
    if not os.path.exists(TARGET_TEST_FILE):
        print(f"Помилка: файл {TARGET_TEST_FILE} не знайдено! Перевір шлях.", flush=True)
        exit(1)

    final_state = app.invoke({"file_path": TARGET_TEST_FILE})
    print("\n--- ФІНАЛЬНИЙ ЗВІТ ---", flush=True)
    print(final_state["test_output"], flush=True)
