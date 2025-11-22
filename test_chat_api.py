#!/usr/bin/env python3
"""
Script de prueba para verificar la integración con el endpoint /api/chat
"""
import json
import requests

# Configuración
CHAT_API_URL = "https://unverificative-erlinda-unarguably.ngrok-free.dev/"
TEST_QUERY = "¿Cuáles son los límites de velocidad en vías rurales Colombia?"

def test_chat_api():
    """Prueba el endpoint /api/chat"""
    print("=" * 60)
    print("TEST: Integración con /api/chat")
    print("=" * 60)
    
    # Construir el payload
    payload = {
        "query": TEST_QUERY,
        "response_format": "text",
    }
    
    # Construir la URL completa
    chat_endpoint = f"{CHAT_API_URL.rstrip('/')}/api/chat"
    
    print(f"\n📍 Endpoint: {chat_endpoint}")
    print(f"📝 Query: {TEST_QUERY}")
    print(f"\n📦 Payload:")
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    
    try:
        print(f"\n🔄 Enviando request...")
        
        # Hacer la petición POST
        response = requests.post(
            chat_endpoint,
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=30
        )
        
        print(f"\n✅ Status Code: {response.status_code}")
        
        if response.status_code == 200:
            print(f"✅ Request exitoso!\n")
            
            # Mostrar la respuesta
            try:
                response_data = response.json()
                print("📥 Respuesta del API:")
                print(json.dumps(response_data, indent=2, ensure_ascii=False))
                
                # Intentar extraer el texto de respuesta
                print("\n" + "=" * 60)
                print("RESPUESTA EXTRAÍDA:")
                print("=" * 60)
                
                if isinstance(response_data, dict):
                    answer = (
                        response_data.get('answer') or 
                        response_data.get('response') or 
                        response_data.get('text') or 
                        str(response_data)
                    )
                    print(answer)
                else:
                    print(response_data)
                    
            except json.JSONDecodeError:
                print("⚠️  La respuesta no es JSON válido:")
                print(response.text)
        else:
            print(f"❌ Error en el request")
            print(f"Response: {response.text}")
            
    except requests.exceptions.Timeout:
        print("❌ Timeout: El servidor no respondió en 30 segundos")
        
    except requests.exceptions.ConnectionError as e:
        print(f"❌ Error de conexión: {e}")
        print("\n⚠️  Verifica que:")
        print("   1. El servidor esté corriendo en hhttps://unverificative-erlinda-unarguably.ngrok-free.dev/")
        print("   2. El endpoint /api/chat esté disponible")
        print("   3. No haya firewall bloqueando la conexión")
        
    except Exception as e:
        print(f"❌ Error inesperado: {e}")
    
    print("\n" + "=" * 60)

if __name__ == "__main__":
    test_chat_api()
