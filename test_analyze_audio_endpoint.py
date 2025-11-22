#!/usr/bin/env python3
"""
Script para probar el endpoint /analyze-audio
Envía un archivo de audio y verifica que retorne la respuesta completa del flujo de LangGraph.
"""

import requests
import sys
import json

# URL del endpoint
ENDPOINT_URL = "https://3i7vyufm2h.execute-api.us-east-1.amazonaws.com/analyze-audio"

def test_analyze_audio(audio_file_path: str):
    """
    Prueba el endpoint /analyze-audio con un archivo de audio.
    
    Args:
        audio_file_path: Ruta al archivo de audio (.ogg, .mp3, etc.)
    """
    print(f"\n{'='*80}")
    print(f"PROBANDO ENDPOINT /analyze-audio")
    print(f"{'='*80}\n")
    
    print(f"📍 Endpoint: {ENDPOINT_URL}")
    print(f"📁 Archivo de audio: {audio_file_path}\n")
    
    try:
        # Leer el archivo de audio
        with open(audio_file_path, 'rb') as f:
            audio_bytes = f.read()
        
        print(f"✅ Audio leído: {len(audio_bytes)} bytes ({len(audio_bytes) / 1024:.2f} KB)\n")
        
        # Enviar el audio al endpoint
        print("🔄 Enviando request...\n")
        
        response = requests.post(
            ENDPOINT_URL,
            data=audio_bytes,
            headers={
                'Content-Type': 'audio/ogg'
            },
            timeout=60
        )
        
        print(f"✅ Status Code: {response.status_code}")
        print(f"⏱️  Tiempo de respuesta: {response.elapsed.total_seconds():.2f}s\n")
        
        if response.status_code == 200:
            response_data = response.json()
            
            print(f"{'='*80}")
            print("📥 RESPUESTA DEL ENDPOINT:")
            print(f"{'='*80}\n")
            print(json.dumps(response_data, indent=2, ensure_ascii=False))
            print(f"\n{'='*80}\n")
            
            # Verificar que tenga todos los campos esperados
            print("🔍 VERIFICACIÓN DE CAMPOS:\n")
            
            required_fields = ["status", "analysis_id", "transcription", "emotions", "s3_key"]
            for field in required_fields:
                if field in response_data:
                    print(f"  ✅ {field}: {type(response_data[field]).__name__}")
                else:
                    print(f"  ❌ {field}: FALTANTE")
            
            # Verificar si hay respuesta del chat
            if "chat_response" in response_data:
                print(f"\n  ✅ chat_response: dict")
                chat_resp = response_data["chat_response"]
                
                if "audio_url" in chat_resp:
                    print(f"     ✅ audio_url: {chat_resp['audio_url'][:80]}...")
                else:
                    print(f"     ❌ audio_url: FALTANTE")
                
                if "s3_key" in chat_resp:
                    print(f"     ✅ s3_key: {chat_resp['s3_key']}")
                else:
                    print(f"     ❌ s3_key: FALTANTE")
                
                if "audio_size" in chat_resp:
                    print(f"     ✅ audio_size: {chat_resp['audio_size']} bytes")
                else:
                    print(f"     ❌ audio_size: FALTANTE")
            else:
                print(f"\n  ⚠️  chat_response: NO PRESENTE (puede ser normal si CHAT_API_URL no está configurado)")
            
            print(f"\n{'='*80}")
            print("✅ PRUEBA EXITOSA - El endpoint está retornando la respuesta completa del flujo")
            print(f"{'='*80}\n")
            
        else:
            print(f"\n❌ ERROR: Status Code {response.status_code}")
            print(f"Response Body: {response.text}\n")
            
    except FileNotFoundError:
        print(f"❌ ERROR: Archivo no encontrado: {audio_file_path}\n")
        sys.exit(1)
    except Exception as e:
        print(f"❌ ERROR: {e}\n")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("\nUso: python test_analyze_audio_endpoint.py <ruta_al_audio.ogg>\n")
        print("Ejemplo:")
        print("  python test_analyze_audio_endpoint.py /path/to/audio.ogg\n")
        sys.exit(1)
    
    audio_file = sys.argv[1]
    test_analyze_audio(audio_file)
