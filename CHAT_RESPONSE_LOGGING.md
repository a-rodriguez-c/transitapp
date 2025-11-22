# Logs Detallados y Respuesta del Chat API

## ✅ Cambios Implementados

Se han agregado logs detallados de la respuesta del Chat API y se ha modificado el mensaje de WhatsApp para incluir el texto de respuesta junto con el audio.

---

## 📊 Logs Detallados en `_send_to_chat_api()`

### Información Loggeada

```
📥 Respuesta del Chat API:
{
  "response_text": "La infracción por exceso de velocidad...",
  "citations": [],
  "stores_used": ["fileSearchStores/storeley2251-eatimiu7q04u"],
  "audio_base64": "UklGRi4..."
}

📋 DETALLES DE LA RESPUESTA:
  📝 Texto de respuesta: 456 caracteres
     Primeros 200 chars: La infracción por exceso de velocidad varía según el límite establecido...
  📚 Citations: 0 items
  🗄️  Stores usados: ['fileSearchStores/storeley2251-eatimiu7q04u']
  🎵 Audio base64: SÍ
     Tamaño base64: 12345 caracteres

📥 Audio decodificado de base64:
  Tamaño: 45678 bytes (44.61 KB)

✅ Audio del chat guardado en S3: twilio-whatsapp-audios/MM123_chat_response.ogg
🔗 URL pública del audio: https://whatsapp-audio-163381207543-us-east-1.s3.amazonaws.com/...

✅ RESPUESTA COMPLETA A RETORNAR:
{
  "audio_url": "https://whatsapp-audio-163381207543-us-east-1.s3.amazonaws.com/...",
  "s3_key": "twilio-whatsapp-audios/MM123_chat_response.ogg",
  "audio_size": 45678,
  "response_text": "La infracción por exceso de velocidad...",
  "citations": [],
  "stores_used": ["fileSearchStores/storeley2251-eatimiu7q04u"]
}
```

---

## 📱 Mensaje de WhatsApp Actualizado

### Caso 1: Con Audio + Texto

El usuario recibe:

```
🎙️ *Respuesta de nuestro equipo legal:*

La infracción por exceso de velocidad varía según el límite establecido y la cantidad excedida. El Artículo 106 y 107 de la Ley 769 de 2002, modificados por la Ley 2251 de 2022, establecen los límites de velocidad en vías urbanas (máx. 50 km/h, 30 km/h en zonas escolares/residenciales) y carreteras nacionales/departamentales (máx. 90 km/h, 120 km/h en doble calzada sin pasos peatonales).

Exceder estos límites constituye una infracción. Por ejemplo, exceder el límite entre 20 y 30 km/h corresponde al código C02, con una multa de 15 UVB según la Circular 20254000000017/2025. Para conocer el valor exacto en pesos y la infracción específica, consulta el SIMIT (https://www.fcm.org.co/simit).

🔊 *Escucha la respuesta completa en el audio adjunto*

[🔊 Audio adjunto]
```

**Límites:**
- Texto de respuesta: máximo 1000 caracteres
- Si es más largo, se trunca con "..."

### Caso 2: Solo Texto (sin audio)

El usuario recibe:

```
💬 *Respuesta de nuestro equipo legal:*

La infracción por exceso de velocidad varía según el límite establecido y la cantidad excedida. El Artículo 106 y 107 de la Ley 769 de 2002, modificados por la Ley 2251 de 2022, establecen los límites de velocidad en vías urbanas (máx. 50 km/h, 30 km/h en zonas escolares/residenciales) y carreteras nacionales/departamentales (máx. 90 km/h, 120 km/h en doble calzada sin pasos peatonales).

Exceder estos límites constituye una infracción. Por ejemplo, exceder el límite entre 20 y 30 km/h corresponde al código C02, con una multa de 15 UVB según la Circular 20254000000017/2025. Para conocer el valor exacto en pesos y la infracción específica, consulta el SIMIT (https://www.fcm.org.co/simit).
```

**Límites:**
- Texto de respuesta: máximo 1400 caracteres
- Si es más largo, se trunca con "..."

### Caso 3: Fallback (sin respuesta del chat)

El usuario recibe:

```
📝 *Tu consulta:*
[Transcripción del audio del usuario...]

🎭 *Emociones:*
😌 Calma: 45.3%
😎 Seguridad: 32.1%
🤔 Duda: 22.6%
```

