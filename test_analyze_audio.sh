#!/bin/bash

# Script para probar el endpoint /analyze-audio
# Uso: ./test_analyze_audio.sh <audio_file.ogg> <endpoint_url>

if [ "$#" -ne 2 ]; then
    echo "Uso: $0 <audio_file.ogg> <endpoint_url>"
    echo "Ejemplo: $0 audio.ogg https://xxxxx.execute-api.us-east-1.amazonaws.com/analyze-audio"
    exit 1
fi

AUDIO_FILE=$1
ENDPOINT_URL=$2

if [ ! -f "$AUDIO_FILE" ]; then
    echo "Error: El archivo $AUDIO_FILE no existe"
    exit 1
fi

echo "📤 Enviando audio al endpoint..."
echo "Archivo: $AUDIO_FILE"
echo "Endpoint: $ENDPOINT_URL"
echo ""

# Enviar el audio como binario
response=$(curl -X POST "$ENDPOINT_URL" \
    -H "Content-Type: audio/ogg" \
    --data-binary "@$AUDIO_FILE" \
    -w "\n%{http_code}" \
    -s)

# Separar el body del status code
http_code=$(echo "$response" | tail -n1)
body=$(echo "$response" | sed '$d')

echo "Status Code: $http_code"
echo ""
echo "📋 Respuesta:"
echo "$body" | jq '.' 2>/dev/null || echo "$body"
echo ""

# Extraer y mostrar el mensaje formateado
if [ "$http_code" -eq 200 ]; then
    echo "✅ Análisis completado exitosamente"
    echo ""
    echo "💬 Mensaje formateado:"
    echo "$body" | jq -r '.message' 2>/dev/null | sed 's/\\n/\n/g'
else
    echo "❌ Error en el análisis"
fi
