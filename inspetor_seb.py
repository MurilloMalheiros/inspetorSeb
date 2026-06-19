import cv2
import numpy as np
import mss
import time
import winsound
import json
import win32gui
import win32con
import win32api
import threading

from google import genai
from google.genai import types
from PIL import Image

# ==========================================
# 1. CONFIGURAÇÕES
# ==========================================

CHAVE_GEMINI = "chave de api aqui"
INTERVALO_API = 5           # Segundos mínimos entre chamadas ao Gemini (cooldown)
NOME_JANELA = "Lente de Inspecao"

# Sensibilidade da detecção local de presença de veículo
# Percentual mínimo de pixels "diferentes" na zona da caçamba para considerar que tem algo
LIMIAR_PRESENCA = 0.08      # 8% dos pixels com movimento/diferença = veículo presente
LIMIAR_DIFF_PIXEL = 40      # Diferença mínima de intensidade por pixel para contar

# ==========================================
# 2. FUNÇÃO PARA EXIBIR POPUP
# ==========================================
def exibir_popup_notificacao(placa, status):
    """Exibe o alerta do Windows em segundo plano"""
    if placa.lower() == "desconhecida" or not placa:
        mensagem = f"🚚 Veículo Identificado!\n\n⚠️ Não foi possível detectar a placa de jeito nenhum.\n📊 Status da Caçamba: {status}"
        titulo = "Alerta: Placa Não Detectada"
        tipo_caixa = win32con.MB_OK | win32con.MB_ICONWARNING | win32con.MB_TOPMOST
    else:
        mensagem = f"🚚 Veículo Identificado com Sucesso!\n\n📝 Placa: {placa}\n📊 Status da Caçamba: {status}"
        titulo = "Confirmação de Identificação"
        tipo_caixa = win32con.MB_OK | win32con.MB_ICONINFORMATION | win32con.MB_TOPMOST

    win32api.MessageBox(0, mensagem, titulo, tipo_caixa)


# ==========================================
# 3. FUNÇÃO: DETECÇÃO LOCAL DE PRESENÇA
# ==========================================
def detectar_veiculo_local(frame_atual, frame_referencia):
    """
    Compara o frame atual com o frame de referência (balança vazia).
    Retorna True se houver diferença significativa (indica veículo presente).
    
    Lógica:
    - Converte ambos para escala de cinza
    - Calcula diferença absoluta pixel a pixel
    - Se X% dos pixels tiver diferença > LIMIAR_DIFF_PIXEL, considera veículo presente
    """
    if frame_referencia is None:
        return False  # Sem referência ainda, não dispara

    gray_atual = cv2.cvtColor(frame_atual, cv2.COLOR_BGR2GRAY)
    gray_ref   = cv2.cvtColor(frame_referencia, cv2.COLOR_BGR2GRAY)

    # Garante mesmo tamanho (pode variar se a janela for redimensionada)
    if gray_atual.shape != gray_ref.shape:
        gray_ref = cv2.resize(gray_ref, (gray_atual.shape[1], gray_atual.shape[0]))

    diff = cv2.absdiff(gray_atual, gray_ref)
    _, mask = cv2.threshold(diff, LIMIAR_DIFF_PIXEL, 255, cv2.THRESH_BINARY)

    total_pixels    = mask.size
    pixels_diff     = np.count_nonzero(mask)
    proporcao_diff  = pixels_diff / total_pixels

    return proporcao_diff > LIMIAR_PRESENCA


# ==========================================
# 4. INICIALIZAÇÃO
# ==========================================
print("Inicializando conexão com a IA...")
client = genai.Client(api_key="Chave de api aqui")

cv2.namedWindow(NOME_JANELA, cv2.WINDOW_NORMAL)
cv2.resizeWindow(NOME_JANELA, 800, 600)
cv2.imshow(NOME_JANELA, np.zeros((600, 800, 3), dtype=np.uint8))
cv2.waitKey(1)

hwnd = win32gui.FindWindow(None, NOME_JANELA)
if hwnd:
    ex_style = win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
    win32gui.SetWindowLong(hwnd, win32con.GWL_EXSTYLE, ex_style | win32con.WS_EX_LAYERED)
    win32gui.SetLayeredWindowAttributes(hwnd, win32api.RGB(0, 0, 0), 0, win32con.LWA_COLORKEY)
    win32gui.SetWindowPos(hwnd, win32con.HWND_TOPMOST, 0, 0, 0, 0, win32con.SWP_NOMOVE | win32con.SWP_NOSIZE)

print("[OK] Lente mágica iniciada! Alinhe as câmeras dentro dos quadrados coloridos.")
print("[INFO] Os primeiros 3 segundos capturam a referência de balança VAZIA. Mantenha livre!")

# ==========================================
# 5. ESTADO
# ==========================================
ultima_placa         = "Aguardando..."
ultimo_status        = "Aguardando..."
cor_alerta           = (0, 255, 0)
ultimo_tempo_analise = 0
exibir_aviso_detectado = False
tempo_aviso          = 0

