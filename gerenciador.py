import socket
import threading
import sys
import time
from common import (
    MSG_CON, MSG_ACK, MSG_DAT, MSG_CMD, MSG_ALT, MSG_REQ, MSG_RES,
    format_message, parse_message, receive_messages
)

# Configuração Host e Porta (localhost:5000)
HOST = "127.0.0.1"
PORT = 5000

# Mutex pra proteção de shared state
state_lock = threading.Lock()

# Configs Globais / Intervalos seguros para parâmetros

# TEMP, UMID, CO2
ranges = {
    "TEMP": {"min": 20.0, "max": 30.0, "margem": 2.0},
    "UMID": {"min": 50.0, "max": 80.0, "margem": 5.0}, 
    "CO2":  {"min": 400.0, "max": 1000.0, "margem": 50.0} 
}

# Dicionário com dispositivos conectados

# formato: { id_emissor: { "socket": socket_obj, "type": tipo_dispositivo, "last_reading": float, "last_time": float } }
sensors = {}
# formato: { id_emissor: { "socket": socket_obj, "type": tipo_dispositivo, "state": int (0 or 1) } }
actuators = {}

def get_average_reading(sensor_type):
    """
    Calcula a média aritmética de todos os sensores de determinado tipo
    """
    total = 0.0
    count = 0
    now = time.time()
    for s_id, info in list(sensors.items()):
        # Considera apenas os sensores que enviaram uma leitura nos ultimos 5 segundos

        if info["type"] == sensor_type and info["last_reading"] is not None:
            if now - info["last_time"] < 5.0:
                total += info["last_reading"]
                count += 1
    return total / count if count > 0 else None

def send_command_to_actuators(actuator_type, state):
    """
    Envia uma mensagem CMD para todos os atuadores de um tipo especifico
    se o estado dele for diferente do desejado
    """
    for act_id, info in list(actuators.items()):
        if info["type"] == actuator_type:
            if info["state"] != state:
                msg = format_message(MSG_CMD, "GERENC", state)
                try:
                    info["socket"].sendall(msg.encode("utf-8"))
                    info["state"] = state
                    print(f" [ENVIADO para {act_id}] {msg.strip()}")
                except Exception as e:
                    print(f" [ERRO] Falha ao enviar CMD para {act_id}: {e}")

def run_control_logic():
    """
    Avalia médias e aplica a logica de controle de histerese nos atuadores
    """
    # Controle de temperatura
    temp_avg = get_average_reading("SENSOR_TEMP")
    if temp_avg is not None:
        limits = ranges["TEMP"]
        
        # Descobrindo o estado atual dos Aquecedores e Resfriadores
        
        current_aqu = 0
        for act in actuators.values():
            if act["type"] == "ACT_AQUE":
                current_aqu = act["state"]
                break
                
        current_res = 0
        for act in actuators.values():
            if act["type"] == "ACT_RESF":
                current_res = act["state"]
                break
    
        desired_aqu = current_aqu
        desired_res = current_res

        # Logica de Controle de Histerese de Temperatura
        # Aquecedor: Liga se temp < min. Fica ligado até temp >= min + margem
        
        if temp_avg < limits["min"]:
            desired_aqu = 1
            desired_res = 0
        elif current_aqu == 1 and temp_avg >= (limits["min"] + limits["margem"]):
            desired_aqu = 0

        # Resfriador: Liga se temp > max. Fica ligado até temp <= max - margem
        if temp_avg > limits["max"]:
            desired_res = 1
            desired_aqu = 0 
        elif current_res == 1 and temp_avg <= (limits["max"] - limits["margem"]):
            desired_res = 0

    
        send_command_to_actuators("ACT_AQUE", desired_aqu)
        send_command_to_actuators("ACT_RESF", desired_res)
        
        print(f" [CONTROLE] TEMP MEDIA: {temp_avg:.2f}°C (Limites: {limits['min']} - {limits['max']} + {limits['margem']}) -> AQU={desired_aqu}, RESF={desired_res}")

    # Controle da umidade do solo
    umid_avg = get_average_reading("SENSOR_UMID")
    if umid_avg is not None:
        limits = ranges["UMID"]
        
        current_irrig = 0
        for act in actuators.values():
            if act["type"] == "ACT_IRRIG":
                current_irrig = act["state"]
                break
                
        desired_irrig = current_irrig
        
        # Irrigador: Liga se umid < min. Fica ligado até umid >= min + margem
    
        if umid_avg < limits["min"]:
            desired_irrig = 1
        elif current_irrig == 1 and umid_avg >= (limits["min"] + limits["margem"]):
            desired_irrig = 0
            
        send_command_to_actuators("ACT_IRRIG", desired_irrig)
        print(f" [CONTROLE] UMID MEDIA: {umid_avg:.2f}% (Limite minimo: {limits['min']} + {limits['margem']}) -> IRRIG={desired_irrig}")

    # Nivel de CO2
    co2_avg = get_average_reading("SENSOR_CO2")
    if co2_avg is not None:
        limits = ranges["CO2"]
        
        current_co2 = 0
        for act in actuators.values():
            if act["type"] == "ACT_CO2":
                current_co2 = act["state"]
                break
                
        desired_co2 = current_co2
        
        # Injetor de CO2: Liga se CO2 < min. Fica ligado até CO2 >= min + margem
        
        if co2_avg < limits["min"]:
            desired_co2 = 1
        elif current_co2 == 1 and co2_avg >= (limits["min"] + limits["margem"]):
            desired_co2 = 0
            
        send_command_to_actuators("ACT_CO2", desired_co2)
        print(f" [CONTROLE] CO2 MEDIA: {co2_avg:.2f}ppm (Limite minimo: {limits['min']} + {limits['margem']}) -> CO2={desired_co2}")

