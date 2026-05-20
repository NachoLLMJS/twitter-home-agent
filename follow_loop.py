#!/usr/bin/env python3
"""
Follow Loop Bot - Home Feed Edition
- Va a x.com/home y recoge los perfiles de los autores de tweets
- Visita cada perfil y hace Follow
- 10 follows por ronda, espera 15 min, repite infinitamente
"""

import asyncio
import os
from datetime import datetime
from dotenv import load_dotenv
from playwright.async_api import async_playwright

load_dotenv()

# ── Configuracion ─────────────────────────────────────────────────────────────
URL               = "https://x.com/home"
FOLLOWS_POR_RONDA = 10
ESPERA_MINUTOS    = 15
# ──────────────────────────────────────────────────────────────────────────────


def ts():
    return datetime.now().strftime("%H:%M:%S")


# ── Recopilar perfiles del home feed ─────────────────────────────────────────
async def recopilar_perfiles(page, objetivo):
    """Scrollea el home feed y recoge URLs unicas de autores de tweets."""
    perfiles = []
    vistos   = set()
    intentos = 0
    max_intentos = 20

    while len(perfiles) < objetivo and intentos < max_intentos:
        links = await page.evaluate("""() => {
            const result = [];
            const tweets = document.querySelectorAll('[data-testid="tweet"]');
            tweets.forEach(tweet => {
                // El primer enlace dentro de User-Name apunta al perfil del autor
                const a = tweet.querySelector('[data-testid="User-Name"] a[href^="/"]');
                if (a) {
                    const href = a.getAttribute('href');
                    // Solo hrefs tipo "/usuario" (sin /status/ ni subrutas)
                    if (href && !href.includes('/status/') && !href.includes('/i/') && href.split('/').length === 2) {
                        result.push(href);
                    }
                }
            });
            return result;
        }""")

        for link in links:
            if link not in vistos:
                vistos.add(link)
                perfiles.append(link)

        print(f"  [{ts()}] {len(perfiles)} perfiles encontrados...")

        if len(perfiles) < objetivo:
            await page.mouse.wheel(0, 900)
            await asyncio.sleep(2)
            intentos += 1

    return perfiles[:objetivo]


# ── Hacer Follow desde el perfil del usuario ─────────────────────────────────
async def follow_desde_perfil(page, profile_href):
    """Navega al perfil y hace click en Follow. Devuelve True si siguio."""
    url = f"https://x.com{profile_href}"
    try:
        await page.goto(url, wait_until="domcontentloaded")
        await asyncio.sleep(3)

        # Buscar boton Follow por data-testid
        follow_btn = await page.query_selector('[data-testid="follow"]')

        if not follow_btn:
            # Fallback: buscar por texto
            buttons = await page.query_selector_all('button')
            for btn in buttons:
                try:
                    text = (await btn.inner_text()).strip().lower()
                    if text in ("follow", "seguir"):
                        follow_btn = btn
                        break
                except Exception:
                    pass

        if not follow_btn:
            # Ya seguido, perfil propio, o sin boton visible
            print(f"  [{ts()}] Sin boton Follow en: {profile_href}")
            return False

        await follow_btn.scroll_into_view_if_needed()
        await asyncio.sleep(0.4)
        await follow_btn.click()
        await asyncio.sleep(2)
        print(f"  [{ts()}] Seguido: {profile_href}")
        return True

    except Exception as e:
        print(f"  [{ts()}] Error en {profile_href}: {e}")
        return False


# ── Ronda de follows ──────────────────────────────────────────────────────────
async def follow_batch(page):
    seguidos = 0

    print(f"  [{ts()}] Cargando home feed...")
    await page.goto(URL, wait_until="domcontentloaded")
    await asyncio.sleep(4)

    # Recopilar el doble de perfiles por si algunos ya estan seguidos
    perfiles = await recopilar_perfiles(page, FOLLOWS_POR_RONDA * 2)

    if not perfiles:
        print(f"  [{ts()}] No se encontraron perfiles en el feed.")
        return 0

    print(f"  [{ts()}] {len(perfiles)} perfiles recopilados. Empezando follows...")

    for perfil in perfiles:
        if seguidos >= FOLLOWS_POR_RONDA:
            break

        exito = await follow_desde_perfil(page, perfil)
        if exito:
            seguidos += 1
            print(f"  [{ts()}] ({seguidos}/{FOLLOWS_POR_RONDA}) follows completados")

        await asyncio.sleep(2)

    return seguidos


# ── Cuenta regresiva ──────────────────────────────────────────────────────────
async def countdown(minutos):
    total = minutos * 60
    for remaining in range(total, 0, -30):
        m, s = divmod(remaining, 60)
        print(f"  Proxima ronda en: {m:02d}:{s:02d}    ", end="\r")
        await asyncio.sleep(min(30, remaining))
    print(" " * 40, end="\r")


# ── Main ──────────────────────────────────────────────────────────────────────
async def main():
    print("╔══════════════════════════════════════════════╗")
    print("║   Twitter Follow Bot  ·  Home Feed Edition   ║")
    print(f"║  {FOLLOWS_POR_RONDA} follows · {ESPERA_MINUTOS} min espera · bucle infinito  ║")
    print("╚══════════════════════════════════════════════╝\n")

    async with async_playwright() as p:
        print("Conectando con Chrome...")
        try:
            browser = await p.chromium.connect_over_cdp("http://localhost:9222")
        except Exception:
            print("\nERROR: No se pudo conectar a Chrome.")
            print("Primero abre ABRIR_CHROME.bat, inicia sesion en Twitter,")
            print("y luego vuelve a correr este bot.\n")
            return

        ctx  = browser.contexts[0] if browser.contexts else await browser.new_context()
        page = ctx.pages[0] if ctx.pages else await ctx.new_page()
        print("Conectado!\n")

        ronda = 1
        while True:
            print(f"\n{'─'*52}")
            print(f"  RONDA {ronda}   [{ts()}]")
            print(f"{'─'*52}")

            count = await follow_batch(page)

            print(f"\n  ✓ {count} follow(s) en ronda {ronda}.")
            print(f"  Esperando {ESPERA_MINUTOS} minutos...\n")
            await countdown(ESPERA_MINUTOS)
            ronda += 1


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\nBot detenido. Hasta luego!")
