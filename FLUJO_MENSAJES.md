# Flujo de Mensajes - WhatsApp Audio Analysis

## Secuencia de Respuestas

Cuando un usuario envía un audio por WhatsApp, el sistema responde con **DOS mensajes**:

---

### **MENSAJE 1: Confirmación Inmediata** ⚡

**Timing:** Enviado inmediatamente al recibir el audio (< 1 segundo)

**Contenido:**
```
✅ Hemos recibido tu audio. Estamos validando con nuestros abogados para apoyarte en esa solicitud. Te responderemos en breve.
```

**Propósito:**
- Confirmar recepción del audio
- Informar que se está procesando
- Dar contexto de que el equipo legal está revisando

---

### **MENSAJE 2: Análisis Completo** 📊

**Timing:** Enviado después de completar el análisis (5-15 segundos)

**Contenido:**
```
⚖️ *Respuesta de nuestro equipo legal:*

Hemos analizado tu solicitud:

📝 *Transcripción:*
[Texto transcrito del audio]

🎭 *Análisis de Emociones:*

😊 Alegría: 45.3%
😌 Calma: 28.7%
😎 Seguridad: 15.2%
```

**Componentes:**
1. **Header legal** - Contexto de respuesta del equipo
2. **Transcripción** - Texto exacto del audio
3. **Análisis emocional** - Top 3 emociones detectadas

---

## Flujo Técnico Completo

```
┌─────────────────────────────────────────────────────────────────┐
│  Usuario envía audio por WhatsApp                               │
└────────────────────┬────────────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────────────┐
│  Lambda recibe webhook de Twilio                                │
│  - Parsea datos del mensaje                                     │
│  - Extrae MediaUrl0 y número del usuario                        │
└────────────────────┬────────────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────────────┐
│  Descarga audio desde Twilio                                    │
│  - Autenticación con SID y Auth Token                           │
│  - Guarda en S3: twilio-whatsapp-audios/{MessageSid}.ogg       │
└────────────────────┬────────────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────────────┐
│  ⚡ MENSAJE 1: Confirmación Inmediata                           │
│  "✅ Hemos recibido tu audio. Estamos validando con nuestros    │
│   abogados para apoyarte en esa solicitud..."                   │
└────────────────────┬────────────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────────────┐
│  NODO 1: Análisis de Emociones (ElevenLabs)                    │
│  - Detecta 11 emociones diferentes                              │
│  - Guarda resultado en S3 como JSON                             │
│  - Fallback si API no disponible                                │
└────────────────────┬────────────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────────────┐
│  NODO 2: Transcripción (OpenAI Whisper)                        │
│  - Convierte audio a texto en español                           │
│  - Guarda transcripción en S3 como TXT                          │
└────────────────────┬────────────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────────────┐
│  📊 MENSAJE 2: Análisis Completo                               │
│  "⚖️ Respuesta de nuestro equipo legal:                        │
│   📝 Transcripción: [texto]                                     │
│   🎭 Análisis de Emociones: [top 3]"                           │
└─────────────────────────────────────────────────────────────────┘
```

---

## Trazabilidad en LangSmith

Cada paso está instrumentado para observabilidad completa:

| Traza | Tipo | Descripción |
|-------|------|-------------|
| `WhatsApp_Audio_Handler` | chain | Handler principal |
| `Process_Audio_Message` | chain | Procesamiento completo |
| `Download_Upload_S3` | tool | Descarga y upload |
| `Send_Immediate_Confirmation` | tool | Mensaje 1 (inmediato) |
| `Analyze_Emotions_ElevenLabs` | llm | Análisis emocional |
| `Transcribe_Audio_Whisper` | llm | Transcripción |
| `Send_WhatsApp_Response` | tool | Mensaje 2 (análisis) |

---

## Ejemplo de Conversación

**Usuario:** 🎤 *[Envía audio: "Hola, necesito ayuda con un contrato laboral"]*

**Bot (1 segundo después):**
```
✅ Hemos recibido tu audio. Estamos validando con nuestros abogados 
para apoyarte en esa solicitud. Te responderemos en breve.
```

**Bot (10 segundos después):**
```
⚖️ *Respuesta de nuestro equipo legal:*

Hemos analizado tu solicitud:

📝 *Transcripción:*
Hola, necesito ayuda con un contrato laboral

🎭 *Análisis de Emociones:*

😰 Estrés: 42.5%
🤔 Duda: 31.8%
😌 Calma: 18.3%
```

---

## Ventajas del Flujo de Dos Mensajes

1. **Feedback inmediato** - El usuario sabe que su mensaje fue recibido
2. **Expectativa clara** - Se informa que hay un proceso en curso
3. **Contexto profesional** - Se presenta como respuesta del equipo legal
4. **Análisis completo** - Se entrega transcripción + emociones
5. **Trazabilidad** - Todo el flujo está monitoreado en LangSmith

---

## Configuración

**Variables de entorno requeridas:**
- `TWILIO_ACCOUNT_SID`
- `TWILIO_AUTH_TOKEN`
- `TWILIO_WHATSAPP_NUMBER`
- `OPENAI_API_KEY`
- `ELEVENLABS_API_KEY`
- `LANGCHAIN_API_KEY`
- `AUDIO_BUCKET`

**Webhook URL:**
```
https://3i7vyufm2h.execute-api.us-east-1.amazonaws.com/webhook
```
