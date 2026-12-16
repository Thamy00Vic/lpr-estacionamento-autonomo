import os
import re
import sys
import cv2
import pytesseract
import requests

# Configurações do ambiente e parâmetros de processamento
TESSERACT_PATH = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
API_URL = "http://localhost:3000/api/lpr/registrar"

LARGURA_PROCESSAMENTO = 800
PROPORCAO_MIN_PLACA = 2.0
PROPORCAO_MAX_PLACA = 4.5
TESSERACT_CONFIG = r"--oem 3 --psm 7 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"

pytesseract.pytesseract.tesseract_cmd = TESSERACT_PATH


def corrigir_e_validar_placa(texto_bruto: str) -> tuple[str, bool]:
    """
    Normaliza o texto do OCR, aplica janela deslizante de 7 caracteres para
    descartar ruídos de borda e corrige ambiguidades visuais conforme a posição
    nos padrões Brasil (AAA0000) e Mercosul (AAA0A00).
    """
    limpo = re.sub(r"[^A-Z0-9]", "", texto_bruto.upper())

    padrao_antigo = r"^[A-Z]{3}[0-9]{4}$"
    padrao_mercosul = r"^[A-Z]{3}[0-9][A-Z][0-9]{2}$"

    mapa_para_letra = {"0": "O", "1": "I", "2": "Z", "5": "S", "8": "B"}
    mapa_para_numero = {"O": "0", "Q": "0", "D": "0", "I": "1", "L": "1", "Z": "2", "S": "5", "B": "8"}

    for i in range(max(1, len(limpo) - 6)):
        candidata = limpo[i : i + 7]
        if len(candidata) < 7:
            continue

        chars = list(candidata)
        for pos in (0, 1, 2):
            chars[pos] = mapa_para_letra.get(chars[pos], chars[pos])
        for pos in (3, 5, 6):
            chars[pos] = mapa_para_numero.get(chars[pos], chars[pos])

        placa_corrigida = "".join(chars)
        if re.match(padrao_antigo, placa_corrigida) or re.match(padrao_mercosul, placa_corrigida):
            return placa_corrigida, True

    return limpo, False


def extrair_recorte_placa(imagem_cinza):
    """Localiza o contorno retangular com proporção compatível com placa veicular."""
    suavizada = cv2.bilateralFilter(imagem_cinza, 11, 17, 17)
    bordas = cv2.Canny(suavizada, 30, 200)

    contornos, _ = cv2.findContours(bordas, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    contornos = sorted(contornos, key=cv2.contourArea, reverse=True)[:10]

    for contorno in contornos:
        perimetro = cv2.arcLength(contorno, True)
        aproximacao = cv2.approxPolyDP(contorno, 0.018 * perimetro, True)

        if len(aproximacao) == 4:
            x, y, w, h = cv2.boundingRect(aproximacao)
            proporcao = w / float(h)
            if PROPORCAO_MIN_PLACA <= proporcao <= PROPORCAO_MAX_PLACA:
                return imagem_cinza[y : y + h, x : x + w]

    return None


def enviar_para_api(placa: str) -> None:
    """Envia a placa validada para o serviço de controle de cancela em Node.js."""
    try:
        resposta = requests.post(API_URL, json={"placa": placa}, timeout=3)
        dados = resposta.json()
        print(f"[API {resposta.status_code}] {dados.get('mensagem', dados)}")
    except requests.exceptions.ConnectionError:
        print("[AVISO] API Node offline em http://localhost:3000 — leitura executada apenas localmente.")
    except Exception as erro:
        print(f"[ERRO API] Falha ao registrar placa: {erro}")


def processar_placa(caminho_imagem: str, integrar_api: bool = True, salvar_debug: bool = False) -> dict | None:
    imagem = cv2.imread(caminho_imagem)
    if imagem is None:
        print(f"[ERRO] Imagem não encontrada: {caminho_imagem}")
        return None

    # Padroniza largura para reduzir consumo de memória e estabilizar detecção de bordas
    altura_orig, largura_orig = imagem.shape[:2]
    nova_altura = int((LARGURA_PROCESSAMENTO / largura_orig) * altura_orig)
    redimensionada = cv2.resize(imagem, (LARGURA_PROCESSAMENTO, nova_altura))
    cinza = cv2.cvtColor(redimensionada, cv2.COLOR_BGR2GRAY)

    recorte = extrair_recorte_placa(cinza)
    if recorte is None:
        print("[INFO] Nenhum contorno compatível com placa foi detectado.")
        return None

    recorte_ampliado = cv2.resize(recorte, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    _, placa_binaria = cv2.threshold(recorte_ampliado, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

    if salvar_debug:
        pasta_script = os.path.dirname(os.path.abspath(__file__))
        cv2.imwrite(os.path.join(pasta_script, "debug_placa_recortada.jpg"), placa_binaria)

    texto_bruto = pytesseract.image_to_string(placa_binaria, config=TESSERACT_CONFIG)
    placa_final, eh_valida = corrigir_e_validar_placa(texto_bruto)

    print(f"Leitura OCR: '{texto_bruto.strip()}' -> Placa: '{placa_final}' (Válida: {eh_valida})")

    if eh_valida and integrar_api:
        enviar_para_api(placa_final)

    return {"placa": placa_final, "valida": eh_valida}


if __name__ == "__main__":
    pasta_atual = os.path.dirname(os.path.abspath(__file__))
    caminho_padrao = os.path.join(pasta_atual, "..", "imagens_teste", "carro_teste.jpg")
    caminho_alvo = sys.argv[1] if len(sys.argv) > 1 else caminho_padrao

    processar_placa(caminho_alvo, salvar_debug=True)