---

## 🔍 Campos Loggeados

| Campo | Descripción | Ejemplo |
|-------|-------------|---------|
| `response_text` | Texto de la respuesta del chat | "La infracción por exceso..." |
| `citations` | Referencias citadas | `[]` |
| `stores_used` | Stores de LangGraph usados | `["fileSearchStores/..."]` |
| `audio_base64` | Audio en base64 (si existe) | `"UklGRi4..."` |
| `audio_url` | URL pública del audio en S3 | `"https://..."` |
| `s3_key` | Clave del audio en S3 | `"twilio-whatsapp-audios/..."` |
| `audio_size` | Tamaño del audio en bytes | `45678` |

---

## 📝 Ejemplo de Logs Completos

```
================================================================================
ENVIANDO REQUEST AL CHAT API - MessageSid: MM2be2e7dc3062...
================================================================================

📍 URL: https://unverificative-erlinda-unarguably.ngrok-free.dev/api/chat

📋 Headers:
  Content-Type: application/json

📦 Payload (JSON):
{
  "query": "¿Cuál es la multa por exceso de velocidad?",
  "response_format": "audio",
  "store_names": [
    "fileSearchStores/storeley2251-eatimiu7q04u"
  ]
}

🔧 Comando cURL equivalente:
curl --location 'https://unverificative-erlinda-unarguably.ngrok-free.dev/api/chat' \
--header 'Content-Type: application/json' \
--data '{"query": "¿Cuál es la multa por exceso de velocidad?", "response_format": "audio", "store_names": [...]}'

🔄 Enviando request...

✅ Status Code: 200
⏱️  Tiempo de respuesta: 3.45s
📦 Content-Type: application/json

📥 Respuesta del Chat API:
{
  "response_text": "La infracción por exceso de velocidad varía según el límite establecido...",
  "citations": [],
  "stores_used": [
    "fileSearchStores/storeley2251-eatimiu7q04u"
  ],
  "audio_base64": "UklGRi4..."
}

📋 DETALLES DE LA RESPUESTA:
  📝 Texto de respuesta: 456 caracteres
     Primeros 200 chars: La infracción por exceso de velocidad varía según el límite establecido...
  📚 Citations: 0 items
  🗄️  Stores usados: ['fileSearchStores/storeley2251-eatimiu7q04u']
  🎵 Audio base64: SÍ
     Tamaño base64: 12345 caracteres
================================================================================

📥 Audio decodificado de base64:
  Tamaño: 45678 bytes (44.61 KB)

✅ Audio del chat guardado en S3: twilio-whatsapp-audios/MM2be2e7dc3062_chat_response.ogg
🔗 URL pública del audio: https://whatsapp-audio-163381207543-us-east-1.s3.amazonaws.com/...
================================================================================

✅ RESPUESTA COMPLETA A RETORNAR:
{
  "audio_url": "https://whatsapp-audio-163381207543-us-east-1.s3.amazonaws.com/...",
  "s3_key": "twilio-whatsapp-audios/MM2be2e7dc3062_chat_response.ogg",
  "audio_size": 45678,
  "response_text": "La infracción por exceso de velocidad varía según el límite establecido...",
  "citations": [],
  "stores_used": [
    "fileSearchStores/storeley2251-eatimiu7q04u"
  ]
}
================================================================================

Enviando audio del chat API por WhatsApp a whatsapp:+573118030925...
✅ Audio enviado exitosamente. SID: SM456def...
   Audio URL: https://whatsapp-audio-163381207543-us-east-1.s3.amazonaws.com/...
   Texto incluido: 456 caracteres
```

---

## 🎯 Beneficios

1. **Logs detallados** → Fácil debugging y monitoreo
2. **Texto + Audio** → Usuario recibe respuesta completa
3. **Límites de caracteres** → No excede límite de WhatsApp (1600 chars)
4. **Fallback robusto** → Funciona con o sin audio/texto

---

## ✅ Estado

**Desplegado:** ✅ 2025-11-22 14:38:20  
**Stack:** sam-app  
**Región:** us-east-1  
**Lambda:** sam-app-WhatsAppWebhookFunction-6pMpxsKoS0hR

**El sistema ahora loggea toda la respuesta del Chat API y la incluye en el mensaje de WhatsApp!** 🚀
