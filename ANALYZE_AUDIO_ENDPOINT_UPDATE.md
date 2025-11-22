# Actualización del Endpoint /analyze-audio

## ✅ Cambios Implementados

El endpoint `POST /analyze-audio` ahora ejecuta el **flujo completo de LangGraph**, incluyendo la integración con el Chat API.

---

## 🔄 Flujo Completo del Endpoint

### Antes (❌ Incompleto)
1. Recibir audio binario
2. Análisis de emociones (ElevenLabs)
3. Transcripción (OpenAI Whisper)
4. **FALTABA:** Consulta al Chat API
5. Retornar solo transcripción y emociones

### Ahora (✅ Completo)
1. Recibir audio binario
2. Análisis de emociones (ElevenLabs)
3. Transcripción (OpenAI Whisper)
4. **🆕 Consulta al Chat API** → Recibe audio `.ogg`
5. **🆕 Guarda audio en S3** con URL pública
6. **🆕 Retorna respuesta completa** con URL del audio

---

## 📊 Estructura de Respuesta

### Respuesta Exitosa (200)

```json
{
  "status": "success",
  "analysis_id": "uuid-generado",
  "transcription": "Texto transcrito del audio...",
  "emotions": {
    "calma": 0.45,
    "seguridad": 0.32,
    "duda": 0.23
  },
  "s3_key": "direct-analysis/uuid.ogg",
  "chat_response": {
    "response_text": "La infracción por exceso de velocidad varía según el límite establecido...",
    "citations": [],
    "stores_used": ["fileSearchStores/storeley2251-eatimiu7q04u"],
    "audio_url": "https://whatsapp-audio-163381207543-us-east-1.s3.amazonaws.com/twilio-whatsapp-audios/uuid_chat_response.ogg",
    "audio_s3_key": "twilio-whatsapp-audios/uuid_chat_response.ogg",
    "audio_size": 45678
  }
}
```

### Campos de la Respuesta

| Campo | Tipo | Descripción |
|-------|------|-------------|
| `status` | string | Estado de la operación: "success" |
| `analysis_id` | string | UUID único para este análisis |
| `transcription` | string | Texto transcrito del audio |
| `emotions` | object | Emociones detectadas con sus valores (0-1) |
| `s3_key` | string | Clave S3 del audio original |
| `chat_response` | object | **🆕 Respuesta completa del Chat API** |
| `chat_response.response_text` | string | **🆕 Texto de la respuesta del chat** |
| `chat_response.citations` | array | **🆕 Referencias citadas** |
| `chat_response.stores_used` | array | **🆕 Stores de LangGraph usados** |
| `chat_response.audio_url` | string | **🆕 URL pública del audio de respuesta** (si existe) |
| `chat_response.audio_s3_key` | string | **🆕 Clave S3 del audio de respuesta** (si existe) |
| `chat_response.audio_size` | number | **🆕 Tamaño del audio en bytes** (si existe) |

---

## 🧪 Cómo Probar el Endpoint

### Opción 1: Script de Prueba Python

```bash
python test_analyze_audio_endpoint.py /path/to/audio.ogg
```

El script:
- ✅ Envía el audio al endpoint
- ✅ Muestra la respuesta completa
- ✅ Verifica que todos los campos estén presentes
- ✅ Valida que el flujo de LangGraph se completó

### Opción 2: cURL

```bash
curl -X POST \
  https://3i7vyufm2h.execute-api.us-east-1.amazonaws.com/analyze-audio \
  -H "Content-Type: audio/ogg" \
  --data-binary "@audio.ogg" \
  | jq
```

### Opción 3: Python Requests

```python
import requests

with open('audio.ogg', 'rb') as f:
    audio_bytes = f.read()

response = requests.post(
    'https://3i7vyufm2h.execute-api.us-east-1.amazonaws.com/analyze-audio',
    data=audio_bytes,
    headers={'Content-Type': 'audio/ogg'},
    timeout=60
)

print(response.json())
```

---

## 📝 Logs Esperados

Al ejecutar el endpoint, verás en CloudWatch:

```
DEBUG: isBase64Encoded=True, body_length=12345
Audio recibido: tamaño=12345 bytes
Audio guardado en S3: direct-analysis/uuid.ogg
Emociones detectadas: {'calma': 0.45, 'seguridad': 0.32, 'duda': 0.23}
Transcripción: ¿Cuáles son los límites de velocidad en vías rurales Colombia?

================================================================================
ENVIANDO REQUEST AL CHAT API - MessageSid: uuid
================================================================================

📍 URL: https://unverificative-erlinda-unarguably.ngrok-free.dev/api/chat

📋 Headers:
  Content-Type: application/json

📦 Payload (JSON):
{
  "query": "¿Cuáles son los límites de velocidad en vías rurales Colombia?",
  "response_format": "audio",
  "store_names": [
    "fileSearchStores/storeley2251-eatimiu7q04u"
  ]
}

🔄 Enviando request...

✅ Status Code: 200
⏱️  Tiempo de respuesta: 3.45s
📦 Content-Type: audio/ogg

📥 Audio recibido del Chat API:
  Tamaño: 45678 bytes (44.61 KB)
  Content-Type: audio/ogg

✅ Audio del chat guardado en S3: twilio-whatsapp-audios/uuid_chat_response.ogg
🔗 URL pública del audio: https://whatsapp-audio-163381207543-us-east-1.s3.amazonaws.com/...
================================================================================

✅ Respuesta completa con audio del chat API
```

---

## 🔗 Endpoints Disponibles

| Endpoint | Método | Descripción |
|----------|--------|-------------|
| `/webhook` | POST/ANY | Webhook de Twilio para WhatsApp |
| `/analyze-audio` | POST | **Análisis directo de audio con flujo completo** |

---

## 🎯 Caso de Uso

Este endpoint es útil para:
- **Integración con otras aplicaciones** que necesiten el flujo completo
- **Testing y debugging** del flujo de LangGraph
- **APIs externas** que quieran usar el servicio sin WhatsApp
- **Desarrollo frontend** que necesite consumir el servicio

---

## ⚙️ Configuración Actual

- **Endpoint:** `https://3i7vyufm2h.execute-api.us-east-1.amazonaws.com/analyze-audio`
- **Chat API:** `https://unverificative-erlinda-unarguably.ngrok-free.dev/`
- **Response Format:** `audio` (archivo .ogg)
- **Store:** `fileSearchStores/storeley2251-eatimiu7q04u`
- **Timeout:** 30 segundos (chat API) + 60 segundos (endpoint)

---

## ✅ Estado

**Desplegado:** ✅ 2025-11-22 14:25:25  
**Stack:** sam-app  
**Región:** us-east-1  
**Lambda:** sam-app-WhatsAppWebhookFunction-6pMpxsKoS0hR

**El endpoint ahora retorna la respuesta completa del flujo de LangGraph!** 🚀
