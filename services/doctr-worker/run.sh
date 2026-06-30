#!/bin/bash
source /home/aseps/miniconda3/bin/activate doctr_env
uvicorn main:app --host 127.0.0.1 --port 8080 --reload
