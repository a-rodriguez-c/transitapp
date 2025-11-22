# Integración de ElevenLabs Text-to-Speech

## ✅ Funcionalidad Implementada

El sistema ahora convierte automáticamente el texto de respuesta del Chat API en audio usando **ElevenLabs Text-to-Speech** cuando no se recibe audio en la respuesta.

---

## 🔄 Flujo Actualizado

### Antes (❌ Solo texto cuando no hay audio)

1. Usuario envía audio por WhatsApp
2. Sistema transcribe y consulta Chat API
3. **Si no hay audio:** Usuario recibe solo texto
4. **Si hay audio:** Usuario recibe audio

### Ahora (✅ Siempre audio)

1. Usuario envía audio por WhatsApp
2. Sistema transcribe y consulta Chat API
3. **Si hay audio en respuesta:** Usuario recibe ese audio
4. **Si NO hay audio:** Sistema genera audio con ElevenLabs TTS
5. **Usuario SIEMPRE recibe audio** 🎙️

---

## 🎙️ Configuración de ElevenLabs TTS

### Voz Utilizada

- **Voz:** Rachel (ID: `21m00Tcm4TlvDq8ikWAM`)
- **Tipo:** Voz femenina profesional
- **Idioma:** Multilingüe (soporta español)

### Modelo y Calidad

- **Modelo:** `eleven_multilingual_v2`
- **Formato:** MP3
- **Calidad:** 44.1kHz, 128kbps
- **Tamaño promedio:** ~50-100 KB por respuesta

### 🆕 Procesamiento en Chunks

El sistema ahora divide el texto en **chunks cortos** para mejor calidad:

- **Tamaño máximo por chunk:** 500 caracteres
- **División:** Por oraciones (respeta puntos, signos de interrogación y exclamación)
- **Procesamiento:** Cada chunk se convierte a audio independientemente
- **Concatenación:** Los audios se unen en un solo archivo MP3

**Beneficios:**
- ✅ Mejor calidad de audio (chunks cortos = mejor pronunciación)
- ✅ Mayor velocidad (procesamiento paralelo potencial)
- ✅ Manejo robusto de errores (si falla un chunk, continúa con los demás)
- ✅ Usa TODO el texto de respuesta del Chat API

### Voces Disponibles

Puedes cambiar la voz modificando `voice_id` en la función `_text_to_speech_elevenlabs()`:

| Voz | ID | Descripción |
|-----|-----|-------------|
| Rachel | `21m00Tcm4TlvDq8ikWAM` | Voz femenina profesional (actual) |
| Adam | `pNInz6obpgDQGcFmaJgB` | Voz masculina profunda |
| Antoni | `ErXwobaYiN019PkySvjV` | Voz masculina cálida |
| Bella | `EXAVITQu4vr4xnSDxMaL` | Voz femenina suave |
| Elli | `MF3mGyEYCl7XYWbV9V6O` | Voz femenina joven |

---

## 📊 Estructura de Respuesta

### Con Audio del Chat API (original)

```json
{
  "audio_url": "https://whatsapp-audio-163381207543-us-east-1.s3.amazonaws.com/twilio-whatsapp-audios/MM123_chat_response.ogg",
  "s3_key": "twilio-whatsapp-audios/MM123_chat_response.ogg",
  "audio_size": 45678,
  "response_text": "La infracción por exceso de velocidad...",
  "citations": [],
  "stores_used": [...]
}
```

**Fuente:** Audio generado por el Chat API

### Con Audio Generado por TTS (nuevo)

```json
{
  "audio_url": "https://whatsapp-audio-163381207543-us-east-1.s3.amazonaws.com/twilio-whatsapp-audios/MM123_chat_tts_response.mp3",
  "s3_key": "twilio-whatsapp-audios/MM123_chat_tts_response.mp3",
  "audio_size": 67890,
  "response_text": "La infracción por exceso de velocidad...",
  "citations": [],
  "stores_used": [...],
  "audio_source": "elevenlabs_tts"
}
```

**Fuente:** Audio generado por ElevenLabs TTS

**Diferencias:**
- Nombre del archivo: `*_chat_tts_response.mp3` (vs `*_chat_response.ogg`)
- Campo adicional: `audio_source: "elevenlabs_tts"`
- Formato: MP3 (vs OGG)

---

## 📝 Logs Detallados

### Cuando se genera audio con TTS

```
⚠️  No se recibió audio en la respuesta, generando audio con ElevenLabs TTS...

================================================================================
CONVIRTIENDO TEXTO A AUDIO - MessageSid: MM2be2e7dc3062...
================================================================================
📝 Texto completo: 456 caracteres
   Primeros 100 chars: La infracción por exceso de velocidad varía según el límite establecido...
📦 Texto dividido en 2 chunks
🎙️  Voz seleccionada: Rachel (ID: 21m00Tcm4TlvDq8ikWAM)
🔄 Generando audio para cada chunk...
   Chunk 1/2: 245 caracteres
   ✅ Chunk 1 generado: 32456 bytes (31.70 KB)
   Chunk 2/2: 211 caracteres
   ✅ Chunk 2 generado: 28123 bytes (27.46 KB)
🔗 Concatenando 2 chunks de audio...
✅ Audio completo generado exitosamente
   Total de chunks: 2
   Tamaño final: 60579 bytes (59.16 KB)
   Formato: MP3 (44.1kHz, 128kbps)
================================================================================

✅ Audio TTS guardado en S3: twilio-whatsapp-audios/MM2be2e7dc3062_chat_tts_response.mp3
🔗 URL pública del audio TTS: https://whatsapp-audio-163381207543-us-east-1.s3.amazonaws.com/...
   Tamaño: 67890 bytes (66.30 KB)

✅ RESPUESTA COMPLETA A RETORNAR (con audio TTS):
{
  "audio_url": "https://...",
  "s3_key": "twilio-whatsapp-audios/MM2be2e7dc3062_chat_tts_response.mp3",
  "audio_size": 67890,
  "response_text": "La infracción por exceso de velocidad...",
  "citations": [],
  "stores_used": [...],
  "audio_source": "elevenlabs_tts"
}
================================================================================
```

