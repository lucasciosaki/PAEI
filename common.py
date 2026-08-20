import re

# Protocol Constants
PREFIXO_ID = "PAEI"
VERSAO = "1.0"

# Message Types
MSG_CON = "CON"
MSG_ACK = "ACK"
MSG_DAT = "DAT"
MSG_CMD = "CMD"
MSG_ALT = "ALT"
MSG_REQ = "REQ"
MSG_RES = "RES"

def format_message(tipo_msg, id_emissor, *body_parts):
    """
    Formata a mensagem seguindo a seguinte estrutura:
    PREFIXO_ID|VERSAO|TIPO_MSG|ID_EMISSOR|BODY_PARTS\n
    ID_EMISSOR é preenchido com 10 caracteres, whitespaces completam à direita.
    """
    id_preenchido = f"{id_emissor:<10}"
    if len(id_preenchido) > 10:
        id_preenchido = id_preenchido[:10]
        
    parts = [PREFIXO_ID, VERSAO, tipo_msg, id_preenchido]
    parts.extend(str(part) for part in body_parts)
    
    # Retorna string formatada com \n
    return "|".join(parts) + "\n"

def parse_message(raw_msg_str):
    """
    Divide uma mensagem bruta nas partes semanticas
    Retorna: (tipo_msg, id_emissor, body_parts) ou None .
    """
    
    cleaned = raw_msg_str.strip("\r\n")
    if not cleaned:
        return None
        
    parts = cleaned.split("|")
    if len(parts) < 4:
        # Estrutura inválida
        return None
        
    prefix, versao, tipo_msg, id_emissor = parts[0], parts[1], parts[2], parts[3]
    
    if prefix != PREFIXO_ID:
        # Invalido
        return None
        
    if versao != VERSAO:
        # Versão diferente
        return None

    id_emissor = id_emissor.strip()
    
    body_parts = parts[4:]
    return tipo_msg, id_emissor, body_parts

def receive_messages(sock, buffer):
    """
    Lê de um socket e guarda as mensagens dividas por \\n
    Usa um buffer para guardar os bytes ainda nao processados
    """
    try:
        data = sock.recv(1024)
        if not data:
            return None
        buffer[0] += data
    except Exception:
        return None
        
    messages = []
    while b"\n" in buffer[0]:
        line, buffer[0] = buffer[0].split(b"\n", 1)
        try:
            decoded = line.decode("utf-8")
            messages.append(decoded)
        except UnicodeDecodeError:
            pass 
            
    return messages
