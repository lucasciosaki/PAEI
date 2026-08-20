import socket
import sys
import time
import threading
import random
from common import (
    MSG_CON, MSG_ACK, MSG_DAT,
    format_message, parse_message, receive_messages
)

HOST = "127.0.0.1"
PORT = 5000

# Estado compartilhado para o valor do sensor

current_val_lock = threading.Lock()
current_val = 0.0

def input_thread_func():
    """
    Thread que permite o usuário inserir manualmente a leitura do sensor
    aceita valores numericos pelo terminal
    """
    global current_val
    while True:
        try:
            line = sys.stdin.readline()
            if not line:
                break
            line = line.strip()
            if line:
                try:
                    new_val = float(line)
                    with current_val_lock:
                        current_val = new_val
                    print(f" >>> [MANUAL] Leitura atualizada para: {current_val:.2f}")
                except ValueError:
                    print(" >>> [ERRO] Insira um número válido")
        except Exception as e:
            print(f" >>> [ERRO] Input thread exception: {e}")
            break

def start_sensor():
    global current_val
    
    if len(sys.argv) < 4:
        print("Uso: python sensor.py <ID> <TIPO_SENSOR> <VALOR_INICIAL>")
        print("Exemplo: python sensor.py TEMP_01 SENSOR_TEMP 25.0")
        print("Tipos validos de sendores: SENSOR_TEMP, SENSOR_UMID, SENSOR_CO2")
        sys.exit(1)
        
    id_emissor = sys.argv[1]
    sensor_type = sys.argv[2]
    try:
        current_val = float(sys.argv[3])
    except ValueError:
        print("Erro: Valor inicial precisa ser numérico.")
        sys.exit(1)
        
    if sensor_type not in ["SENSOR_TEMP", "SENSOR_UMID", "SENSOR_CO2"]:
        print(f"Tipo de sensor inválido'{sensor_type}'. Permitidos: SENSOR_TEMP, SENSOR_UMID, SENSOR_CO2.")

    # Cria socket TCP
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.connect((HOST, PORT))
        print(f"============================================================")
        print(f"   PAEI SENSOR {id_emissor} ({sensor_type}) INICIANDO")
        print(f"   Conectado ao Gerenciador em {HOST}:{PORT}")
        print(f"   Para sobrescrever leitura, digite um numero e ENTER.")
        print(f"============================================================")
    except Exception as e:
        print(f" Falha ao conectar com o Gerenciador em {HOST}:{PORT}: {e}")
        sys.exit(1)
        
    # Envia mensagem de conexão e identificação (CON)
    con_msg = format_message(MSG_CON, id_emissor, sensor_type)
    try:
        sock.sendall(con_msg.encode("utf-8"))
        print(f" [ENVIADO] {con_msg.strip()}")
    except Exception as e:
        print(f"Falha ao enviar mensagem CON : {e}")
        sock.close()
        sys.exit(1)
        
    # Espera pelo ACK do Gerenciador
    buffer = [bytearray()]
    ack_received = False
    
    try:
        # Loop até receber o ACK
        while not ack_received:
            messages = receive_messages(sock, buffer)
            if messages is None:
                sock.close()
                sys.exit(1)
                
            for msg_str in messages:
                print(f" [RECEBIDO] {msg_str}")
                parsed = parse_message(msg_str)
                if parsed:
                    tipo_msg, id_emiss, body_parts = parsed
                    if tipo_msg == MSG_ACK:
                        status = body_parts[0] if len(body_parts) > 0 else ""
                        if status == "SUCCESS":
                            print(" [INFO] Conexão reconhecida pelo Gerenciador.")
                            ack_received = True
                            break
                        else:
                            sock.close()
                            sys.exit(1)
    except Exception as e:
        print(f"Erro recebendo ACK: {e}")
        sock.close()
        sys.exit(1)
        
    # Inicia thread de input manual de leitura
    t = threading.Thread(target=input_thread_func, daemon=True)
    t.start()
    
    # Loop periodico para envio de DATs
    try:
        while True:
            with current_val_lock:
                val_to_send = current_val
                # Simulação, altera um pouco os valores a cada leitura
                drift = random.uniform(-0.1, 0.1)
                current_val += drift
                
            dat_msg = format_message(MSG_DAT, id_emissor, f"{val_to_send:.2f}")
            sock.sendall(dat_msg.encode("utf-8"))
            print(f" [ENVIADO] {dat_msg.strip()}")
            
            time.sleep(1.0)
    except KeyboardInterrupt:
        print("\n Desligando sensor...")
    except Exception as e:
        print(f"\n [ERRO] Erro no loop de envio: {e}")
    finally:
        sock.close()

if __name__ == "__main__":
    start_sensor()
