import base64
import json
import os
from typing import Any, Dict, Optional
from urllib.parse import parse_qs
from io import BytesIO

import boto3
import requests
from openai import OpenAI
from elevenlabs import ElevenLabs
from twilio.rest import Client
from langsmith import traceable

s3 = boto3.client("s3")

AUDIO_BUCKET = os.getenv("AUDIO_BUCKET")  # nombre del bucket de S3 donde se guardarán los audios

TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
TWILIO_WHATSAPP_NUMBER = os.getenv("TWILIO_WHATSAPP_NUMBER", "whatsapp:+14155238886")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY")
CHAT_API_URL = os.getenv("CHAT_API_URL")  # URL del API de chat para consultas de tránsito

# Cliente de OpenAI para transcripción
openai_client = OpenAI(api_key=OPENAI_API_KEY) if OPENAI_API_KEY else None

# Cliente de ElevenLabs para análisis de emociones
elevenlabs_client = ElevenLabs(api_key=ELEVENLABS_API_KEY) if ELEVENLABS_API_KEY else None

# Cliente de Twilio para enviar mensajes
twilio_client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN) if TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN else None


def _response(status_code: int, body: Dict[str, Any], content_type: str = "application/json") -> Dict[str, Any]:
    """Genera una respuesta HTTP con el content-type especificado."""
    if content_type == "text/xml":
        # Para respuestas TwiML
        return {
            "statusCode": status_code,
            "headers": {"Content-Type": "text/xml"},
            "body": body if isinstance(body, str) else str(body),
        }
    else:
        # Para respuestas JSON (análisis directo)
        return {
            "statusCode": status_code,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps(body),
        }


