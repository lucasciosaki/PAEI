import socket
import sys
from common import (
    MSG_CON, MSG_ACK, MSG_CMD,
    format_message, parse_message, receive_messages
)

HOST = "127.0.0.1"
PORT = 5000

def start_actuator():
    if len(sys.argv) < 3:
        print("Usage: python atuador.py <ID> <ACTUATOR_TYPE>")
        print("Example: python atuador.py AQU_01 ACT_AQUE")
        print("Valid actuator types: ACT_AQUE, ACT_RESF, ACT_IRRIG, ACT_CO2")
        sys.exit(1)
        
    id_emissor = sys.argv[1]
    actuator_type = sys.argv[2]
    
    # Representação do estado: 0 = OFF, 1 = ON
   
    current_state = 0
    
    # Cria socket TCP
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.connect((HOST, PORT))
        print(f"============================================================")
        print(f"   PAEI ATUADOR {id_emissor} ({actuator_type}) INICIANDO")
        print(f"   Conectado ao Gerenciador em {HOST}:{PORT}")
        print(f"   Estado atual: {'OFF' if current_state == 0 else 'ON'} ({current_state})")
        print(f"============================================================")
    except Exception as e:
        print(f" Falha ao conectar com o Gerenciador em {HOST}:{PORT}: {e}")
        sys.exit(1)
        
   # Envia mensagem de conexão e identificação (CON)
    con_msg = format_message(MSG_CON, id_emissor, actuator_type)
    try:
        sock.sendall(con_msg.encode("utf-8"))
        print(f" [ENVIADO] {con_msg.strip()}")
    except Exception as e:
        print(f" Falha ao enviar mensagem CON: {e}")
        sock.close()
        sys.exit(1)
        
    # Espera ACK e então espera comandos CMD
    buffer = [bytearray()]
    ack_received = False
    
    try:
        while True:
            messages = receive_messages(sock, buffer)
            if messages is None:
                print(" [DISCONN] Conexão encerrada pelo Gerenciador")
                break
                
            for msg_str in messages:
                print(f" [RECEBIDO] {msg_str}")
                parsed = parse_message(msg_str)
                if not parsed:
                    print(f" [ERRO] Mensagem recebida mal formatada: {msg_str}")
                    continue
                    
                tipo_msg, id_emiss, body_parts = parsed
                
                if not ack_received:
                   
                    if tipo_msg == MSG_ACK:
                        status = body_parts[0] if len(body_parts) > 0 else ""
                        if status == "SUCCESS":
                            print(" [INFO] Conexão reconhecida pelo Gerenciador")
                            ack_received = True
                        else:
                            
                            sock.close()
                            sys.exit(1)
                else:
                  
                    if tipo_msg == MSG_CMD:
                        if len(body_parts) < 1:
                            print(" [ERRO] Mensagem CMD faltando estado")
                            continue
                            
                        try:
                            new_state = int(body_parts[0])
                            if new_state in [0, 1]:
                                if new_state != current_state:
                                    current_state = new_state
                                    state_str = "ON" if current_state == 1 else "OFF"
                                    print(f"[MUDANÇA ESTADO] Atuador {id_emissor} no estado {state_str} ({current_state})")
                                else:
                                    print(f" [INFO] Recebido comando de estado {new_state}, mas já está nele.")
                            else:
                                print(f" [ERRO] Estado invalido no CMD: {new_state}")
                        except ValueError:
                            print(f" [ERRO] Estado invalido no  CMD: {body_parts[0]}")
                    else:
                        print(f"Mensagem recebida invalida: {tipo_msg}")
                        
    except KeyboardInterrupt:
        print("\n Desligando Atuador...")
    except Exception as e:
        print(f"\n [ERRO] Eror no loop do atuador: {e}")
    finally:
        sock.close()

if __name__ == "__main__":
    start_actuator()
