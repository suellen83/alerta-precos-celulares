import os
import re
import time
import requests
import unicodedata

# CONFIGURACAO
APIFY_TASK_ID = "l7aZcoef5b0AyVmdP"

PRECO_ALVO = {
    "Galaxy A57": 2200,
    "Moto G86": 1500,
    "Edge 60 Pro": 2000,
    "Edge 70 Fusion": 2300,
    "Galaxy S25": 2500,
}

LOJAS_CONFIAVEIS = [
    "magalu",
    "casas bahia",
    "amazon.com.br - retail",
    "kabum!",
    "motorola",
]

def normalizar(texto):
    texto = str(texto or "").lower()
    texto = unicodedata.normalize("NFD", texto)
    return "".join(
        c for c in texto
        if unicodedata.category(c) != "Mn"
    )

def tem_memoria(texto, quantidade):
    padrao = rf"\b{quantidade}\s*gb\s*(?:de\s*)?(?:ram|memoria ram)\b"
    return re.search(padrao, texto) is not None

def tem_armazenamento(texto, quantidade):
    padrao = rf"\b{quantidade}\s*gb\b"
    return re.search(padrao, texto) is not None

def identificar_modelo(titulo):
    t = normalizar(titulo)

    if "galaxy a57" in t and tem_armazenamento(t, 256) and tem_memoria(t, 8):
        return "Galaxy A57"

    if "g86" in t and "moto" in t and tem_armazenamento(t, 256) and tem_memoria(t, 8):
        return "Moto G86"

    if "edge 60 pro" in t and tem_armazenamento(t, 512) and tem_memoria(t, 12):
        return "Edge 60 Pro"

    if "edge 70 fusion" in t and tem_armazenamento(t, 256) and tem_memoria(t, 12):
        return "Edge 70 Fusion"

    if (
        "galaxy s25" in t
        and not any(x in t for x in ["fe", "plus", "ultra", "edge"])
        and tem_armazenamento(t, 256)
        and tem_memoria(t, 12)
    ):
        return "Galaxy S25"

    return None

def enviar_telegram(mensagem):
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    chat_id = os.environ["TELEGRAM_CHAT_ID"]

    url = f"https://api.telegram.org/bot{token}/sendMessage"

    resposta = requests.post(
        url,
        json={"chat_id": chat_id, "text": mensagem},
        timeout=30,
    )
    resposta.raise_for_status()

def executar_apify():
    token = os.environ["APIFY_API_TOKEN"]
    headers = {"Authorization": f"Bearer {token}"}

    url = f"https://api.apify.com/v2/actor-tasks/{APIFY_TASK_ID}/runs"

    print("Iniciando consulta no Apify...")

    resposta = requests.post(
        url,
        headers=headers,
        params={"waitForFinish": 300},
        timeout=330,
    )
    resposta.raise_for_status()

    dados = resposta.json()["data"]
    run_id = dados["id"]
    status = dados["status"]

    for tentativa in range(30):
        if status in ["SUCCEEDED", "FAILED", "ABORTED", "TIMED-OUT"]:
            break

        print("Aguardando Apify concluir...")
        time.sleep(20)

        consulta = requests.get(
            f"https://api.apify.com/v2/actor-runs/{run_id}",
            headers=headers,
            timeout=30,
        )
        consulta.raise_for_status()

        dados = consulta.json()["data"]
        status = dados["status"]

    if status != "SUCCEEDED":
        raise RuntimeError(f"Apify terminou com status: {status}")

    dataset_id = dados.get("defaultDatasetId")

    if not dataset_id:
        raise RuntimeError("Apify nao informou o Dataset.")

    print("Consulta concluida. Lendo resultados...")

    resultado = requests.get(
        f"https://api.apify.com/v2/datasets/{dataset_id}/items",
        headers=headers,
        params={"clean": "true", "format": "json"},
        timeout=60,
    )
    resultado.raise_for_status()

    return resultado.json()

def main():
    produtos = executar_apify()

    print(f"\nTOTAL DE RESULTADOS: {len(produtos)}")

    melhores_ofertas = {}

    for produto in produtos:
        titulo = produto.get("title", "")
        moeda = str(produto.get("currency", "")).upper()
        condicao = normalizar(produto.get("condition", ""))
        loja_original = produto.get("merchant", "")
        loja = normalizar(loja_original)

        preco_texto = (
            produto.get("priceNumeric")
            or produto.get("price")
        )

        print("\n------------------------------")
        print("PRODUTO:", titulo)
        print("PRECO:", preco_texto)
        print("LOJA:", loja_original)
        print("MOEDA:", moeda)
        print("CONDICAO:", condicao)

        modelo = identificar_modelo(titulo)

        if not modelo:
            print("REJEITADO: modelo ou memoria nao identificados.")
            continue

        print("MODELO IDENTIFICADO:", modelo)

        try:
            preco = float(preco_texto)
        except (TypeError, ValueError):
            print("REJEITADO: preco invalido.")
            continue

        if moeda != "BRL":
            print("REJEITADO: moeda diferente de BRL.")
            continue

        if condicao != "new":
            print("REJEITADO: condicao nao identificada como novo.")
            continue

        if not any(x in loja for x in LOJAS_CONFIAVEIS):
            print("REJEITADO: loja fora da lista confiavel.")
            continue

        if preco <= 0 or preco > PRECO_ALVO[modelo]:
            print("REJEITADO: preco acima do preco-alvo.")
            continue

        oferta = {
            "titulo": titulo,
            "preco": preco,
            "loja": loja_original,
            "link": (
                produto.get("url")
                or produto.get("productUrl")
                or produto.get("link")
                or ""
            ),
        }

        atual = melhores_ofertas.get(modelo)

        if atual is None or preco < atual["preco"]:
            melhores_ofertas[modelo] = oferta

        print("OFERTA VALIDA!")

    print("\n========== RESUMO ==========")

    if not melhores_ofertas:
        print("Nenhuma oferta valida abaixo dos precos-alvo.")
        return

    for modelo, oferta in melhores_ofertas.items():
        mensagem = (
            f"OFERTA ENCONTRADA!\n\n"
            f"Celular: {modelo}\n"
            f"Produto: {oferta['titulo']}\n"
            f"Preco: R$ {oferta['preco']:.2f}\n"
            f"Loja: {oferta['loja']}\n"
            f"Seu preco-alvo: R$ {PRECO_ALVO[modelo]:.2f}\n"
            f"Link: {oferta['link'] or 'Link nao fornecido pelo Apify'}"
        )