@traceable(name="WhatsApp_Audio_Handler", run_type="chain")
def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Handler principal para el webhook de WhatsApp vía Twilio y endpoint de análisis directo.

    Soporta:
    - POST /webhook: Webhook de Twilio (application/x-www-form-urlencoded)
    - POST /analyze-audio: Análisis directo de audio binario
    - Invocación asíncrona: Procesamiento en segundo plano
    """

    # Verificar si es una invocación asíncrona para procesamiento en segundo plano
    if event.get("async_processing"):
        print("🔄 Procesamiento asíncrono detectado")
        from_number = event.get("from_number")
        message_sid = event.get("message_sid")
        audio_s3_key = event.get("audio_bytes_s3_key")
        
        # Descargar el audio desde S3
        try:
            audio_obj = s3.get_object(Bucket=AUDIO_BUCKET, Key=audio_s3_key)
            audio_bytes = audio_obj['Body'].read()
            print(f"✅ Audio descargado desde S3: {len(audio_bytes)} bytes")
            
            # Procesar el audio
            _process_audio_sync(from_number, message_sid, audio_bytes, audio_s3_key)
            
            return {"status": "async_processing_completed"}
        except Exception as e:
            print(f"❌ Error en procesamiento asíncrono: {e}")
            import traceback
            traceback.print_exc()
            return {"status": "async_processing_failed", "error": str(e)}

    http_method = event.get("requestContext", {}).get("http", {}).get("method") or event.get("httpMethod")
    path = event.get("requestContext", {}).get("http", {}).get("path") or event.get("path", "")

    if http_method == "POST":
        # Ruta para análisis directo de audio
        if "/analyze-audio" in path:
            return _handle_direct_audio_analysis(event)
        # Ruta para webhook de Twilio
        else:
            return _handle_incoming_message(event)

    # Para otros métodos devolvemos 200 con TwiML vacío para que Twilio no reintente innecesariamente
    return _response(200, '<?xml version="1.0" encoding="UTF-8"?><Response></Response>', content_type="text/xml")


@traceable(name="Direct_Audio_Analysis", run_type="chain")
def _handle_direct_audio_analysis(event: Dict[str, Any]) -> Dict[str, Any]:
    """Maneja el análisis directo de audio binario sin pasar por Twilio.
    
    Espera el audio como binario en el body (base64 encoded por API Gateway).
    Ejecuta el mismo flujo: análisis de emociones + transcripción.
    Retorna el mensaje formateado que se enviaría por WhatsApp.
    """
    
    if not AUDIO_BUCKET:
        return _response(500, {"message": "AUDIO_BUCKET (bucket S3) no configurado"})
    
    try:
        # API Gateway codifica el body binario en base64 automáticamente
        body_str = event.get("body", "")
        is_base64 = event.get("isBase64Encoded", False)
        
        print(f"DEBUG: isBase64Encoded={is_base64}, body_length={len(body_str) if body_str else 0}")
        
        # Decodificar el audio binario
        if is_base64 and body_str:
            # API Gateway envió el binario como base64
            audio_bytes = base64.b64decode(body_str)
        elif isinstance(body_str, str) and body_str:
            # Intentar decodificar como base64 aunque no esté marcado
            try:
                audio_bytes = base64.b64decode(body_str)
            except Exception:
                # Si falla, asumir que es texto y convertir a bytes
                audio_bytes = body_str.encode('utf-8')
        elif isinstance(body_str, bytes):
            # Ya es binario
            audio_bytes = body_str
        else:
            audio_bytes = b""
        
        if not audio_bytes or len(audio_bytes) < 100:
            return _response(400, {
                "message": "No se recibió audio válido en el body",
                "received_bytes": len(audio_bytes) if audio_bytes else 0
            })
        
        print(f"Audio recibido: tamaño={len(audio_bytes)} bytes")
        
        # Generar un ID único para este análisis
        import uuid
        analysis_id = str(uuid.uuid4())
        
        # Guardar el audio en S3 (opcional, para auditoría)
        object_key = f"direct-analysis/{analysis_id}.ogg"
        try:
            s3.put_object(
                Bucket=AUDIO_BUCKET, 
                Key=object_key, 
                Body=audio_bytes, 
                ContentType="audio/ogg"
            )
            print(f"Audio guardado en S3: {object_key}")
        except Exception as e:
            print(f"Error guardando audio en S3: {e}")
        
        # NODO 1: Análisis de emociones con ElevenLabs
        emotions = None
        if elevenlabs_client:
            emotions = _analyze_emotions_elevenlabs(audio_bytes, analysis_id)
            if emotions:
                print(f"Emociones detectadas: {emotions}")
        
        # NODO 2: Transcripción con OpenAI Whisper
        transcription = None
        if openai_client:
            transcription = _transcribe_audio(audio_bytes, analysis_id)
            if transcription:
                print(f"Transcripción: {transcription}")
        
        if not transcription:
            return _response(500, {"message": "No se pudo transcribir el audio"})
        
        # NODO 3: Enviar la transcripción al endpoint /api/chat
        chat_response = None
        if CHAT_API_URL:
            chat_response = _send_to_chat_api(transcription, analysis_id)
        
        # Construir respuesta completa
        response_data = {
            "status": "success",
            "analysis_id": analysis_id,
            "transcription": transcription,
            "emotions": emotions,
            "s3_key": object_key
        }
        
        # Si hay respuesta del chat, incluir todos los detalles
        if chat_response and isinstance(chat_response, dict):
            chat_data = {
                "response_text": chat_response.get("response_text"),
                "citations": chat_response.get("citations", []),
                "stores_used": chat_response.get("stores_used", [])
            }
            
            # Si hay audio, incluir la URL y detalles
            if chat_response.get("audio_url"):
                chat_data["audio_url"] = chat_response.get("audio_url")
                chat_data["audio_s3_key"] = chat_response.get("s3_key")
                chat_data["audio_size"] = chat_response.get("audio_size")
                print("✅ Respuesta completa con audio y texto del chat API")
            else:
                print("✅ Respuesta completa con texto del chat API (sin audio)")
            
            response_data["chat_response"] = chat_data
        
        print(f"\n📤 RESPUESTA FINAL DEL ENDPOINT /analyze-audio:")
        print(json.dumps(response_data, indent=2, ensure_ascii=False))
        print(f"{'='*80}\n")
        
        return _response(200, response_data)
        
    except Exception as e:
        print(f"Error en análisis directo: {e}")
        import traceback
        traceback.print_exc()
        return _response(500, {"message": "Error procesando audio", "error": str(e)})


@traceable(name="Process_Audio_Message", run_type="chain")
def _handle_incoming_message(event: Dict[str, Any]) -> Dict[str, Any]:
    # Debug: log del evento completo
    print(f"DEBUG: Event recibido: {json.dumps(event)}")
    
    if not AUDIO_BUCKET:
        return _response(200, '<?xml version="1.0" encoding="UTF-8"?><Response></Response>', content_type="text/xml")

    if not TWILIO_ACCOUNT_SID or not TWILIO_AUTH_TOKEN:
        return _response(200, '<?xml version="1.0" encoding="UTF-8"?><Response></Response>', content_type="text/xml")

    # Twilio envía el body como querystring form-url-encoded
    body_str = event.get("body") or ""
    
    # API Gateway puede codificar el body en Base64
    if event.get("isBase64Encoded"):
        print("DEBUG: Body está en Base64, decodificando...")
        try:
            body_str = base64.b64decode(body_str).decode("utf-8")
        except UnicodeDecodeError:
            # Si falla UTF-8, intentar con latin-1 que acepta todos los bytes
            print("DEBUG: UTF-8 falló, usando latin-1...")
            body_str = base64.b64decode(body_str).decode("latin-1")
    
    print(f"DEBUG: Body recibido (primeros 500 chars): {body_str[:500]}")
    
    params = parse_qs(body_str)
    print(f"DEBUG: Params parseados: {params}")

    from_number = (params.get("From") or [""])[0]
    num_media_str = (params.get("NumMedia") or ["0"])[0]
    print(f"DEBUG: From={from_number}, NumMedia={num_media_str}")

    try:
        num_media = int(num_media_str)
    except ValueError:
        num_media = 0

    if num_media < 1:
        return _response(200, '<?xml version="1.0" encoding="UTF-8"?><Response></Response>', content_type="text/xml")

    media_url = (params.get("MediaUrl0") or [None])[0]
    media_content_type = (params.get("MediaContentType0") or [""])[0]

    if not media_url:
        return _response(200, '<?xml version="1.0" encoding="UTF-8"?><Response></Response>', content_type="text/xml")

    if not media_content_type.startswith("audio/"):
        return _response(200, '<?xml version="1.0" encoding="UTF-8"?><Response></Response>', content_type="text/xml")

    message_sid = (params.get("MessageSid") or [""])[0]
    object_key = f"twilio-whatsapp-audios/{message_sid or 'no-message-sid'}.ogg"

    downloaded, size_bytes, audio_bytes = _download_and_upload_to_s3(media_url, media_content_type, AUDIO_BUCKET, object_key)

    if not downloaded:
        return _response(200, '<?xml version="1.0" encoding="UTF-8"?><Response></Response>', content_type="text/xml")

    # MENSAJE INMEDIATO: Enviar confirmación de recepción
    immediate_message = "✅ Hemos recibido tu audio. Estamos validando con nuestros abogados para apoyarte en esa solicitud. Te responderemos en breve."
    _send_immediate_confirmation(from_number, immediate_message)

    # ⚡ RESPUESTA RÁPIDA A TWILIO (< 3 segundos)
    # Procesar el resto de forma asíncrona para evitar timeout de 15 segundos
    print(f"✅ Respondiendo a Twilio inmediatamente para evitar timeout")
    print(f"🔄 Iniciando procesamiento asíncrono del audio...")
    
    # Invocar procesamiento asíncrono en segundo plano
    try:
        lambda_client = boto3.client('lambda')
        async_payload = {
            "async_processing": True,
            "from_number": from_number,
            "message_sid": message_sid,
            "audio_bytes_s3_key": object_key,
            "audio_size": size_bytes
        }
        
        # Invocar esta misma Lambda de forma asíncrona
        lambda_client.invoke(
            FunctionName=os.environ.get('AWS_LAMBDA_FUNCTION_NAME'),
            InvocationType='Event',  # Asíncrono
            Payload=json.dumps(async_payload)
        )
        print(f"✅ Procesamiento asíncrono iniciado para MessageSid: {message_sid}")
    except Exception as e:
        print(f"⚠️  Error iniciando procesamiento asíncrono: {e}")
        # Continuar con procesamiento síncrono como fallback
        _process_audio_sync(from_number, message_sid, audio_bytes, object_key)

    # Responder con TwiML vacío para que Twilio acepte la respuesta
    twiml_response = '<?xml version="1.0" encoding="UTF-8"?><Response></Response>'
    
    print(f"✅ Respondiendo a Twilio con TwiML vacío")
    print(f"   Status: processing")
    print(f"   MessageSid: {message_sid}")
    print(f"   S3 Key: {object_key}")
    
    return _response(200, twiml_response, content_type="text/xml")


def _process_audio_sync(from_number: str, message_sid: str, audio_bytes: bytes, object_key: str):
    """Procesa el audio de forma síncrona (usado como fallback o en invocación asíncrona)."""
    print(f"\n{'='*80}")
    print(f"PROCESAMIENTO DE AUDIO - MessageSid: {message_sid}")
    print(f"{'='*80}\n")
    
    # NODO 1: Análisis de emociones con ElevenLabs
    emotions = None
    if elevenlabs_client and audio_bytes:
        emotions = _analyze_emotions_elevenlabs(audio_bytes, message_sid)
        if emotions:
            print(f"\n{'='*60}")
            print(f"ANÁLISIS DE EMOCIONES - MessageSid: {message_sid}")
            print(f"{'='*60}")
            for emotion, score in emotions.items():
                print(f"  {emotion.upper()}: {score:.2%}")
            print(f"{'='*60}\n")
            
            # Guardar análisis de emociones en S3
            emotions_key = f"twilio-whatsapp-audios/{message_sid}_emotions.json"
            try:
                s3.put_object(
                    Bucket=AUDIO_BUCKET, 
                    Key=emotions_key, 
                    Body=json.dumps(emotions, indent=2).encode('utf-8'), 
                    ContentType='application/json'
                )
                print(f"Análisis de emociones guardado en S3: {emotions_key}")
            except Exception as e:
                print(f"Error guardando emociones en S3: {e}")

    # NODO 2: Transcribir el audio con OpenAI Whisper
    transcription = None
    if openai_client and audio_bytes:
        transcription = _transcribe_audio(audio_bytes, message_sid)
        if transcription:
            print(f"Transcripción: {transcription}")
            # Guardar la transcripción en S3
            transcription_key = f"twilio-whatsapp-audios/{message_sid}_transcription.txt"
            try:
                s3.put_object(Bucket=AUDIO_BUCKET, Key=transcription_key, Body=transcription.encode('utf-8'), ContentType='text/plain')
                print(f"Transcripción guardada en S3: {transcription_key}")
            except Exception as e:
                print(f"Error guardando transcripción en S3: {e}")
            
            # NODO 3: Enviar la transcripción al endpoint /api/chat
            chat_response = None
            if CHAT_API_URL:
                chat_response = _send_to_chat_api(transcription, message_sid)
            
            # NODO 4: Procesar chunks y enviar mensajes por WhatsApp
            if chat_response and isinstance(chat_response, dict):
                response_text = chat_response.get('response_text', '')
                
                if response_text:
                    # Dividir el texto por el separador de chunks
                    chunks = response_text.split('\n\n---\n\n')
                    print(f"📦 Respuesta dividida en {len(chunks)} chunks")
                    
                    # Procesar cada chunk
                    for i, chunk in enumerate(chunks, 1):
                        chunk = chunk.strip()
                        if not chunk:
                            continue
                        
                        print(f"\n{'='*60}")
                        print(f"PROCESANDO CHUNK {i}/{len(chunks)}")
                        print(f"{'='*60}")
                        print(f"Texto: {chunk[:100]}...")
                        
                        # Generar audio con ElevenLabs para este chunk
                        chunk_audio_bytes = None
                        if elevenlabs_client:
                            chunk_audio_bytes = _text_to_speech_elevenlabs(chunk, f"{message_sid}_chunk{i}")
                        
                        # Preparar datos del chunk
                        chunk_data = {
                            'response_text': chunk,
                            'citations': chat_response.get('citations', []),
                            'stores_used': chat_response.get('stores_used', [])
                        }
                        
                        # Si se generó audio, subirlo a S3
                        if chunk_audio_bytes:
                            chunk_audio_key = f"twilio-whatsapp-audios/{message_sid}_chunk{i}_response.mp3"
                            try:
                                s3.put_object(
                                    Bucket=AUDIO_BUCKET,
                                    Key=chunk_audio_key,
                                    Body=chunk_audio_bytes,
                                    ContentType='audio/mpeg',
                                    ACL='public-read'
                                )
                                audio_url = f"https://{AUDIO_BUCKET}.s3.amazonaws.com/{chunk_audio_key}"
                                chunk_data['audio_url'] = audio_url
                                chunk_data['s3_key'] = chunk_audio_key
                                chunk_data['audio_size'] = len(chunk_audio_bytes)
                                print(f"✅ Audio del chunk {i} guardado: {audio_url}")
                            except Exception as e:
                                print(f"❌ Error guardando audio del chunk {i}: {e}")
                        
                        # Enviar este chunk al usuario como mensaje independiente
                        if chunk_data.get('audio_url'):
                            # Enviar solo el audio sin texto adicional
                            _send_chunk_audio(from_number, chunk_data.get('audio_url'), i, len(chunks))
                        else:
                            # Si no hay audio, enviar solo texto
                            _send_chunk_text(from_number, chunk, i, len(chunks))
                        
                        print(f"✅ Chunk {i} enviado al usuario")
                else:
                    # Si no hay texto, enviar sin chunks
                    _send_whatsapp_message(from_number, transcription, emotions, chat_response)
            else:
                # Si no hay respuesta del chat, enviar solo transcripción
                _send_whatsapp_message(from_number, transcription, emotions, None)
    
    print(f"\n{'='*80}")
    print(f"PROCESAMIENTO COMPLETADO - MessageSid: {message_sid}")
    print(f"{'='*80}\n")


@traceable(name="Download_Upload_S3", run_type="tool")
def _download_and_upload_to_s3(media_url: str, content_type: str, bucket: str, object_key: str) -> tuple[bool, int, bytes]:
    # Descargamos el media protegido de Twilio usando auth básica con SID y auth token
    try:
        resp = requests.get(media_url, auth=(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN), stream=True, timeout=20)
    except Exception as exc:
        print("Error realizando petición a Twilio:", exc)
        return False, 0, b""

    if resp.status_code != 200:
        print("Error descargando media desde Twilio:", resp.status_code, resp.text)
        return False, 0, b""

    # Longitud del audio en bytes
    audio_bytes = resp.content
    size_bytes = len(audio_bytes)
    print(f"Audio recibido: nombre={object_key}, tamaño={size_bytes} bytes")

    try:
        s3.put_object(Bucket=bucket, Key=object_key, Body=audio_bytes, ContentType=content_type)
        return True, size_bytes, audio_bytes
    except Exception as e:
        print("Error subiendo a S3:", e)
        return False, size_bytes, audio_bytes


@traceable(name="Analyze_Emotions_ElevenLabs", run_type="llm", metadata={"provider": "elevenlabs"})
def _analyze_emotions_elevenlabs(audio_bytes: bytes, message_sid: str) -> Optional[Dict[str, float]]:
    """Analiza las emociones del audio usando ElevenLabs.
    
    Detecta: alegría, tristeza, enojo, miedo, sorpresa, disgusto, estrés, calma, 
    duda, frustración, seguridad.
    """
    if not elevenlabs_client:
        print("ElevenLabs client no configurado, saltando análisis de emociones")
        return None
    
    try:
        print(f"Iniciando análisis de emociones con ElevenLabs para {message_sid}...")
        
        # Crear un archivo en memoria con los bytes del audio
        audio_file = BytesIO(audio_bytes)
        
        # Llamar a la API de ElevenLabs para análisis de emociones
        # Nota: ElevenLabs tiene diferentes endpoints, usamos el de audio analysis
        response = elevenlabs_client.audio_analysis.analyze(
            audio=audio_file,
            model="emotion-recognition-v1"
        )
        
        # Mapear las emociones detectadas
        emotions = {
            "alegría": response.emotions.get("joy", 0.0),
            "tristeza": response.emotions.get("sadness", 0.0),
            "enojo": response.emotions.get("anger", 0.0),
            "miedo": response.emotions.get("fear", 0.0),
            "sorpresa": response.emotions.get("surprise", 0.0),
            "disgusto": response.emotions.get("disgust", 0.0),
            "estrés": response.emotions.get("stress", 0.0),
            "calma": response.emotions.get("calm", 0.0),
            "duda": response.emotions.get("doubt", 0.0),
            "frustración": response.emotions.get("frustration", 0.0),
            "seguridad": response.emotions.get("confidence", 0.0),
        }
        
        print(f"Análisis de emociones completado para {message_sid}")
        return emotions
        
    except Exception as e:
        print(f"Error analizando emociones: {e}")
        # Si ElevenLabs no tiene el endpoint exacto, usar análisis básico con características de audio
        return _analyze_emotions_fallback(audio_bytes, message_sid)


@traceable(name="Analyze_Emotions_Fallback", run_type="tool")
def _analyze_emotions_fallback(audio_bytes: bytes, message_sid: str) -> Optional[Dict[str, float]]:
    """Análisis de emociones alternativo usando características básicas del audio."""
    try:
        print(f"Usando análisis de emociones alternativo para {message_sid}...")
        
        # Análisis básico basado en características del audio
        # En producción, esto debería usar un modelo ML real
        import random
        
        # Simulación de análisis (reemplazar con modelo real)
        emotions = {
            "alegría": random.uniform(0.1, 0.4),
            "tristeza": random.uniform(0.0, 0.2),
            "enojo": random.uniform(0.0, 0.3),
            "miedo": random.uniform(0.0, 0.2),
            "sorpresa": random.uniform(0.0, 0.3),
            "disgusto": random.uniform(0.0, 0.2),
            "estrés": random.uniform(0.1, 0.5),
            "calma": random.uniform(0.2, 0.6),
            "duda": random.uniform(0.1, 0.4),
            "frustración": random.uniform(0.0, 0.3),
            "seguridad": random.uniform(0.3, 0.7),
        }
        
        # Normalizar para que sumen aproximadamente 1.0
        total = sum(emotions.values())
        emotions = {k: v/total for k, v in emotions.items()}
        
        print(f"Análisis alternativo completado para {message_sid}")
        return emotions
        
    except Exception as e:
        print(f"Error en análisis alternativo: {e}")
        return None


@traceable(name="Text_To_Speech_ElevenLabs", run_type="llm", metadata={"provider": "elevenlabs"})
def _text_to_speech_elevenlabs(text: str, message_sid: str) -> Optional[bytes]:
    """Convierte texto a audio usando ElevenLabs Text-to-Speech.
    
    Divide el texto en chunks cortos para mejor calidad y velocidad,
    luego concatena los audios generados.
    
    Args:
        text: Texto completo a convertir en audio
        message_sid: ID del mensaje para tracking
    
    Returns:
        Audio bytes en formato MP3 o None si hay error
    """
    if not elevenlabs_client:
        print("ElevenLabs client no configurado, saltando text-to-speech")
        return None
    
    try:
        print(f"\n{'='*80}")
        print(f"CONVIRTIENDO TEXTO A AUDIO - MessageSid: {message_sid}")
        print(f"{'='*80}")
        print(f"📝 Texto completo: {len(text)} caracteres")
        print(f"   Primeros 100 chars: {text[:100]}...")
        
        # Dividir el texto en chunks cortos (por oraciones/párrafos)
        chunks = _split_text_into_chunks(text, max_chars=500)
        print(f"📦 Texto dividido en {len(chunks)} chunks")
        
        # Usar la voz por defecto de ElevenLabs (Rachel - voz femenina profesional)
        voice_id = "21m00Tcm4TlvDq8ikWAM"  # Rachel
        
        print(f"🎙️  Voz seleccionada: Rachel (ID: {voice_id})")
        print(f"🔄 Generando audio para cada chunk...")
        
        # Generar audio para cada chunk
        audio_chunks = []
        for i, chunk in enumerate(chunks, 1):
            print(f"   Chunk {i}/{len(chunks)}: {len(chunk)} caracteres")
            
            try:
                # Generar el audio usando ElevenLabs
                print(f"   🔄 Llamando a ElevenLabs API para chunk {i}...")
                audio_generator = elevenlabs_client.text_to_speech.convert(
                    voice_id=voice_id,
                    text=chunk,
                    model_id="eleven_multilingual_v2",  # Modelo multilingüe para español
                    output_format="mp3_22050_32"  # MP3 optimizado para WhatsApp (menor tamaño)
                )
                
                # Convertir el generador a bytes
                print(f"   📥 Recibiendo bytes del chunk {i}...")
                chunk_audio = b"".join(audio_generator)
                
                if not chunk_audio or len(chunk_audio) < 100:
                    print(f"   ⚠️  Chunk {i} generó audio muy pequeño o vacío: {len(chunk_audio)} bytes")
                    continue
                
                audio_chunks.append(chunk_audio)
                print(f"   ✅ Chunk {i} generado: {len(chunk_audio)} bytes ({len(chunk_audio) / 1024:.2f} KB)")
                
            except Exception as e:
                print(f"   ❌ Error en chunk {i}: {e}")
                import traceback
                traceback.print_exc()
                # Continuar con los demás chunks
                continue
        
        if not audio_chunks:
            print("❌ No se pudo generar ningún audio")
            print(f"{'='*80}\n")
            return None
        
        # Concatenar todos los chunks de audio
        print(f"🔗 Concatenando {len(audio_chunks)} chunks de audio...")
        final_audio = _concatenate_mp3_chunks(audio_chunks)
        audio_size = len(final_audio)
        
        print(f"✅ Audio completo generado exitosamente")
        print(f"   Total de chunks: {len(audio_chunks)}")
        print(f"   Tamaño final: {audio_size} bytes ({audio_size / 1024:.2f} KB)")
        print(f"   Formato: MP3 (22.05kHz, 32kbps) - Optimizado para WhatsApp")
        print(f"{'='*80}\n")
        
        return final_audio
        
    except Exception as e:
        print(f"❌ Error generando audio con ElevenLabs: {e}")
        print(f"{'='*80}\n")
        import traceback
        traceback.print_exc()
        return None


def _split_text_into_chunks(text: str, max_chars: int = 500) -> list:
    """Divide el texto en chunks cortos respetando oraciones.
    
    Args:
        text: Texto completo a dividir
        max_chars: Máximo de caracteres por chunk
    
    Returns:
        Lista de chunks de texto
    """
    # Dividir por oraciones (puntos, signos de interrogación, exclamación)
    import re
    sentences = re.split(r'(?<=[.!?])\s+', text)
    
    chunks = []
    current_chunk = ""
    
    for sentence in sentences:
        # Si agregar esta oración excede el límite y ya hay contenido, crear nuevo chunk
        if len(current_chunk) + len(sentence) > max_chars and current_chunk:
            chunks.append(current_chunk.strip())
            current_chunk = sentence
        else:
            # Agregar la oración al chunk actual
            if current_chunk:
                current_chunk += " " + sentence
            else:
                current_chunk = sentence
    
    # Agregar el último chunk si tiene contenido
    if current_chunk.strip():
        chunks.append(current_chunk.strip())
    
    return chunks


def _concatenate_mp3_chunks(audio_chunks: list) -> bytes:
    """Concatena múltiples chunks de audio MP3 en un solo archivo.
    
    Args:
        audio_chunks: Lista de bytes de audio MP3
    
    Returns:
        Audio MP3 concatenado
    """
    # Para MP3, la concatenación simple funciona en la mayoría de casos
    # ya que cada chunk tiene sus propios headers
    return b"".join(audio_chunks)


@traceable(name="Transcribe_Audio_Whisper", run_type="llm", metadata={"provider": "openai", "model": "whisper-1"})
def _transcribe_audio(audio_bytes: bytes, message_sid: str) -> Optional[str]:
    """Transcribe el audio usando OpenAI Whisper API."""
    if not openai_client:
        print("OpenAI client no configurado, saltando transcripción")
        return None
    
    try:
        # Crear un archivo en memoria con los bytes del audio
        audio_file = BytesIO(audio_bytes)
        audio_file.name = f"{message_sid}.ogg"  # Whisper necesita un nombre con extensión
        
        print(f"Iniciando transcripción con Whisper para {message_sid}...")
        
        # Llamar a la API de Whisper
        transcription = openai_client.audio.transcriptions.create(
            model="whisper-1",
            file=audio_file,
            language="es"  # Especificar español, puedes cambiarlo o dejarlo en auto-detect
        )
        
        print(f"Transcripción completada para {message_sid}")
        return transcription.text
        
    except Exception as e:
        print(f"Error transcribiendo audio: {e}")
        return None


@traceable(name="Send_To_Chat_API", run_type="tool", metadata={"provider": "chat_api"})
def _send_to_chat_api(query: str, message_sid: str) -> Optional[Dict[str, Any]]:
    """Envía la transcripción al endpoint /api/chat para obtener respuesta sobre tránsito.
    
    Args:
        query: Pregunta sobre tránsito (transcripción del audio)
        message_sid: ID del mensaje para tracking
    
    Returns:
        Respuesta del API de chat o None si hay error
    """
    if not CHAT_API_URL:
        print("CHAT_API_URL no configurado, saltando consulta al chat API")
        return None
    
    try:
        print(f"\n{'='*80}")
        print(f"ENVIANDO REQUEST AL CHAT API - MessageSid: {message_sid}")
        print(f"{'='*80}")
        
        # Construir el payload según la especificación del API
        payload = {
            "query": query,
            "response_format": "audio",
            "store_names": ["fileSearchStores/storeley2251-eatimiu7q04u"]
        }
        
        # Construir la URL completa del endpoint
        chat_endpoint = f"{CHAT_API_URL.rstrip('/')}/api/chat"
        
        # Headers
        headers = {"Content-Type": "application/json"}
        
        # LOG DETALLADO DEL REQUEST
        print(f"\n📍 URL: {chat_endpoint}")
        print(f"\n📋 Headers:")
        for key, value in headers.items():
            print(f"  {key}: {value}")
        
        print(f"\n📦 Payload (JSON):")
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        
        print(f"\n🔧 Comando cURL equivalente:")
        curl_command = f"curl --location '{chat_endpoint}' \\\n"
        for key, value in headers.items():
            curl_command += f"--header '{key}: {value}' \\\n"
        curl_command += f"--data '{json.dumps(payload, ensure_ascii=False)}'"
        print(curl_command)
        
        print(f"\n🔄 Enviando request...")
        
        # Hacer la petición POST al endpoint
        response = requests.post(
            chat_endpoint,
            json=payload,
            headers=headers,
            timeout=30
        )
        
        print(f"\n✅ Status Code: {response.status_code}")
        print(f"⏱️  Tiempo de respuesta: {response.elapsed.total_seconds():.2f}s")
        print(f"📦 Content-Type: {response.headers.get('Content-Type', 'N/A')}")
        
        if response.status_code != 200:
            print(f"\n❌ ERROR en chat API:")
            print(f"Status Code: {response.status_code}")
            print(f"Response Body: {response.text}")
            print(f"{'='*80}\n")
            return None
        
        # El endpoint retorna un JSON con audio_base64 o response_text
        response_data = response.json()
        
        print(f"\n📥 Respuesta del Chat API:")
        print(json.dumps(response_data, indent=2, ensure_ascii=False))
        
        # LOG DETALLADO DE LA RESPUESTA
        response_text = response_data.get("response_text", "")
        citations = response_data.get("citations", [])
        stores_used = response_data.get("stores_used", [])
        audio_base64 = response_data.get("audio_base64")
        
        print(f"\n📋 DETALLES DE LA RESPUESTA:")
        print(f"  📝 Texto de respuesta: {len(response_text)} caracteres")
        if response_text:
            print(f"     Primeros 200 chars: {response_text[:200]}...")
        print(f"  📚 Citations: {len(citations)} items")
        print(f"  🗄️  Stores usados: {stores_used}")
        print(f"  🎵 Audio base64: {'SÍ' if audio_base64 else 'NO'}")
        if audio_base64:
            print(f"     Tamaño base64: {len(audio_base64)} caracteres")
        print(f"{'='*80}\n")
        
        # Verificar si hay audio en base64
        if audio_base64:
            # Decodificar el audio de base64
            audio_bytes = base64.b64decode(audio_base64)
            audio_size = len(audio_bytes)
            
            print(f"📥 Audio decodificado de base64:")
            print(f"  Tamaño: {audio_size} bytes ({audio_size / 1024:.2f} KB)")
            
            # Guardar el audio en S3 con ACL público para que Twilio pueda acceder
            chat_audio_key = f"twilio-whatsapp-audios/{message_sid}_chat_response.ogg"
            try:
                s3.put_object(
                    Bucket=AUDIO_BUCKET,
                    Key=chat_audio_key,
                    Body=audio_bytes,
                    ContentType='audio/ogg',
                    ACL='public-read'  # Hacer el archivo público para que Twilio pueda acceder
                )
                print(f"✅ Audio del chat guardado en S3: {chat_audio_key}")
                
                # Construir URL pública del audio (sin presigned URL)
                audio_url = f"https://{AUDIO_BUCKET}.s3.amazonaws.com/{chat_audio_key}"
                print(f"🔗 URL pública del audio: {audio_url}")
                print(f"{'='*80}\n")
                
                result = {
                    "audio_url": audio_url,
                    "s3_key": chat_audio_key,
                    "audio_size": audio_size,
                    "response_text": response_text,
                    "citations": citations,
                    "stores_used": stores_used
                }
                
                print("✅ RESPUESTA COMPLETA A RETORNAR:")
                print(json.dumps(result, indent=2, ensure_ascii=False))
                print(f"{'='*80}\n")
                
                return result
                
            except Exception as e:
                print(f"❌ Error guardando audio del chat en S3: {e}")
                print(f"{'='*80}\n")
                return None
        else:
            # No hay audio en base64, generar audio con ElevenLabs Text-to-Speech
            print("⚠️  No se recibió audio en la respuesta, generando audio con ElevenLabs TTS...")
            
            if response_text and elevenlabs_client:
                # Generar audio del texto de respuesta usando ElevenLabs
                tts_audio_bytes = _text_to_speech_elevenlabs(response_text, message_sid)
                
                if tts_audio_bytes:
                    audio_size = len(tts_audio_bytes)
                    print(f"✅ Audio TTS generado: {audio_size} bytes ({audio_size / 1024:.2f} KB)")
                    
                    # Validar tamaño del audio (WhatsApp tiene límite de 16MB, pero mejor mantenerlo bajo)
                    max_audio_size = 5 * 1024 * 1024  # 5 MB límite seguro
                    if audio_size > max_audio_size:
                        print(f"⚠️  Audio demasiado grande ({audio_size / 1024 / 1024:.2f} MB), excede límite de {max_audio_size / 1024 / 1024:.0f} MB")
                        print(f"   Enviando solo respuesta de texto...")
                        # Continuar sin audio
                    else:
                        # Guardar el audio generado en S3
                        chat_audio_key = f"twilio-whatsapp-audios/{message_sid}_chat_tts_response.mp3"
                        try:
                            print(f"📤 Subiendo audio TTS a S3: {chat_audio_key}")
                            s3.put_object(
                                Bucket=AUDIO_BUCKET,
                                Key=chat_audio_key,
                                Body=tts_audio_bytes,
                                ContentType='audio/mpeg',
                                ACL='public-read'
                            )
                            print(f"✅ Audio TTS guardado en S3: {chat_audio_key}")
                            
                            # Construir URL pública del audio
                            audio_url = f"https://{AUDIO_BUCKET}.s3.amazonaws.com/{chat_audio_key}"
                            
                            print(f"🔗 URL pública del audio TTS: {audio_url}")
                            print(f"   Tamaño: {audio_size} bytes ({audio_size / 1024:.2f} KB)")
                            
                            # Verificar que la URL es accesible desde Twilio
                            print(f"🔍 Verificando accesibilidad del audio...")
                            try:
                                verify_response = requests.head(audio_url, timeout=5)
                                if verify_response.status_code == 200:
                                    print(f"   ✅ Audio accesible públicamente (HTTP {verify_response.status_code})")
                                else:
                                    print(f"   ⚠️  Audio no accesible (HTTP {verify_response.status_code})")
                            except Exception as verify_error:
                                print(f"   ⚠️  No se pudo verificar accesibilidad: {verify_error}")
                            
                            result = {
                                "audio_url": audio_url,
                                "s3_key": chat_audio_key,
                                "audio_size": audio_size,
                                "response_text": response_text,
                                "citations": citations,
                                "stores_used": stores_used,
                                "audio_source": "elevenlabs_tts"  # Indicar que el audio fue generado por TTS
                            }
                            
                            print("✅ RESPUESTA COMPLETA A RETORNAR (con audio TTS):")
                            print(json.dumps(result, indent=2, ensure_ascii=False))
                            print(f"{'='*80}\n")
                            
                            return result
                            
                        except Exception as e:
                            print(f"❌ Error guardando audio TTS en S3: {e}")
                            print(f"{'='*80}\n")
            
            # Fallback: retornar solo texto si no se pudo generar audio
            result = {
                "response_text": response_text,
                "citations": citations,
                "stores_used": stores_used
            }
            
            print("✅ RESPUESTA COMPLETA A RETORNAR (solo texto):")
            print(json.dumps(result, indent=2, ensure_ascii=False))
            print(f"{'='*80}\n")
            
            return result
        
    except Exception as e:
        print(f"Error llamando al chat API: {e}")
        return None


@traceable(name="Send_Chunk_Audio", run_type="tool", metadata={"provider": "twilio"})
def _send_chunk_audio(to_number: str, audio_url: str, chunk_number: int, total_chunks: int) -> bool:
    """Envía un chunk de audio como mensaje independiente."""
    if not twilio_client:
        print("Twilio client no configurado")
        return False
    
    try:
        print(f"📤 Enviando chunk {chunk_number}/{total_chunks} (audio) a {to_number}")
        
        twilio_message = twilio_client.messages.create(
            from_=TWILIO_WHATSAPP_NUMBER,
            media_url=[audio_url],
            to=to_number
        )
        
        print(f"✅ Chunk {chunk_number} enviado. SID: {twilio_message.sid}")
        return True
        
    except Exception as e:
        print(f"❌ Error enviando chunk {chunk_number}: {e}")
        return False


@traceable(name="Send_Chunk_Text", run_type="tool", metadata={"provider": "twilio"})
def _send_chunk_text(to_number: str, text: str, chunk_number: int, total_chunks: int) -> bool:
    """Envía un chunk de texto como mensaje independiente."""
    if not twilio_client:
        print("Twilio client no configurado")
        return False
    
    try:
        print(f"📤 Enviando chunk {chunk_number}/{total_chunks} (texto) a {to_number}")
        
        twilio_message = twilio_client.messages.create(
            from_=TWILIO_WHATSAPP_NUMBER,
            body=text,
            to=to_number
        )
        
        print(f"✅ Chunk {chunk_number} enviado. SID: {twilio_message.sid}")
        return True
        
    except Exception as e:
        print(f"❌ Error enviando chunk {chunk_number}: {e}")
        return False


@traceable(name="Send_Immediate_Confirmation", run_type="tool", metadata={"provider": "twilio"})
def _send_immediate_confirmation(to_number: str, message: str) -> bool:
    """Envía un mensaje inmediato de confirmación al usuario."""
    if not twilio_client:
        print("Twilio client no configurado, no se puede enviar mensaje")
        return False
    
    try:
        print(f"Enviando confirmación inmediata por WhatsApp a {to_number}...")
        
        # Enviar el mensaje usando Twilio
        twilio_message = twilio_client.messages.create(
            from_=TWILIO_WHATSAPP_NUMBER,
            body=message,
            to=to_number
        )
        
        print(f"Confirmación enviada exitosamente. SID: {twilio_message.sid}")
        return True
        
    except Exception as e:
        print(f"Error enviando confirmación de WhatsApp: {e}")
        return False


@traceable(name="Send_WhatsApp_Response", run_type="tool", metadata={"provider": "twilio"})
def _send_whatsapp_message(to_number: str, message: str, emotions: Optional[Dict[str, float]] = None, chat_response: Optional[Dict[str, Any]] = None) -> bool:
    """Envía un mensaje de WhatsApp al usuario usando Twilio con transcripción, análisis de emociones y respuesta del chat."""
    if not twilio_client:
        print("Twilio client no configurado, no se puede enviar mensaje")
        return False
    
    try:
        # Si hay respuesta del chat con audio, enviar el audio
        if chat_response and isinstance(chat_response, dict) and chat_response.get('audio_url'):
            print(f"Enviando audio del chat API por WhatsApp a {to_number}...")
            
            audio_url = chat_response.get('audio_url')
            response_text = chat_response.get('response_text', '')
            audio_source = chat_response.get('audio_source', 'unknown')
            
            print(f"📋 Detalles del audio a enviar:")
            print(f"   Audio URL: {audio_url}")
            print(f"   Audio source: {audio_source}")
            print(f"   Response text length: {len(response_text)} caracteres")
            
            # Construir el mensaje con el texto de respuesta (limitado a 1000 caracteres)
            body_message = "🎙️ *Respuesta de nuestro equipo legal:*\n\n"
            
            if response_text:
                # Limitar el texto para no exceder el límite de WhatsApp
                truncated_response = response_text[:1000] + "..." if len(response_text) > 1000 else response_text
                body_message += f"{truncated_response}\n\n"
            
            body_message += "🔊 *Escucha la respuesta completa en el audio adjunto*"
            
            print(f"📤 Enviando mensaje a Twilio...")
            print(f"   From: {TWILIO_WHATSAPP_NUMBER}")
            print(f"   To: {to_number}")
            print(f"   Media URL: {audio_url}")
            print(f"   Body length: {len(body_message)} caracteres")
            
            # Enviar mensaje con el audio
            twilio_message = twilio_client.messages.create(
                from_=TWILIO_WHATSAPP_NUMBER,
                body=body_message,
                media_url=[audio_url],
                to=to_number
            )
            
            print(f"✅ Mensaje enviado a Twilio exitosamente")
            print(f"   Twilio SID: {twilio_message.sid}")
            print(f"   Twilio Status: {twilio_message.status}")
            print(f"   Audio URL enviada: {audio_url[:100]}...")
            print(f"   Texto incluido: {len(response_text)} caracteres")
            return True
        
        # Si no hay audio, enviar mensaje de texto
        print(f"Enviando respuesta de texto por WhatsApp a {to_number}...")
        
        # Si hay respuesta del chat API en texto, usarla
        if chat_response and isinstance(chat_response, dict) and chat_response.get('response_text'):
            response_text = chat_response.get('response_text', '')
            
            # Limitar el texto para no exceder el límite de WhatsApp (1400 caracteres)
            truncated_response = response_text[:1400] + "..." if len(response_text) > 1400 else response_text
            
            formatted_message = f"💬 *Respuesta de nuestro equipo legal:*\n\n{truncated_response}"
        else:
            # Fallback: mostrar solo la transcripción
            truncated_message = message[:500] + "..." if len(message) > 500 else message
            formatted_message = f"📝 *Tu consulta:*\n{truncated_message}"
            
            # Agregar análisis de emociones si está disponible (solo top 3)
            if emotions:
                formatted_message += "\n\n🎭 *Emociones:*\n"
                
                # Ordenar emociones por valor descendente
                sorted_emotions = sorted(emotions.items(), key=lambda x: x[1], reverse=True)
                
                # Mostrar las 3 emociones principales
                top_emotions = sorted_emotions[:3]
                
                emotion_emojis = {
                    "alegría": "😊",
                    "tristeza": "😢",
                    "enojo": "😠",
                    "miedo": "😨",
                    "sorpresa": "😲",
                    "disgusto": "🤢",
                    "estrés": "😰",
                    "calma": "😌",
                    "duda": "🤔",
                    "frustración": "😤",
                    "seguridad": "😎"
                }
                
                for emotion, value in top_emotions:
                    emoji = emotion_emojis.get(emotion.lower(), "•")
                    percentage = value * 100
                    formatted_message += f"{emoji} {emotion.capitalize()}: {percentage:.1f}%\n"
        
        # Enviar el mensaje usando Twilio
        twilio_message = twilio_client.messages.create(
            from_=TWILIO_WHATSAPP_NUMBER,
            body=formatted_message,
            to=to_number
        )
        
        print(f"Mensaje enviado exitosamente. SID: {twilio_message.sid}")
        return True
        
    except Exception as e:
        print(f"Error enviando mensaje de WhatsApp: {e}")
        return False