---

## 📱 Mensaje de WhatsApp

El usuario recibe el mismo formato, independientemente de la fuente del audio:

```
🎙️ *Respuesta de nuestro equipo legal:*

La infracción por exceso de velocidad varía según el límite establecido y la cantidad excedida. El Artículo 106 y 107 de la Ley 769 de 2002, modificados por la Ley 2251 de 2022, establecen los límites de velocidad en vías urbanas (máx. 50 km/h, 30 km/h en zonas escolares/residenciales) y carreteras nacionales/departamentales (máx. 90 km/h, 120 km/h en doble calzada sin pasos peatonales).

Exceder estos límites constituye una infracción. Por ejemplo, exceder el límite entre 20 y 30 km/h corresponde al código C02, con una multa de 15 UVB según la Circular 20254000000017/2025. Para conocer el valor exacto en pesos y la infracción específica, consulta el SIMIT (https://www.fcm.org.co/simit).

🔊 *Escucha la respuesta completa en el audio adjunto*

[🔊 Audio adjunto - MP3 generado por ElevenLabs]
```

---

## 🔄 Casos de Uso

### Caso 1: Chat API retorna audio

```
Chat API Response:
{
  "response_text": "...",
  "audio_base64": "UklGRi4..."  ← Audio presente
}

Sistema:
✅ Usa el audio del Chat API
✅ Guarda como .ogg
✅ Envía al usuario
```

### Caso 2: Chat API retorna solo texto

```
Chat API Response:
{
  "response_text": "...",
  "audio_base64": null  ← Sin audio
}

Sistema:
⚠️  Detecta que no hay audio
🎙️  Genera audio con ElevenLabs TTS
✅ Guarda como .mp3
✅ Envía al usuario
```

### Caso 3: Error en TTS

```
Chat API Response:
{
  "response_text": "...",
  "audio_base64": null
}

Sistema:
⚠️  Detecta que no hay audio
🎙️  Intenta generar con TTS
❌ Error en ElevenLabs
✅ Fallback: envía solo texto
```

---

## 🎯 Beneficios

1. **Experiencia consistente** → Usuario siempre recibe audio
2. **Mejor UX** → Audio más natural que leer texto
3. **Accesibilidad** → Usuarios pueden escuchar mientras hacen otras cosas
4. **Profesionalismo** → Voz de alta calidad de ElevenLabs
5. **Multilingüe** → Soporta español y otros idiomas

---

## ⚙️ Configuración

### Variables de Entorno

```yaml
ELEVENLABS_API_KEY: "sk_55865aae3127c620f8dce3e977132b7c1a14ba152125be4a"
```

### Límites de ElevenLabs

- **Caracteres por mes:** Depende del plan
- **Calidad de voz:** Excelente (modelo v2)
- **Latencia:** ~2-5 segundos para generar audio
- **Idiomas:** Español, inglés, y 20+ idiomas más

---

## 🗂️ Archivos en S3

Para cada mensaje, se pueden guardar:

1. `{message_sid}.ogg` - Audio original del usuario
2. `{message_sid}_emotions.json` - Análisis de emociones
3. `{message_sid}_transcription.txt` - Transcripción
4. `{message_sid}_chat_response.ogg` - Audio del Chat API (si existe)
5. **🆕** `{message_sid}_chat_tts_response.mp3` - **Audio generado por TTS**

---

## 🔧 Personalización

### Cambiar la Voz

En `app.py`, línea ~451:

```python
# Cambiar de Rachel a Adam (voz masculina)
voice_id = "pNInz6obpgDQGcFmaJgB"  # Adam
```

### Cambiar la Calidad

En `app.py`, línea ~461:

```python
# Opciones de formato:
# - mp3_44100_128 (actual - alta calidad)
# - mp3_44100_64 (calidad media, menor tamaño)
# - mp3_22050_32 (baja calidad, muy pequeño)
output_format="mp3_44100_128"
```

### Cambiar el Modelo

En `app.py`, línea ~460:

```python
# Opciones de modelo:
# - eleven_multilingual_v2 (actual - mejor para español)
# - eleven_monolingual_v1 (solo inglés, más rápido)
# - eleven_turbo_v2 (más rápido, menos calidad)
model_id="eleven_multilingual_v2"
```

---

## 📊 Comparación

| Aspecto | Audio del Chat API | Audio TTS (ElevenLabs) |
|---------|-------------------|------------------------|
| Formato | OGG | MP3 |
| Calidad | Depende del Chat API | Alta (44.1kHz, 128kbps) |
| Voz | Depende del Chat API | Rachel (profesional) |
| Tamaño | Variable | ~50-100 KB |
| Latencia | Incluida en Chat API | +2-5 segundos |
| Costo | Incluido en Chat API | Consumo de ElevenLabs |

---

## ✅ Estado

**Desplegado:** ✅ 2025-11-22 14:51:52  
**Stack:** sam-app  
**Región:** us-east-1  
**Lambda:** sam-app-WhatsAppWebhookFunction-6pMpxsKoS0hR

**El sistema ahora genera audio automáticamente con ElevenLabs TTS cuando no hay audio en la respuesta del Chat API!** 🚀🎙️
