# Integración del Endpoint /api/chat

## Resumen de Cambios

Se ha integrado un nuevo nodo en la cadena de procesamiento que envía la transcripción del audio al endpoint `/api/chat` para obtener respuestas sobre consultas de tránsito.

## Flujo Actualizado

1. **Recepción del audio** → WhatsApp envía audio vía Twilio
2. **Confirmación inmediata** → Usuario recibe mensaje de confirmación
3. **Análisis de emociones** → ElevenLabs analiza las emociones del audio
4. **Transcripción** → OpenAI Whisper transcribe el audio a texto
5. **🆕 Consulta al Chat API** → La transcripción se envía al endpoint `/api/chat`
6. **Respuesta al usuario** → WhatsApp envía transcripción + emociones + respuesta del chat

## Cambios Técnicos

### 1. Nueva Variable de Entorno

```yaml
CHAT_API_URL: "https://your-chat-api-url.com"
```

**⚠️ IMPORTANTE:** Debes reemplazar `https://your-chat-api-url.com` con la URL real de tu API de chat en `template.yaml`.

### 2. Nueva Función: `_send_to_chat_api()`

**Ubicación:** `app.py` líneas 320-382

**Funcionalidad:**
- Envía la transcripción al endpoint `/api/chat`
- Construye el payload según la especificación del API:
  ```json
  {
    "query": "transcripción del audio",
    "response_format": "text"
  }
  ```
- Guarda la respuesta en S3: `{message_sid}_chat_response.json`
- Maneja errores y timeouts (30 segundos)
- Incluye trazabilidad con LangSmith

### 3. Actualización del Flujo Principal

**Ubicación:** `app.py` líneas 157-163

```python
# NODO 3: Enviar la transcripción al endpoint /api/chat
chat_response = None
if CHAT_API_URL:
    chat_response = _send_to_chat_api(transcription, message_sid)

# NODO 4: Enviar la transcripción, emociones y respuesta del chat
_send_whatsapp_message(from_number, transcription, emotions, chat_response)
```

### 4. Mensaje de WhatsApp Mejorado

**Ubicación:** `app.py` líneas 411-462

El mensaje ahora incluye:
- ✅ Transcripción de la consulta del usuario
- ✅ Respuesta del sistema de chat (si está disponible)
- ✅ Análisis de emociones (top 3)
- ✅ Mensaje de cierre con instrucciones

**Ejemplo de mensaje:**

```
⚖️ *Respuesta de nuestro equipo legal:*

Hemos analizado tu solicitud:

📝 *Tu consulta:*
¿Cuáles son los límites de velocidad en vías rurales Colombia?

💬 *Respuesta del sistema:*
Los límites de velocidad en vías rurales en Colombia son...

🎭 *Análisis de Emociones:*
😎 Seguridad: 45.2%
😌 Calma: 32.1%
🤔 Duda: 22.7%

ℹ️ Si necesitas más información, envíanos otro mensaje de audio.
```

## Estructura del Payload al Chat API

Según la especificación proporcionada:

```json
{
  "query": "¿Cuáles son los límites de velocidad en vías rurales Colombia????",
  "response_format": "text",
  "store_names": []  // Opcional, si no se especifica usa los primeros 4 disponibles
}
```

**Nota:** Actualmente se usa `response_format: "text"`. Si necesitas formato de audio, puedes modificar la línea 341 en `app.py`.

## Archivos Guardados en S3

Para cada mensaje, ahora se guardan:

1. `{message_sid}.ogg` - Audio original
2. `{message_sid}_emotions.json` - Análisis de emociones
3. `{message_sid}_transcription.txt` - Transcripción del audio
4. **🆕** `{message_sid}_chat_response.json` - Respuesta del chat API

## Manejo de Errores

- Si `CHAT_API_URL` no está configurada, el flujo continúa sin llamar al chat API
- Si el chat API falla, se registra el error y el usuario recibe la transcripción sin la respuesta del chat
- Timeout configurado a 30 segundos para evitar bloqueos

## Próximos Pasos

1. **Configurar la URL del Chat API:**
   - Editar `template.yaml` línea 36
   - Reemplazar `https://your-chat-api-url.com` con la URL real

2. **Desplegar los cambios:**
   ```bash
   sam build
   sam deploy
   ```

3. **Verificar logs:**
   ```bash
   sam logs -n WhatsAppWebhookFunction --tail
   ```

## Personalización Adicional

### Usar formato de audio en la respuesta

Si quieres que el chat API devuelva audio en lugar de texto:

```python
# En app.py línea 341, cambiar:
"response_format": "audio",
```

### Especificar stores específicos

Si quieres usar stores específicos:

```python
# En app.py línea 339, agregar:
payload = {
    "query": query,
    "response_format": "text",
    "store_names": ["fileSearchStores/storeley2251-eatimiu7q04u"]
}
```

### Ajustar la extracción de la respuesta

Si la estructura de respuesta del API es diferente, ajustar línea 429 en `app.py`:

```python
# Ejemplo si la respuesta viene en un campo diferente:
answer = chat_response.get('tu_campo_aqui')
```
