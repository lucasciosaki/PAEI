import socket
import sys
from common import (
    MSG_CON, MSG_ACK, MSG_REQ, MSG_RES, MSG_ALT,
    format_message, parse_message, receive_messages
)

HOST = "127.0.0.1"
PORT = 5000

def get_connection(client_id):
    """
    Conecta com o Gerenciador a partir do CON e ACK
    Retorna o objeto socket
    """
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.connect((HOST, PORT))
    except Exception as e:
        print(f"Falha ao conectar com Gerenciador em {HOST}:{PORT}: {e}")
        sys.exit(1)
        
    # Envia CON
    con_msg = format_message(MSG_CON, client_id, "CLIENT")
    try:
        sock.sendall(con_msg.encode("utf-8"))
        print(f" [ENVIADO] {con_msg.strip()}")
    except Exception as e:
        print(f" Falha ao enviar CON: {e}")
        sock.close()
        sys.exit(1)
        
    # Espera o ACK
    buffer = [bytearray()]
    try:
        while True:
            messages = receive_messages(sock, buffer)
            if messages is None:
                print("  Conexão fechada pelo Gerenciador enquanto aguardava ACK.")
                sock.close()
                sys.exit(1)
                
            for msg_str in messages:
                print(f" [RECEBIDO] {msg_str}")
                parsed = parse_message(msg_str)
                if parsed:
                    tipo_msg, _, body_parts = parsed
                    if tipo_msg == MSG_ACK:
                        status = body_parts[0] if len(body_parts) > 0 else ""
                        if status == "SUCCESS":
                            return sock
                        else:
                            print(f" Conexão rejeitada pelo Gerenciador: {status}")
                            sock.close()
                            sys.exit(1)
    except Exception as e:
        sock.close()
        sys.exit(1)

def query_sensor(sock, client_id, target_sensor):
    """
    Envia mensagem REQ e retorna a resposta da leitura

    """
    req_msg = format_message(MSG_REQ, client_id, target_sensor)
    try:
        sock.sendall(req_msg.encode("utf-8"))
        print(f" [ENVIADO] {req_msg.strip()}")
    except Exception as e:
        print(f" [ERRO] Falha ao enviar REQ: {e}")
        return None
        
    buffer = [bytearray()]
    try:
        while True:
            messages = receive_messages(sock, buffer)
            if messages is None:
                print(" [ERRO] Conexão fechada pelo Gerenciador.")
                return None
                
            for msg_str in messages:
                print(f" [RECEBIDO] {msg_str}")
                parsed = parse_message(msg_str)
                if parsed:
                    tipo_msg, _, body_parts = parsed
                    if tipo_msg == MSG_RES:
                        if len(body_parts) >= 2:
                            sensor_id, val = body_parts[0], body_parts[1]
                            return sensor_id, val
    except Exception as e:
        print(f" [ERRO] Erro recebendo RES: {e}")
        return None

def alter_parameters(sock, client_id, param, val_min, val_max, margem):
    """
    Envia mensagem ALT e retorna status do ACK
    """
    alt_msg = format_message(MSG_ALT, client_id, param, val_min, val_max, margem)
    try:
        sock.sendall(alt_msg.encode("utf-8"))
        print(f" [ENVIADO] {alt_msg.strip()}")
    except Exception as e:
        print(f" [ERRO] Falha ao enviar ALT: {e}")
        return None
        
    buffer = [bytearray()]
    try:
        while True:
            messages = receive_messages(sock, buffer)
            if messages is None:
                print(" [ERRO] Conexão encerrada pelo Gerenciador.")
                return None
                
            for msg_str in messages:
                print(f" [RECEBIDO] {msg_str}")
                parsed = parse_message(msg_str)
                if parsed:
                    tipo_msg, _, body_parts = parsed
                    if tipo_msg == MSG_ACK:
                        status = body_parts[0] if len(body_parts) > 0 else ""
                        return status
    except Exception as e:
        print(f" [ERRO] Erro recebendo ACK: {e}")
        return None

def run_interactive(client_id):
    sock = get_connection(client_id)
    
    print(f"\n============================================================")
    print(f"   PAEI CLIENTE EXTERNO {client_id}")
    print(f"============================================================")
    
    try:
        while True:
            print("\n--- MENU ---")
            print("1. Requisitar leitura de um sensor (REQ)")
            print("2. Alterar limites de um parâmetro (ALT)")
            print("3. Sair")
            choice = input("Escolha uma opção: ").strip()
            
            if choice == "1":
                target = input("Digite o ID do sensor (ex: TEMP_01, UMID_01, CO2_01): ").strip()
                if target:
                    res = query_sensor(sock, client_id, target)
                    if res:
                        sensor_id, val = res
                        print(f" >>> Sensor: {sensor_id} | Leitura: {val}")
            elif choice == "2":
                param = input("Digite o parâmetro (TEMP, UMID, CO2): ").strip().upper()
                try:
                    val_min = float(input("Digite o valor mínimo: ").strip())
                    val_max = float(input("Digite o valor máximo: ").strip())
                    margem = float(input("Digite a margem de histerese: ").strip())
                except ValueError:
                    print(" >>> [ERRO] Os limites devem ser números válidos.")
                    continue
                    
                status = alter_parameters(sock, client_id, param, val_min, val_max, margem)
                if status:
                    print(f" >>> Resposta do Gerenciador: {status}")
            elif choice == "3":
                print("Saindo...")
                break
            else:
                print("Opção inválida.")
    except KeyboardInterrupt:
        print("\nSaindo...")
    finally:
        sock.close()

def main():
    if len(sys.argv) < 2:
        print("Uso:")
        print("  Interativo: python cliente.py <CLIENT_ID>")
        print("  Req: python cliente.py <CLIENT_ID> req <SENSOR_ID>")
        print("  Alt: python cliente.py <CLIENT_ID> alt <TEMP|UMID|CO2> <MIN> <MAX> <MARGEM>")
        sys.exit(1)
        
    client_id = sys.argv[1]
    
    if len(sys.argv) == 2:
        
        run_interactive(client_id)
        
    elif len(sys.argv) > 2:
        action = sys.argv[2].lower()
        sock = get_connection(client_id)
        
        try:
            if action == "req":
                if len(sys.argv) < 4:
                    print("Uso do REQ: python cliente.py <CLIENT_ID> req <SENSOR_ID>")
                    sys.exit(1)
                target = sys.argv[3]
                res = query_sensor(sock, client_id, target)
                if res:
                    sensor_id, val = res
                    print(f"SUCCESS: {sensor_id} Reading = {val}")
                else:
                    print("FAILED to query sensor.")
                    
            elif action == "alt":
                if len(sys.argv) < 7:
                    print("Uso do ALT: python cliente.py <CLIENT_ID> alt <TEMP|UMID|CO2> <MIN> <MAX> <MARGEM>")
                    sys.exit(1)
                param = sys.argv[3].upper()
                try:
                    val_min = float(sys.argv[4])
                    val_max = float(sys.argv[5])
                    margem = float(sys.argv[6])
                except ValueError:
                    print("Erro: Limites devem ser numeros")
                    sys.exit(1)
                    
                status = alter_parameters(sock, client_id, param, val_min, val_max, margem)
                print(f"STATUS: {status}")
            else:
                print(f"Ação desconhecida: {action}")
        finally:
            sock.close()

if __name__ == "__main__":
    main()
