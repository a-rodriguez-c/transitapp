# API Documentation - Audio Analysis Service

## Endpoints

### 1. POST /webhook
**Webhook de Twilio para WhatsApp**

Este endpoint recibe mensajes de WhatsApp vía Twilio, procesa audios y envía la respuesta de vuelta al usuario.

**Content-Type:** `application/x-www-form-urlencoded`

**Flujo:**
1. Recibe audio de WhatsApp
2. Descarga y guarda en S3
3. Analiza emociones (ElevenLabs)
4. Transcribe audio (OpenAI Whisper)
5. Envía respuesta por WhatsApp

---

### 2. POST /analyze-audio
**Análisis directo de audio**

Este endpoint recibe audio binario directamente y retorna el análisis completo sin enviar mensajes de WhatsApp.

#### Request

**Method:** `POST`

**Content-Type:** `audio/ogg` (o cualquier formato de audio soportado: mp3, wav, m4a, etc.)

**Body:** Audio binario (raw bytes) - NO base64, enviar el archivo directamente

**Ejemplo con cURL:**
```bash
curl -X POST "https://xxxxx.execute-api.us-east-1.amazonaws.com/analyze-audio" \
  -H "Content-Type: audio/ogg" \
  --data-binary "@audio.ogg"
```

**Ejemplo con Python:**
```python
import requests

url = "https://xxxxx.execute-api.us-east-1.amazonaws.com/analyze-audio"

with open("audio.ogg", "rb") as f:
    audio_data = f.read()

response = requests.post(
    url,
    data=audio_data,
    headers={"Content-Type": "audio/ogg"}
)

print(response.json())
```

**Ejemplo con JavaScript/Node.js:**
```javascript
const fs = require('fs');
const fetch = require('node-fetch');

const url = 'https://xxxxx.execute-api.us-east-1.amazonaws.com/analyze-audio';
const audioBuffer = fs.readFileSync('audio.ogg');

fetch(url, {
  method: 'POST',
  body: audioBuffer,
  headers: {
    'Content-Type': 'audio/ogg'
  }
})
.then(res => res.json())
.then(data => console.log(data));
```

**⚠️ Nota Importante:**
- Envía el archivo de audio **directamente como binario** (raw bytes)
- **NO** codifiques el audio en base64 antes de enviarlo
- API Gateway se encarga automáticamente de la codificación base64 internamente
- El Content-Type debe ser el tipo MIME del audio (audio/ogg, audio/mpeg, etc.)

#### Response

**Status Code:** `200 OK`

**Content-Type:** `application/json`

**Body:**
```json
{
  "status": "success",
  "analysis_id": "550e8400-e29b-41d4-a716-446655440000",
  "message": "📝 *Transcripción de tu audio:*\n\nHola, ¿cómo estás?\n\n🎭 *Análisis de Emociones:*\n\n😊 Alegría: 45.3%\n😌 Calma: 28.7%\n😎 Seguridad: 15.2%",
  "transcription": "Hola, ¿cómo estás?",
  "emotions": {
    "alegría": 0.453,
    "calma": 0.287,
    "seguridad": 0.152,
    "tristeza": 0.045,
    "enojo": 0.023,
    "miedo": 0.015,
    "sorpresa": 0.012,
    "disgusto": 0.008,
    "estrés": 0.003,
    "duda": 0.001,
    "frustración": 0.001
  },
  "s3_key": "direct-analysis/550e8400-e29b-41d4-a716-446655440000.ogg"
}
```

#### Response Fields

| Campo | Tipo | Descripción |
|-------|------|-------------|
| `status` | string | Estado del análisis: "success" o "error" |
| `analysis_id` | string | ID único del análisis (UUID) |
| `message` | string | Mensaje formateado con transcripción y emociones (mismo formato que WhatsApp) |
| `transcription` | string | Texto transcrito del audio |
| `emotions` | object | Diccionario con las 11 emociones detectadas (valores 0-1) |
| `s3_key` | string | Ruta del audio guardado en S3 |

#### Emociones Detectadas

El análisis detecta 11 emociones diferentes:

| Emoción | Emoji | Descripción |
|---------|-------|-------------|
| alegría | 😊 | Felicidad, entusiasmo |
| tristeza | 😢 | Melancolía, desánimo |
| enojo | 😠 | Ira, frustración |
| miedo | 😨 | Temor, ansiedad |
| sorpresa | 😲 | Asombro, impresión |
| disgusto | 🤢 | Repulsión, desagrado |
| estrés | 😰 | Tensión, presión |
| calma | 😌 | Tranquilidad, paz |
| duda | 🤔 | Incertidumbre, indecisión |
| frustración | 😤 | Irritación, impotencia |
| seguridad | 😎 | Confianza, certeza |

#### Error Responses

**400 Bad Request** - No se recibió audio
```json
{
  "message": "No se recibió audio en el body"
}
```

**500 Internal Server Error** - Error en el procesamiento
```json
{
  "message": "Error procesando audio",
  "error": "Descripción del error"
}
```

**500 Internal Server Error** - No se pudo transcribir
```json
{
  "message": "No se pudo transcribir el audio"
}
```

---

## Trazabilidad con LangSmith

Todos los endpoints están instrumentados con LangSmith para observabilidad completa:

**Proyecto:** `whatsapp-audio-transcription`

**Trazas disponibles:**
- `WhatsApp_Audio_Handler` - Handler principal
- `Direct_Audio_Analysis` - Análisis directo
- `Process_Audio_Message` - Procesamiento de mensajes de Twilio
- `Download_Upload_S3` - Operaciones de S3
- `Analyze_Emotions_ElevenLabs` - Análisis de emociones
- `Transcribe_Audio_Whisper` - Transcripción de audio
- `Send_WhatsApp_Response` - Envío de mensajes

Ver trazas en: https://smith.langchain.com

---

## Testing

Usa el script incluido para probar el endpoint:

```bash
./test_analyze_audio.sh audio.ogg https://xxxxx.execute-api.us-east-1.amazonaws.com/analyze-audio
```

---

## Formatos de Audio Soportados

- OGG/Opus (recomendado para WhatsApp)
- MP3
- WAV
- M4A
- FLAC
- WebM

**Nota:** OpenAI Whisper soporta múltiples formatos automáticamente.
