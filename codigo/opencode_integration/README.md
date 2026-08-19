# OpenCode Integration

Control modular de OpenCode desde Python.

## Inicio rápido

```python
from opencode_integration import OpenCodeController

# Crear controlador apuntando al directorio del proyecto
opencode = OpenCodeController(directorio="C:\\mi\\proyecto")

# Iniciar (verifica si ya corre, si no, arranca el servidor)
opencode.iniciar()

# Crear una sesión
sesion = opencode.crear_sesion()

# Trabajar en modo Plan (solo lectura)
opencode.pasar_a_plan(sesion.id)
respuesta = opencode.enviar_prompt(sesion.id, "Analizá la arquitectura actual")
print(respuesta.texto)

# Cambiar a modo Build (puede editar)
opencode.pasar_a_build(sesion.id)
respuesta = opencode.enviar_prompt(sesion.id, "Implementá la solución")
print(respuesta.texto)
```

## API pública

### `OpenCodeController(directorio, puerto, auto_iniciar, log_nivel)`

Crea el controlador.

| Parámetro | Tipo | Default | Descripción |
|-----------|------|---------|-------------|
| `directorio` | str | cwd | Directorio de trabajo del proyecto |
| `puerto` | int | 4097 | Puerto del servidor HTTP |
| `auto_iniciar` | bool | True | Arrancar servidor si no está corriendo |
| `log_nivel` | int | INFO (20) | Nivel de logging (10=DEBUG, 20=INFO, 30=WARNING) |

### Métodos principales

#### `iniciar() -> bool`
Inicia el servidor si no está corriendo. Retorna True si el servidor está disponible.

#### `comprobar() -> EstadoOpenCode`
Retorna el estado actual: proceso vivo, servidor HTTP, directorio, proyecto.

#### `crear_sesion() -> SesionInfo`
Crea una nueva sesión en el proyecto.

#### `listar_sesiones() -> list[SesionInfo]`
Lista todas las sesiones del proyecto.

#### `obtener_sesion(id) -> SesionInfo`
Obtiene el detalle de una sesión.

#### `eliminar_sesion(id) -> bool`
Elimina una sesión.

#### `pasar_a_plan(session_id) -> bool`
Cambia la sesión a modo Plan (solo lectura, no edita código).

#### `pasar_a_build(session_id) -> bool`
Cambia la sesión a modo Build (puede editar código).

#### `cambiar_agente(session_id, agente) -> bool`
Cambia el agente de la sesión (build, plan, general, explore).

#### `enviar_prompt(session_id, prompt, agente, modelo, timeout) -> RespuestaPrompt`
Envía un prompt y espera la respuesta.

#### `listar_agentes() -> list[AgenteInfo]`
Lista los agentes disponibles.

#### `detener()`
Detiene el servidor si fue iniciado por esta instancia.

### `RespuestaPrompt`

Resultado de enviar un prompt:

| Campo | Tipo | Descripción |
|-------|------|-------------|
| `texto` | str | Respuesta de OpenCode |
| `session_id` | str | ID de la sesión |
| `agente` | str | Agente utilizado |
| `tokens_input` | int | Tokens de entrada |
| `tokens_output` | int | Tokens de salida |
| `costo` | float | Costo de la operación |
| `razon_fin` | str | Por qué terminó (stop, etc.) |
| `origen` | str | "api" o "cli" (mecanismo utilizado) |
| `exito` | bool | Si la operación fue exitosa |
| `error` | str | Mensaje de error si falló |

## Arquitectura interna

```
opencode_integration/
├── __init__.py           # Exportaciones públicas
├── config.py             # OpenCodeConfig (dataclass)
├── logger.py             # OpenCodeLogger
├── errors.py             # Excepciones custom
├── state_detector.py     # Detección de estado
├── process_manager.py    # Iniciar/detener servidor
├── api_client.py         # Comunicación HTTP con la API
├── cli_client.py         # Wrapper de opencode run (fallback)
├── session_manager.py    # CRUD de sesiones
├── agent_manager.py      # Cambio plan/build
├── prompt_handler.py     # Envío de prompts
└── controller.py         # Interfaz pública
```

### Estrategia de fallback

1. La API HTTP se intenta primero para cambiar agente/modelo.
2. Para enviar prompts, se usa `opencode run --format json` (CLI) que es más fiable.
3. La capa superior no sabe qué mecanismo se usó internamente.

### Limitaciones conocidas

- El servidor HTTP de OpenCode (SPA) no acepta envío de prompts por HTTP (devuelve HTML). Se usa CLI para eso.
- `opencode run --continue` puede colgarse; se recomienda usar `--session ID`.
- La TUI del usuario no se ve afectada por el servidor HTTP.
- Para que la API funcione, el servidor debe estar en el mismo proyecto que el controlador.
