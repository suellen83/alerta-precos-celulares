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
    texto = "".join(c for c in texto if unicodedata.category(c) != "Mn")
    return texto

def tem_memoria(texto, quantidade):
    padrao = rf"\b{quantidade}\s*gb\s*(?:de\s*)?(?:ram|memoria ram)\b"
    return re.search(padrao, texto) is not None

def tem_armazenamento(texto, quantidade):
    padrao = rf"\b{quantidade}\s*gb\s*(?:de\s*)?(?:armazenamento|interno|rom)?\b"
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

    # Aguarda a conclusao caso a tarefa ainda esteja executando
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
        raise RuntimeError(f"A tarefa Apify terminou com status: {status}")

    dataset_id = dados.get("defaultDatasetId")

    if not dataset_id:
        raise RuntimeError("O Apify nao informou o Dataset.")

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

    melhores_ofertas = {}

    for produto in produtos:
        titulo = produto.get("title", "")
        modelo = identificar_modelo(titulo)

        if not modelo:
            continue

        moeda = str(produto.get("currency", "")).upper()
        condicao = normalizar(produto.get("condition", ""))
        loja = normalizar(produto.get("merchant", ""))

        try:
            preco = float(
                produto.get("priceNumeric")
                or produto.get("price")
            )
        except (TypeError, ValueError):
            continue

        if moeda != "BRL" or condicao != "new":
            continue

        if not any(loja == normalizar(x) for x in LOJAS_CONFIAVEIS):
            continue

        if preco <= 0 or preco > PRECO_ALVO[modelo]:
            continue

        oferta = {
    "titulo": titulo,
    "preco": preco,
    "loja": produto.get("merchant", ""),
    "link": produto.get("url") or produto.get("productUrl") or produto.get("link") or "",
}

        atual = melhores_ofertas.get(modelo)

        if atual is None or preco < atual["preco"]:
            melhores_ofertas[modelo] = oferta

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

        enviar_telegram(mensagem)
        print(f"Alerta enviado: {modelo}")

if __name__ == "__main__":
    main()
