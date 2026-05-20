#!/usr/bin/env python3
"""
Twitter AI Bot con DeepSeek via Ollama (100% local y gratis)
Controla Twitter mediante automatizacion del navegador (DOM-based, mas fiable que vision).
"""

import asyncio
import json
import os
import re
from dotenv import load_dotenv
from openai import OpenAI
from playwright.async_api import async_playwright

load_dotenv()

# ── Configuracion ─────────────────────────────────────────────────────────────
# Ollama corre localmente — no necesita API key real
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1")
MODEL = os.getenv("MODEL", "deepseek-r1:32b")  # modelo instalado en Ollama
MAX_STEPS = int(os.getenv("MAX_STEPS", "40"))

client = OpenAI(api_key="ollama", base_url=OLLAMA_BASE_URL)

# ── Prompt del sistema ────────────────────────────────────────────────────────
SYSTEM_PROMPT = """Eres un agente que controla un navegador web para automatizar tareas en Twitter/X.

Se te da el estado actual de la pagina (URL, titulo y elementos interactivos con sus coordenadas)
y una tarea a realizar. Debes devolver UNICAMENTE un objeto JSON con la proxima accion.

Acciones disponibles:
  {"action": "click",    "x": 640, "y": 360,   "desc": "descripcion breve"}
  {"action": "type",     "text": "texto"}
  {"action": "key",      "key": "Enter"}
  {"action": "scroll",   "direction": "down",   "amount": 3}
  {"action": "navigate", "url": "https://..."}
  {"action": "wait",     "seconds": 2,          "reason": "motivo"}
  {"action": "done",     "message": "resumen de lo que se hizo"}
  {"action": "error",    "message": "descripcion del problema"}

Reglas:
- Devuelve SOLO el JSON, sin markdown ni texto adicional.
- Usa las coordenadas (x, y) exactas de los elementos para hacer click.
- Para hacer Follow: busca el boton cuyo texto sea "Follow" o "Seguir" en la pagina del usuario.
- Si hay un dialogo de confirmacion, acpetalo.
- Cuando hayas completado todos los follows pedidos, usa action "done".
"""


# ── Extraccion del estado de la pagina ───────────────────────────────────────
async def get_page_state(page):
    try:
        elements = await page.evaluate("""() => {
            const result = [];
            const nodes = document.querySelectorAll(
                'a, button, input, textarea, [role="button"], [data-testid]'
            );
            nodes.forEach((el, i) => {
                const r = el.getBoundingClientRect();
                if (r.width > 0 && r.height > 0 && r.top > 0 && r.top < window.innerHeight) {
                    const text      = (el.innerText  || el.value || '').trim().slice(0, 80);
                    const testId    = el.getAttribute('data-testid') || '';
                    const ariaLabel = el.getAttribute('aria-label')  || '';
                    if (text || testId || ariaLabel) {
                        result.push({
                            tag: el.tagName.toLowerCase(),
                            text, testId, ariaLabel,
                            x: Math.round(r.x + r.width  / 2),
                            y: Math.round(r.y + r.height / 2),
                        });
                    }
                }
            });
            return result.slice(0, 60);
        }""")
        return {"url": page.url, "title": await page.title(), "elements": elements}
    except Exception as e:
        return {"url": page.url, "title": "error", "elements": [], "error": str(e)}


def format_state(state):
    lines = [f"URL: {state['url']}", f"Titulo: {state['title']}", "", "Elementos visibles:"]
    for el in state.get("elements", []):
        parts = []
        if el.get("text"):      parts.append(f'"{el["text"]}"')
        if el.get("testId"):    parts.append(f'[testid={el["testId"]}]')
        if el.get("ariaLabel"): parts.append(f'[aria={el["ariaLabel"]}]')
        lines.append(f"  {el['tag']}  {' '.join(parts)}  @ ({el['x']}, {el['y']})")
    return "\n".join(lines)


# ── Llamada a DeepSeek ────────────────────────────────────────────────────────
def ask_deepseek(state_str, task, step, history):
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages.extend(history[-6:])   # ventana de historial

    user_msg = f"Tarea: {task}\nPaso: {step}\n\n{state_str}\n\n¿Cual es la siguiente accion?"
    messages.append({"role": "user", "content": user_msg})

    resp = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        max_tokens=300,
        temperature=0.1,
    )
    content = resp.choices[0].message.content.strip()
    history.append({"role": "user",      "content": user_msg})
    history.append({"role": "assistant", "content": content})
    return content


