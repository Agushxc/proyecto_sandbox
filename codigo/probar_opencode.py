import sys


sys.path.insert(0, r"C:\proyecto_sandbox\codigo")


from opencode_integration import OpenCodeController


oc = OpenCodeController(
    directorio=r"C:\proyecto_sandbox"
)


print("Servidor:", oc.iniciar())


sesion = oc.crear_sesion()
print("Sesión:", sesion.id)


print("Plan:", oc.pasar_a_plan(sesion.id))


respuesta = oc.enviar_prompt(
    sesion.id,
    "Decime solamente qué archivos y carpetas hay en la raíz "
    "de este proyecto. No modifiques nada."
)


print("\n--- RESPUESTA ---")
print(respuesta.texto)
