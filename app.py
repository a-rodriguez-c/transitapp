import base64
import json
import os
from typing import Any, Dict, Optional
from urllib.parse import parse_qs
from io import BytesIO

import boto3
import requests
from twilio.rest import Client
from openai import OpenAI

s3 = boto3.client("s3")

AUDIO_BUCKET = os.getenv("AUDIO_BUCKET")  # nombre del bucket de S3 donde se guardarán los audios

TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

# Cliente de OpenAI para transcripción
openai_client = OpenAI(api_key=OPENAI_API_KEY) if OPENAI_API_KEY else None


def _response(status_code: int, body: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
    }


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Handler principal para el webhook de WhatsApp vía Twilio.

    Twilio envía las peticiones como application/x-www-form-urlencoded.
    Nos enfocamos en POST: si trae media de tipo audio, se descarga y se sube a S3.
    """

    http_method = event.get("requestContext", {}).get("http", {}).get("method") or event.get("httpMethod")

    if http_method == "POST":
        return _handle_incoming_message(event)

    # Para otros métodos devolvemos 200 para que Twilio no reintente innecesariamente
    return _response(200, {"message": "ok"})


def _handle_incoming_message(event: Dict[str, Any]) -> Dict[str, Any]:
    # Debug: log del evento completo
    print(f"DEBUG: Event recibido: {json.dumps(event)}")
    
    if not AUDIO_BUCKET:
        return _response(500, {"message": "AUDIO_BUCKET (bucket S3) no configurado"})

    if not TWILIO_ACCOUNT_SID or not TWILIO_AUTH_TOKEN:
        return _response(500, {"message": "TWILIO_ACCOUNT_SID o TWILIO_AUTH_TOKEN no configurados"})

    # Twilio envía el body como querystring form-url-encoded
    body_str = event.get("body") or ""
    
    # API Gateway puede codificar el body en Base64
    if event.get("isBase64Encoded"):
        print("DEBUG: Body está en Base64, decodificando...")
        body_str = base64.b64decode(body_str).decode("utf-8")
    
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
        return _response(200, {"status": "ignored", "reason": "sin media"})

    media_url = (params.get("MediaUrl0") or [None])[0]
    media_content_type = (params.get("MediaContentType0") or [""])[0]

    if not media_url:
        return _response(200, {"status": "ignored", "reason": "sin MediaUrl0"})

    if not media_content_type.startswith("audio/"):
        return _response(200, {"status": "ignored", "reason": f"content-type {media_content_type} no es audio"})

    message_sid = (params.get("MessageSid") or [""])[0]
    object_key = f"twilio-whatsapp-audios/{message_sid or 'no-message-sid'}.ogg"

    downloaded, size_bytes, audio_bytes = _download_and_upload_to_s3(media_url, media_content_type, AUDIO_BUCKET, object_key)

    if not downloaded:
        return _response(500, {"status": "error", "message": "No se pudo descargar/subir el audio"})

    # Transcribir el audio con OpenAI Whisper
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

    return _response(200, {
        "status": "ok",
        "from": from_number,
        "message_sid": message_sid,
        "media_url": media_url,
        "s3_bucket": AUDIO_BUCKET,
        "s3_key": object_key,
        "file_name": object_key,
        "file_size_bytes": size_bytes,
        "transcription": transcription,
    })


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
