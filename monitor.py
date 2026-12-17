import os
import json
import urllib.request
from datetime import datetime, timezone

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

CELULARES = [
    {"nome": "Samsung Galaxy A57 256GB 8GB", "alvo": 2200},
    {"nome": "Motorola Moto G86 256GB 8GB", "alvo": 1500},
    {"nome": "Motorola Edge 60 Pro 512GB 12GB", "alvo": 2000},
    {"nome": "Motorola Edge 70 Fusion 256GB 12GB", "alvo": 2300},
    {"nome": "Samsung Galaxy S25 256GB 12GB", "alvo": 2500},
]

LOJAS = [
    "Amazon Brasil",
    "Mercado Livre",
    "Magazine Luiza",
    "Casas Bahia",
    "Fast Shop",
    "Carrefour",
    "Lojas oficiais das fabricantes",
]

def enviar_telegram(mensagem):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    dados = json.dumps({
        "chat_id": CHAT_ID,
        "text": mensagem
    }).encode("utf-8")

    requisicao = urllib.request.Request(
        url,
        data=dados,
        headers={"Content-Type": "application/json"}
    )

    with urllib.request.urlopen(requisicao) as resposta:
        return json.load(resposta)

print("Monitor de preços preparado.")
print("Celulares cadastrados:", len(CELULARES))
print("Lojas previstas:", len(LOJAS))