# Estado anterior para comparar e evitar re-envio do mesmo resultado
placa_anterior       = None
status_anterior      = None
veiculo_estava_presente = False  # Rastreia se já havia veículo no ciclo anterior

# Frame de referência da balança vazia (capturado no início)
frame_referencia_cacamba = None
referencia_coletada      = False
tempo_inicio             = time.time()
TEMPO_COLETA_REFERENCIA  = 3  # Segundos para coletar a referência


# ==========================================
# 6. LOOP PRINCIPAL
# ==========================================
with mss.MSS() as sct:
    while True:
        try:
            rect = win32gui.GetClientRect(hwnd)
            w, h = rect[2], rect[3]
            x, y = win32gui.ClientToScreen(hwnd, (0, 0))
        except Exception:
            break

        if w <= 0 or h <= 0:
            time.sleep(0.1)
            continue

        area_captura = {"top": y, "left": x, "width": w, "height": h}
        sct_img = sct.grab(area_captura)
        frame_capturado = cv2.cvtColor(np.array(sct_img), cv2.COLOR_BGRA2BGR)

        tempo_atual = time.time()
        vidro_transparente = np.zeros((h, w, 3), dtype=np.uint8)

        meio_w, meio_h = w // 2, h // 2

        # Zona da Caçamba (Canto Superior Direito)
        cv2.rectangle(vidro_transparente, (meio_w, 0), (w, meio_h), (255, 0, 255), 2)
        cv2.putText(vidro_transparente, "ALVO: CACAMBA", (meio_w + 10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 0, 255), 2)
        crop_cacamba = frame_capturado[0:meio_h, meio_w:w]

        # Zona da Placa (Canto Inferior Esquerdo)
        cv2.rectangle(vidro_transparente, (0, meio_h), (meio_w, h), (0, 255, 255), 2)
        cv2.putText(vidro_transparente, "ALVO: PLACA", (10, meio_h + 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
        crop_placa = frame_capturado[meio_h:h, 0:meio_w]

        # ==========================================
        # 7. COLETA DE REFERÊNCIA (BALANÇA VAZIA)
        # ==========================================
        if not referencia_coletada:
            segundos_restantes = TEMPO_COLETA_REFERENCIA - int(tempo_atual - tempo_inicio)
            msg_ref = f"Calibrando... {max(0, segundos_restantes)}s"
            cv2.rectangle(vidro_transparente, (10, 10), (400, 60), (0, 80, 180), -1)
            cv2.putText(vidro_transparente, msg_ref, (20, 45), cv2.FONT_HERSHEY_DUPLEX, 1, (255, 255, 255), 2)

            if (tempo_atual - tempo_inicio) >= TEMPO_COLETA_REFERENCIA:
                # Usa a média de alguns frames seria ideal, mas um frame já resolve bem
                frame_referencia_cacamba = crop_cacamba.copy()
                referencia_coletada = True
                print("[OK] Referência de balança vazia capturada!")

            cv2.imshow(NOME_JANELA, vidro_transparente)
            cv2.waitKey(1)
            continue  # Não processa nada até ter a referência

        # ==========================================
        # 8. DETECÇÃO LOCAL: TEM VEÍCULO?
        # ==========================================
        veiculo_detectado_local = detectar_veiculo_local(crop_cacamba, frame_referencia_cacamba)

        # Indicador visual do sensor local
        cor_sensor = (0, 200, 0) if veiculo_detectado_local else (80, 80, 80)
        cv2.circle(vidro_transparente, (w - 30, 30), 12, cor_sensor, -1)
        cv2.putText(vidro_transparente, "Sensor", (w - 90, 55), cv2.FONT_HERSHEY_SIMPLEX, 0.45, cor_sensor, 1)

        # ==========================================
        # 9. DECIDE SE CHAMA O GEMINI
        # ==========================================
        # Condições para chamar:
        # A) Veículo detectado localmente
        # B) E (veículo é NOVO — não estava antes, OU status/placa mudaram desde última leitura)
        # C) E passou o cooldown mínimo entre chamadas

        veiculo_e_novo     = veiculo_detectado_local and not veiculo_estava_presente
        cooldown_ok        = (tempo_atual - ultimo_tempo_analise) > INTERVALO_API

        # Re-analisa se o veículo sumiu e voltou (novo veículo na balança)
        # ou se está há muito tempo parado (caso o Gemini tenha errado antes)
        REANALISE_PERIODICA = 60  # segundos — re-analisa mesmo veículo se ficar muito tempo
        veiculo_parado_longo = (
            veiculo_detectado_local
            and veiculo_estava_presente
            and (tempo_atual - ultimo_tempo_analise) > REANALISE_PERIODICA
        )

        deve_chamar_gemini = (
            veiculo_detectado_local
            and cooldown_ok
            and (veiculo_e_novo or veiculo_parado_longo)
        )

        if deve_chamar_gemini:
            img_cacamba = Image.fromarray(cv2.cvtColor(crop_cacamba, cv2.COLOR_BGR2RGB))
            img_placa   = Image.fromarray(cv2.cvtColor(crop_placa,   cv2.COLOR_BGR2RGB))

            ultima_placa  = "Lendo..."
            ultimo_status = "Avaliando..."

            prompt = """
            Você está monitorando duas câmeras de segurança de uma balança de caminhões.
            A primeira imagem foca na CAÇAMBA. A segunda imagem foca na PLACA.
            A balança pode estar VAZIA no momento, se a caçamba estiver carregada
            tente identificar qual o material, sempre será algum tipo de brita, mas preciso
            saber se é brita 0, 1, 2 ou lavagem. Se a caçamba conter qualquer coisa tipo um pneu ou restos de outras cargas
            classifique-a como SUJO. No json o status carregado deve retornar o tipo de carga também.

            Retorne um JSON estrito com as seguintes chaves:
            1. "veiculo_presente": true se houver um caminhão, false se a balança estiver vazia.
            2. "placa": O número da placa (se ilegível ou vazio, responda 'Desconhecida').
            3. "status": Status da caçamba ('Vazio', 'Sujo', 'Carregado - brita 0', 'Carregado - brita 1', 'Carregado - brita 2', 'Carregado - lavagem', ou 'Sem Visao').
            """

            conteudos_gemini = [prompt, img_cacamba, img_placa]

            try:
                resposta = client.models.generate_content(
                    model='gemini-2.5-flash',
                    contents=conteudos_gemini,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                    )
                )

                dados = json.loads(resposta.text)

                veiculo_confirmado = dados.get("veiculo_presente", False)
                nova_placa         = dados.get("placa", "Desconhecida")
                novo_status        = dados.get("status", "Desconhecido")

                if veiculo_confirmado:
                    # Verifica se realmente mudou algo em relação ao último resultado
                    resultado_mudou = (nova_placa != placa_anterior) or (novo_status != status_anterior)

                    ultima_placa  = nova_placa
                    ultimo_status = novo_status

                    if novo_status == "Vazio":
                        cor_alerta = (0, 255, 0)
                    elif "Carregado" in novo_status:
                        cor_alerta = (0, 0, 255)
                    else:
                        cor_alerta = (0, 255, 255)

                    if resultado_mudou:
                        print(f"[NOVO] Caminhão Detectado! PLACA: {ultima_placa} | STATUS: {ultimo_status}")

                        if "Carregado" in novo_status:
                            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
                            exibir_aviso_detectado = True
                            tempo_aviso = tempo_atual

                        threading.Thread(
                            target=exibir_popup_notificacao,
                            args=(ultima_placa, ultimo_status),
                            daemon=True
                        ).start()

                        # Atualiza o estado anterior
                        placa_anterior  = nova_placa
                        status_anterior = novo_status
                    else:
                        print(f"[IGUAL] Mesmo caminhão/status, sem popup. PLACA: {ultima_placa} | STATUS: {ultimo_status}")

                else:
                    # Gemini confirmou que não há veículo (falso positivo do sensor local)
                    ultima_placa  = "Nenhum Veículo"
                    ultimo_status = "Aguardando..."
                    cor_alerta    = (150, 150, 150)
                    print("[INFO] Sensor local disparou mas Gemini não confirmou veículo.")

            except Exception as e:
                print(f"Erro no Gemini: {e}")
                if '429' in str(e):
                    ultimo_tempo_analise = tempo_atual + 60

            ultimo_tempo_analise = time.time()

        # Quando veículo some, reseta o estado para permitir detectar o próximo
        if not veiculo_detectado_local and veiculo_estava_presente:
            print("[INFO] Veículo saiu da balança. Resetando estado.")
            placa_anterior   = None
            status_anterior  = None
            ultima_placa     = "Aguardando..."
            ultimo_status    = "Aguardando..."
            cor_alerta       = (0, 255, 0)

        # Atualiza rastreamento de presença
        veiculo_estava_presente = veiculo_detectado_local

        # ==========================================
        # 10. INTERFACE
        # ==========================================
        cv2.rectangle(vidro_transparente, (10, 10), (450, 110), (30, 30, 30), -1)
        cv2.putText(vidro_transparente, f"PLACA: {ultima_placa}",   (20, 50),  cv2.FONT_HERSHEY_DUPLEX, 1, (255, 255, 255), 2)
        cv2.putText(vidro_transparente, f"STATUS: {ultimo_status}", (20, 95),  cv2.FONT_HERSHEY_DUPLEX, 1, cor_alerta, 2)

        if exibir_aviso_detectado and (tempo_atual - tempo_aviso) < 3.0:
            cv2.rectangle(vidro_transparente, (10, 130), (450, 180), (0, 0, 255), -1)
            cv2.putText(vidro_transparente, "!!! ALERTA DE CARGA !!!", (30, 165), cv2.FONT_HERSHEY_DUPLEX, 0.9, (255, 255, 255), 2)

        cv2.imshow(NOME_JANELA, vidro_transparente)

        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

cv2.destroyAllWindows()