def parse_action(raw):
    raw = re.sub(r"^```(?:json)?\s*", "", raw.strip())
    raw = re.sub(r"\s*```$", "", raw)
    try:
        return json.loads(raw)
    except Exception:
        m = re.search(r"\{.*\}", raw, re.DOTALL)
        if m:
            try:
                return json.loads(m.group())
            except Exception:
                pass
    return None


# ── Ejecucion de acciones ─────────────────────────────────────────────────────
async def execute(page, action):
    act = action.get("action", "")

    if act == "click":
        x, y = action.get("x", 0), action.get("y", 0)
        print(f"  → Click: {action.get('desc', f'({x},{y})')}")
        await page.mouse.click(x, y)
        await asyncio.sleep(1.5)

    elif act == "type":
        text = action.get("text", "")
        print(f"  → Escribir: {text[:60]}")
        await page.keyboard.type(text, delay=60)
        await asyncio.sleep(0.5)

    elif act == "key":
        key = action.get("key", "Enter")
        print(f"  → Tecla: {key}")
        await page.keyboard.press(key)
        await asyncio.sleep(1)

    elif act == "scroll":
        direction = action.get("direction", "down")
        delta = action.get("amount", 3) * 300 * (1 if direction == "down" else -1)
        print(f"  → Scroll {direction}")
        await page.mouse.wheel(0, delta)
        await asyncio.sleep(1)

    elif act == "navigate":
        url = action.get("url", "")
        print(f"  → Navegar: {url}")
        await page.goto(url, wait_until="domcontentloaded")
        await asyncio.sleep(2)

    elif act == "wait":
        secs = action.get("seconds", 2)
        print(f"  → Esperar {secs}s — {action.get('reason','')}")
        await asyncio.sleep(secs)

    elif act == "done":
        print(f"\n✓  {action.get('message','Tarea completada.')}")
        return "done"

    elif act == "error":
        print(f"\n✗  Error: {action.get('message','Sin detalle.')}")
        return "error"

    else:
        print(f"  ✗  Accion desconocida: {act}")

    return True


# ── Loop principal ────────────────────────────────────────────────────────────
async def run_bot(task: str):
    print(f"\n{'='*52}")
    print(f" Tarea : {task}")
    print(f" Modelo: {MODEL}  |  Max pasos: {MAX_STEPS}")
    print(f"{'='*52}\n")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False, slow_mo=150)
        ctx     = await browser.new_context(
            viewport={"width": 1280, "height": 800},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
        )
        page = await ctx.new_page()

        print("Abriendo Twitter/X ...")
        await page.goto("https://x.com", wait_until="domcontentloaded")
        await asyncio.sleep(2)

        print("\n⚠️  Inicia sesion en Twitter si todavia no lo hiciste.")
        input("   Presiona Enter cuando estes listo para que el bot empiece...\n")

        history = []

        for step in range(1, MAX_STEPS + 1):
            print(f"\n--- Paso {step}/{MAX_STEPS} ---")

            state     = await get_page_state(page)
            state_str = format_state(state)

            print("Consultando DeepSeek ...")
            try:
                raw = ask_deepseek(state_str, task, step, history)
            except Exception as e:
                print(f"Error API: {e}")
                break

            print(f"Accion: {raw}")

            action = parse_action(raw)
            if not action:
                print("No se pudo parsear la accion, reintentando...")
                continue

            result = await execute(page, action)
            if result in ("done", "error"):
                break

        print("\nBot finalizado. El navegador se cerrara en 8 segundos ...")
        await asyncio.sleep(8)
        await browser.close()


# ── Entrada ───────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("╔════════════════════════════════════════════╗")
    print("║      Twitter AI Bot  ·  DeepSeek           ║")
    print("╚════════════════════════════════════════════╝\n")

    # Verificar que Ollama este corriendo
    import urllib.request
    try:
        urllib.request.urlopen("http://localhost:11434", timeout=3)
    except Exception:
        print("ERROR: Ollama no esta corriendo.")
        print("Abre una terminal y ejecuta:  ollama serve")
        print("Luego vuelve a correr el bot.\n")
        exit(1)

    print("Ejemplos de tareas:")
    print("  • Seguir a todos los que me siguen y yo no sigo")
    print("  • Ir a twitter.com/@usuario y hacer follow")
    print("  • Seguir a los primeros 20 seguidores de @usuario\n")

    task = input("Describe la tarea: ").strip()
    if not task:
        print("Tarea vacia, saliendo.")
        exit(1)

    asyncio.run(run_bot(task))
