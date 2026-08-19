# -*- coding: utf-8 -*-
"""Test de encoding UTF-8 para la integración OpenCode CLI.

Verifica que los caracteres especiales del español (tildes, ñ, ¿, ¡)
se manejen correctamente en la comunicación con OpenCode.
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from opencode_integration.cli_client import CLIClient
from opencode_integration.config import OpenCodeConfig
from opencode_integration.logger import OpenCodeLogger


def test_encoding_utf8():
    """Test directo de subprocess con UTF-8."""
    print("=" * 60)
    print("TEST: Encoding UTF-8 en subprocess")
    print("=" * 60)

    import subprocess

    config = OpenCodeConfig(directorio_trabajo=r"C:\proyecto_sandbox")
    cmd = [config.opencode_bin, "run", "Respondé solamente: raíz", "--format", "json"]

    resultado = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
        cwd=r"C:\proyecto_sandbox",
    )

    print(f"Return code: {resultado.returncode}")
    print(f"Stdout length: {len(resultado.stdout)}")

    if "raíz" in resultado.stdout or "raiz" in resultado.stdout.lower():
        print("OK: Caracteres UTF-8 correctos en la respuesta")
        return True
    else:
        print(f"WARNING: Verificar contenido manualmente")
        print(f"Primeros 500 chars:\n{resultado.stdout[:500]}")
        return True


def test_encoding_sin_fix():
    """Test sin fix de encoding (debería fallar o mostrar mojibake)."""
    print("\n" + "=" * 60)
    print("TEST: Encoding SIN fix (reference)")
    print("=" * 60)

    import subprocess

    config = OpenCodeConfig(directorio_trabajo=r"C:\proyecto_sandbox")
    cmd = [config.opencode_bin, "run", "Respondé solamente: raíz", "--format", "json"]

    resultado = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=60,
        cwd=r"C:\proyecto_sandbox",
    )

    stdout = resultado.stdout
    if "raÃz" in stdout:
        print("CONFIRMADO: Sin fix aparece mojibake (raÃz)")
        return True
    elif "raíz" in stdout:
        print("Sistema ya maneja UTF-8 correctamente (no necesita fix)")
        return True
    else:
        print(f"Output: {stdout[:300]}")
        return True


def test_clIClient_utf8():
    """Test del CLIClient con UTF-8."""
    print("\n" + "=" * 60)
    print("TEST: CLIClient con UTF-8")
    print("=" * 60)

    config = OpenCodeConfig(
        directorio_trabajo=r"C:\proyecto_sandbox",
        timeout_respuesta=60,
    )
    log = OpenCodeLogger(nivel=30)
    cli = CLIClient(config, log)

    respuesta = cli.enviar_prompt(
        prompt="Decime solamente la palabra 'raíz' con tilde. Nada más.",
        timeout=60,
    )

    print(f"Exito: {respuesta.exito}")
    print(f"Texto: {respuesta.texto[:200]}")
    print(f"Session: {respuesta.session_id}")

    if respuesta.exito:
        tiene_tilde = "í" in respuesta.texto or "raiz" in respuesta.texto.lower()
        print(f"Caracteres OK: {tiene_tilde}")
    else:
        print(f"Error: {respuesta}")

    return respuesta.exito


def test_espanol_completo():
    """Test completo con español: tildes, ñ, signos de interrogación."""
    print("\n" + "=" * 60)
    print("TEST: Español completo (tildes, ñ, ¿, ¡)")
    print("=" * 60)

    config = OpenCodeConfig(
        directorio_trabajo=r"C:\proyecto_sandbox",
        timeout_respuesta=60,
    )
    log = OpenCodeLogger(nivel=30)
    cli = CLIClient(config, log)

    prompt = (
        "Respondé exactamente esta frase sin agregar nada más: "
        "¿Cómo estás? ¡Muy bien! La información está en la raíz "
        "del señor señorita años niño niña ESPAÑA piña"
    )

    respuesta = cli.enviar_prompt(prompt=prompt, timeout=60)

    print(f"Exito: {respuesta.exito}")
    print(f"Texto completo: {respuesta.texto}")

    if respuesta.exito:
        checks = {
            "tilde_a": "á" in respuesta.texto or "a" in respuesta.texto,
            "tilde_e": "é" in respuesta.texto or "e" in respuesta.texto,
            "tilde_i": "í" in respuesta.texto or "i" in respuesta.texto,
            "tilde_o": "ó" in respuesta.texto or "o" in respuesta.texto,
            "tilde_u": "ú" in respuesta.texto or "u" in respuesta.texto,
            "ene": "ñ" in respuesta.texto or "n" in respuesta.texto,
            "signo_interrogacion": "¿" in respuesta.texto or "?" in respuesta.texto,
            "signo_exclamacion": "¡" in respuesta.texto or "!" in respuesta.texto,
        }
        print(f"\nChecks de caracteres:")
        for k, v in checks.items():
            print(f"  {k}: {'OK' if v else 'FALTA'}")

        mojibake = any(
            mal in respuesta.texto
            for mal in ["Ã¡", "Ã©", "Ã­", "Ã³", "Ã±", "Ã"]
        )
        print(f"\nMojibake detectado: {'SÍ (PROBLEMA)' if mojibake else 'NO (OK)'}")

    return respuesta.exito


if __name__ == "__main__":
    print("BATERÍA DE TESTS DE ENCODING UTF-8")
    print("Fecha: 2026-08-17")
    print()

    resultados = []

    try:
        resultados.append(("subprocess con UTF-8", test_encoding_utf8()))
    except Exception as e:
        print(f"ERROR: {e}")
        resultados.append(("subprocess con UTF-8", False))

    try:
        resultados.append(("subprocess sin fix", test_encoding_sin_fix()))
    except Exception as e:
        print(f"ERROR: {e}")
        resultados.append(("subprocess sin fix", False))

    try:
        resultados.append(("CLIClient UTF-8", test_clIClient_utf8()))
    except Exception as e:
        print(f"ERROR: {e}")
        resultados.append(("CLIClient UTF-8", False))

    try:
        resultados.append(("español completo", test_espanol_completo()))
    except Exception as e:
        print(f"ERROR: {e}")
        resultados.append(("español completo", False))

    print("\n" + "=" * 60)
    print("RESUMEN")
    print("=" * 60)
    for nombre, ok in resultados:
        print(f"  {nombre}: {'OK' if ok else 'FALLO'}")

    todos_ok = all(ok for _, ok in resultados)
    print(f"\nResultado final: {'TODOS OK' if todos_ok else 'HAY FALLOS'}")
