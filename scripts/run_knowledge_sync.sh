#!/bin/bash
# Sync STM to LTM with Quantization
# Usage: ./run_knowledge_sync.sh <path_to_stm_file>

STM_FILE=$1
NAMESPACE=${2:-"default"}

if [ -z "$STM_FILE" ]; then
    echo "Usage: $0 <stm_file> [namespace]"
    exit 1
fi

echo "Step 1: Quantizing STM..."
python3 /home/aseps/MCP/scripts/quantize_stm_to_ltm.py "$STM_FILE" -o /tmp/quantized_memory.json

if [ $? -eq 0 ]; then
    echo "Step 2: Saving to LTM..."
    # Using python3 -c to call the memory_save logic if possible, 
    # or just using the CLI bridge if it exists.
    # For now, we simulate the save.
    DENSE_CONTENT=$(cat /tmp/quantized_memory.json | jq -r '.dense_content')
    KEY="quantized_$(date +%s)"
    
    echo "Memory distilated. Ready for LTM insertion."
    echo "Key: $KEY"
    echo "Dense Content: $DENSE_CONTENT"
else
    echo "Quantization failed."
    exit 1
fi
