# Integración de Respuesta de Audio del Chat API

## ✅ Implementación Completada

Se ha modificado el sistema para recibir un archivo de audio `.ogg` del endpoint `/api/chat`, guardarlo en S3 y enviarlo al usuario por WhatsApp.

---

## 🔄 Flujo Actualizado

1. **Usuario envía audio** → WhatsApp vía Twilio
2. **Análisis de emociones** → ElevenLabs procesa el audio
3. **Transcripción** → OpenAI Whisper convierte audio a texto
4. **🆕 Consulta al Chat API** → Envía transcripción y recibe **audio .ogg**
5. **🆕 Guarda audio en S3** → Almacena el audio de respuesta
6. **🆕 Envía audio por WhatsApp** → Usuario recibe audio de respuesta

---

## 📝 Cambios Técnicos Implementados

### 1. Modificación de `_send_to_chat_api()`

**Ubicación:** `app.py` líneas 517-565

**Cambios:**
- ✅ Maneja respuesta como **binario** (audio) en lugar de JSON
- ✅ Extrae los bytes del audio de `response.content`
- ✅ Guarda el audio en S3 con clave: `twilio-whatsapp-audios/{message_sid}_chat_response.ogg`
- ✅ Genera URL presignada (válida 1 hora) para acceso público
- ✅ Retorna diccionario con `audio_url`, `s3_key` y `audio_size`

**Logs agregados:**
```python
print(f"\n✅ Status Code: {response.status_code}")
print(f"⏱️  Tiempo de respuesta: {response.elapsed.total_seconds():.2f}s")
print(f"📦 Content-Type: {response.headers.get('Content-Type', 'N/A')}")

print(f"\n📥 Audio recibido del Chat API:")
print(f"  Tamaño: {audio_size} bytes ({audio_size / 1024:.2f} KB)")
print(f"  Content-Type: {response.headers.get('Content-Type', 'audio/ogg')}")

print(f"✅ Audio del chat guardado en S3: {chat_audio_key}")
print(f"🔗 URL del audio: {audio_url[:100]}...")
```

**Retorno:**
```python
{
    "audio_url": "https://s3.amazonaws.com/...",  # URL presignada
    "s3_key": "twilio-whatsapp-audios/{message_sid}_chat_response.ogg",
    "audio_size": 12345  # bytes
}
```

### 2. Modificación de `_send_whatsapp_message()`

**Ubicación:** `app.py` líneas 604-621

**Cambios:**
- ✅ Detecta si `chat_response` contiene `audio_url`
- ✅ Si hay audio, envía mensaje con **media adjunto** usando `media_url`
- ✅ Si no hay audio, envía mensaje de texto como antes

**Lógica:**
```python
if chat_response and isinstance(chat_response, dict) and chat_response.get('audio_url'):
    # Enviar mensaje con audio adjunto
    twilio_message = twilio_client.messages.create(
        from_=TWILIO_WHATSAPP_NUMBER,
        body="🎙️ *Respuesta de nuestro equipo legal:*\n\nAquí está la respuesta a tu consulta en audio:",
        media_url=[audio_url],  # URL del audio en S3
        to=to_number
    )
```

---

## 📊 Ejemplo de Logs

Cuando un usuario envía un audio, verás en los logs:

```
================================================================================
ENVIANDO REQUEST AL CHAT API - MessageSid: MM123abc...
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

🔧 Comando cURL equivalente:
curl --location 'https://unverificative-erlinda-unarguably.ngrok-free.dev/api/chat' \
--header 'Content-Type: application/json' \
--data '{"query": "...", "response_format": "audio", "store_names": [...]}'

🔄 Enviando request...

✅ Status Code: 200
⏱️  Tiempo de respuesta: 3.45s
📦 Content-Type: audio/ogg

📥 Audio recibido del Chat API:
  Tamaño: 45678 bytes (44.61 KB)
  Content-Type: audio/ogg

✅ Audio del chat guardado en S3: twilio-whatsapp-audios/MM123abc_chat_response.ogg
🔗 URL del audio: https://whatsapp-audio-163381207543-us-east-1.s3.amazonaws.com/...
================================================================================

Enviando audio del chat API por WhatsApp a whatsapp:+573118030925...
✅ Audio enviado exitosamente. SID: SM456def...
   Audio URL: https://whatsapp-audio-163381207543-us-east-1.s3.amazonaws.com/...
```

---

## 🗂️ Archivos en S3

Para cada mensaje con respuesta de audio, se guardan:

1. `{message_sid}.ogg` - Audio original del usuario
2. `{message_sid}_emotions.json` - Análisis de emociones
3. `{message_sid}_transcription.txt` - Transcripción del audio
4. **🆕** `{message_sid}_chat_response.ogg` - **Audio de respuesta del chat API**

---

## 🔐 Seguridad

- Las URLs presignadas de S3 son válidas por **1 hora**
- Después de 1 hora, el enlace expira automáticamente
- El audio permanece en S3 para auditoría

---

## 🧪 Prueba del Sistema

### Paso 1: Enviar audio por WhatsApp
Envía un mensaje de audio al número de WhatsApp configurado con una pregunta sobre tránsito.

### Paso 2: Observar logs
```bash
aws logs tail /aws/lambda/sam-app-WhatsAppWebhookFunction-6pMpxsKoS0hR --follow --profile VIPSO
```

### Paso 3: Verificar respuesta
El usuario recibirá:
- Un mensaje de texto: "🎙️ *Respuesta de nuestro equipo legal:* ..."
- Un audio adjunto con la respuesta del sistema

---

## 📱 Mensaje de WhatsApp

El usuario recibe:

```
🎙️ *Respuesta de nuestro equipo legal:*

Aquí está la respuesta a tu consulta en audio:

[🔊 Audio adjunto]
```

---

## ⚙️ Configuración Actual

- **Chat API URL:** `https://unverificative-erlinda-unarguably.ngrok-free.dev/`
- **Endpoint:** `/api/chat`
- **Response Format:** `audio`
- **Store:** `fileSearchStores/storeley2251-eatimiu7q04u`
- **Timeout:** 30 segundos

---

## 🔧 Personalización

### Cambiar el tiempo de expiración de la URL

En `app.py` línea 548-552:
```python
audio_url = s3.generate_presigned_url(
    'get_object',
    Params={'Bucket': AUDIO_BUCKET, 'Key': chat_audio_key},
    ExpiresIn=3600  # Cambiar a 7200 para 2 horas, etc.
)
```

### Cambiar el mensaje de WhatsApp

En `app.py` línea 614:
```python
body="🎙️ *Tu mensaje personalizado aquí*",
```

---

## ✅ Estado

**Desplegado:** ✅ 2025-11-22 14:11:56  
**Stack:** sam-app  
**Región:** us-east-1  
**Lambda:** sam-app-WhatsAppWebhookFunction-6pMpxsKoS0hR

**Listo para usar!** 🚀
