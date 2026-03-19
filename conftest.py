"""Configuração mínima do pytest — garante que src/ está no PYTHONPATH."""
import sys
import os

# Garante que o diretório raiz do projeto está no path
sys.path.insert(0, os.path.dirname(__file__))
