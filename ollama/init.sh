#!/bin/bash

ollama serve &
PID=$!

until ollama list > /dev/null 2>&1; do
    sleep 1
done

ollama pull all-minilm

wait $PID