def client_handler(conn, addr):
    """
    Thread para lidar com as mensagens de um socket conectado de um cliente
    """
    print(f" [CON] Nova conexão estabelecida de {addr[0]}:{addr[1]}")
    buffer = [bytearray()]
    client_id = None
    client_type = None # SENSOR, ACTUATOR, CLIENT
    
    try:
        while True:
            messages = receive_messages(conn, buffer)
            if messages is None:
                break
                
            for msg_str in messages:
                print(f" [RECEB de {addr[0]}:{addr[1]}] {msg_str}")
                parsed = parse_message(msg_str)
                if parsed is None:
                    print(f" [ERRO] Mensagem recebida mal formatada: {msg_str}")
                    continue
                    
                tipo_msg, id_emissor, body_parts = parsed
                
                if tipo_msg == MSG_CON:
                    # Conexão e Identificaçao
                   
                    if len(body_parts) < 1:
                        print(" [ERRO] Mensagem CON sem tipo do dispositivo.")
                        continue
                    
                    device_type = body_parts[0]
                    client_id = id_emissor
                    
                    with state_lock:
                        if device_type.startswith("SENSOR_"):
                            client_type = "SENSOR"
                            sensors[client_id] = {
                                "socket": conn,
                                "type": device_type,
                                "last_reading": None,
                                "last_time": 0.0
                            }
                            print(f" [REG] Sensor {client_id} do tipo {device_type} registrado.")
                        elif device_type.startswith("ACT_"):
                            client_type = "ACTUATOR"
                            # Inicializa atuador com estado 0 (Desligado)
                            
                            actuators[client_id] = {
                                "socket": conn,
                                "type": device_type,
                                "state": 0
                            }
                            print(f" [REG] Atuador {client_id} do tipo {device_type} registrado.")
                        else:
                            client_type = "CLIENT"
                            print(f" [REG] Cliente externo {client_id} registrado.")
                            
                    # Responde com ACK SUCCESS
                    ack_msg = format_message(MSG_ACK, "GERENC", "SUCCESS")
                    conn.sendall(ack_msg.encode("utf-8"))
                    print(f" [Enviado para {client_id}] {ack_msg.strip()}")
                    
                elif tipo_msg == MSG_DAT:
                    # Dados do Sensor
                    if client_type != "SENSOR" or client_id is None:
                        print(f" [ERRO] Recebido DAT de cliente não autorizado ou não um sensor.")
                        continue
                        
                    if len(body_parts) < 1:
                        print(" [ERRO] Mensagem DAT faltando valor de leitura.")
                        continue
                        
                    try:
                        reading_val = float(body_parts[0])
                        with state_lock:
                            if client_id in sensors:
                                sensors[client_id]["last_reading"] = reading_val
                                sensors[client_id]["last_time"] = time.time()
                               
                                # Executa logica de controle dos atuadores
                                run_control_logic()
                    except ValueError:
                        print(f" [ERRO] Valor de leitura invalido do DAT: {body_parts[0]}")
                        
                elif tipo_msg == MSG_ALT:
                    # Request de alteração de parametro pelo cliente externo
                    
                    if len(body_parts) < 4:
                        print(" [ERRO] Mensagem ALT faltando parâmetros.")
                        ack_msg = format_message(MSG_ACK, "GERENC", "INVALID_VALUE")
                        conn.sendall(ack_msg.encode("utf-8"))
                        continue
                        
                    param = body_parts[0]
                    try:
                        val_min = float(body_parts[1])
                        val_max = float(body_parts[2])
                        margem = float(body_parts[3])
                    except ValueError:
                        ack_msg = format_message(MSG_ACK, "GERENC", "INVALID_VALUE")
                        conn.sendall(ack_msg.encode("utf-8"))
                        print(f" [Enviado para {id_emissor}] {ack_msg.strip()}")
                        continue
                        
                    with state_lock:
                        if param not in ranges:
                            ack_msg = format_message(MSG_ACK, "GERENC", "INVALID_PARAMETER")
                            conn.sendall(ack_msg.encode("utf-8"))
                            print(f" [Enviado para {id_emissor}] {ack_msg.strip()} (Parametro {param} nao encontrado)")
                        elif val_min >= val_max or margem <= 0:
                            ack_msg = format_message(MSG_ACK, "GERENC", "INVALID_VALUE")
                            conn.sendall(ack_msg.encode("utf-8"))
                            print(f" [Enviado para {id_emissor}] {ack_msg.strip()} (Falha na validação: min={val_min}, max={val_max}, margem={margem})")
                        else:
                            ranges[param] = {"min": val_min, "max": val_max, "margem": margem}
                            ack_msg = format_message(MSG_ACK, "GERENC", "SUCCESS")
                            conn.sendall(ack_msg.encode("utf-8"))
                            print(f" [Enviado para {id_emissor}] {ack_msg.strip()} (Atualizado {param}: Min={val_min}, Max={val_max}, Margem={margem})")
                           
                            # Executa logica de controle dos atuadores
                            run_control_logic()
                            
                elif tipo_msg == MSG_REQ:
                    # Requisição de dados pelo cliente externo
                   
                    if len(body_parts) < 1:
                        print(" [ERRO] Mensagem REQ faltando target sensor ID.")
                        continue
                        
                    target_sensor = body_parts[0]
                    reading_to_send = "N/A"
                    
                    with state_lock:
                        if target_sensor in sensors:
                            last_val = sensors[target_sensor]["last_reading"]
                            if last_val is not None:
                                reading_to_send = f"{last_val:.2f}"
                                
                    res_msg = format_message(MSG_RES, "GERENC", target_sensor, reading_to_send)
                    conn.sendall(res_msg.encode("utf-8"))
                    print(f" [Enviado para {id_emissor}] {res_msg.strip()}")
                    
                else:
                    print(f" [AVISO] Gerenciador recebeu mensagem invalida: {tipo_msg}")
                    
    except Exception as e:
        print(f" [ERRO] Exception na thread do client_handler {addr}: {e}")
    finally:
        
        conn.close()
        with state_lock:
            if client_id:
                if client_type == "SENSOR" and client_id in sensors:
                    del sensors[client_id]
                    print(f" [DISCONN] Sensor {client_id} desconectado.")
                elif client_type == "ACTUATOR" and client_id in actuators:
                    del actuators[client_id]
                    print(f" [DISCONN] Atuador {client_id} desconectado.")
                else:
                    print(f" [DISCONN] Cliente externo {client_id} desconectado.")
            else:
                print(f" [DISCONN] Conexão de {addr[0]}:{addr[1]} fechada antes de identificação")

def start_server():
    server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    
    try:
        server_sock.bind((HOST, PORT))
        server_sock.listen()
        print(f"============================================================")
        print(f"   PAEI GERENCIADOR INICIANDO")
        print(f"   Ouvindo em TCP {HOST}:{PORT}")
        print(f"============================================================")
    except Exception as e:
        print(f" Falha ao anexar socket do server em {HOST}:{PORT}: {e}")
        sys.exit(1)
        
    try:
        while True:
            conn, addr = server_sock.accept()
            t = threading.Thread(target=client_handler, args=(conn, addr), daemon=True)
            t.start()
    except KeyboardInterrupt:
        print("\n Desligando server..,")
    finally:
        server_sock.close()

if __name__ == "__main__":
    start_server()
