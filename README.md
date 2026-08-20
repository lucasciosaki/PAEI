# PAEI - Protocolo de Aplicação para Estufas Inteligentes

Este repositório contém a implementação prática ddo **Trabalho Prático** da disciplina **SSC0142 - Redes de Computadores** (ICMC-USP).

O grupo escolheu a **Aplicação 01: Estufa Inteligente**.

## Integrantes do Grupo
* **Lucas Mello Ciosaki** - NUSP 14591305
* **Luan Benson Ribeiro** - NUSP 13672085

---

## 1. Ambiente de Execução (SO e Compilador/Interpretador)
Conforme especificado no requisito do trabalho:
* **Sistema Operacional (SO):** Linux 
* **Interpretador/Versão:** Python3 3.10+ (utilizando apenas a biblioteca padrão `socket`, `threading`, `sys`, `time` e `random`). Não há necessidade de instalar dependências de terceiros.

---

## 2. Arquitetura do Sistema e Funcionamento

O ecossistema é baseado em conexões de socket TCP persistentes e descentralizadas que se comunicam através do protocolo de aplicação **PAEI** com o **Gerenciador** (Servidor central).

### Componentes:
1. **Gerenciador (`gerenciador.py`):** Atua como o servidor central. Controla os estados dos atuadores com base nas leituras dos sensores, respondendo a configurações e consultas de clientes externos.
2. **Sensores (`sensor.py`):** Envia dados periódicos (a cada 1 segundo). Para testes, os sensores geram leituras dinâmicas (drift) e aceitam entradas do terminal para forçar valores específicos.
   * **Tipos suportados:** `SENSOR_TEMP` (temperatura), `SENSOR_UMID` (umidade do solo), `SENSOR_CO2` (nível de CO2).
3. **Atuadores (`atuador.py`):** Recebem comandos de ativação/desativação (ON/OFF) do Gerenciador.
   * **Tipos suportados:** `ACT_AQUE` (Aquecedor), `ACT_RESF` (Resfriador), `ACT_IRRIG` (Irrigação), `ACT_CO2` (Injetor de CO2).
4. **Cliente Externo (`cliente.py`):** Utilizado para monitorar as leituras em tempo real (`REQ`) ou reconfigurar os limites operativos (`ALT`).

---

## 3. Protocolo PAEI (Estrutura de Mensagens)

Todas as mensagens começam com o header de tamanho fixo:
`PREFIXO_ID|VERSAO|TIPO_MSG|ID_EMISSOR`

* `PREFIXO_ID`: Sempre `PAEI` (4 bytes)
* `VERSAO`: Sempre `1.0` (3 bytes)
* `TIPO_MSG`: Tipo de mensagem (3 bytes) - `CON`, `ACK`, `DAT`, `CMD`, `ALT`, `REQ`, `RES`
* `ID_EMISSOR`: Identificador do emissor (10 bytes, preenchido com espaços à direita)

O corpo da mensagem segue imediatamente após o Header, separado por pipe (`|`), e termina com `\n`.

---

## 4. Como Executar os Componentes

Cada componente deve ser executado em um terminal separado (processo separado).

### Passo 1: Iniciar o Gerenciador (Servidor)
O gerenciador escuta na porta TCP `5000` por padrão.
```bash
python3 gerenciador.py
```

### Passo 2: Conectar os Atuadores
Abra um terminal para cada atuador que desejar rodar:
```bash
# Conectar o Aquecedor
python3 atuador.py AQU_01 ACT_AQUE

# Conectar o Resfriador
python3 atuador.py RESF_01 ACT_RESF

# Conectar o Sistema de Irrigação
python3 atuador.py IRRIG_01 ACT_IRRIG

# Conectar o Injetor de CO2
python3 atuador.py CO2_01 ACT_CO2
```

### Passo 3: Conectar os Sensores
Abra um terminal para cada sensor:
```bash
# Conectar Sensor de Temperatura (Iniciando em 25.0 °C)
python3 sensor.py TEMP_01 SENSOR_TEMP 25.0

# Conectar Sensor de Umidade do Solo (Iniciando em 60.0 %)
python3 sensor.py UMID_01 SENSOR_UMID 60.0

# Conectar Sensor de CO2 (Iniciando em 450.0 ppm)
python3 sensor.py CO2_01 SENSOR_CO2 450.0
```

### Passo 4: Conectar o Cliente de Monitoramento
O cliente possui dois modos de execução:

#### Modo Interativo (Menu):
```bash
python3 cliente.py CLI_01
```

#### Modo Unico (One-off):
* Para requisitar uma leitura:
  ```bash
  python3 cliente.py CLI_01 req TEMP_01
  ```
* Para reconfigurar limites de temperatura (`min`, `max`, `margem` de histerese):
  ```bash
  python3 cliente.py CLI_01 alt TEMP 22.0 27.0 1.5
  ```

---

## 5. Simulação e Teste da Histerese

Você pode alterar os limites operacionais através do cliente e injetar leituras manuais no sensor correspondente para ver a histerese em ação.

### Exemplo: Teste de Temperatura
1. **Limites de Temperatura Padrão:** `min: 20.0 °C`, `max: 30.0 °C`, `margem: 2.0 °C`.
2. Vá no terminal do **Sensor de Temperatura (`TEMP_01`)**. Ele estará enviando valores em torno de `25.0 °C`.
3. Digite `18.0` no terminal do sensor e pressione **Enter** para simular uma queda brusca de temperatura.
   * O **Gerenciador** calculará a média (18.0 °C) que está abaixo do mínimo (20.0 °C).
   * O **Gerenciador** enviará o comando `CMD|GERENC|1` para o atuador **`AQU_01`** ligá-lo.
   * O terminal do atuador **`AQU_01`** exibirá: `[MUDANÇA ESTADO] Atuador AQU_01 no estado ON (1)`.
4. Digite `21.0` no terminal do sensor.
   * A temperatura subiu acima do mínimo (20.0 °C), mas devido à **margem de histerese (2.0 °C)**, o aquecedor permanece ativo até que a temperatura atinja `min + margem = 22.0 °C`. O aquecedor continua ligado.
5. Digite `22.5` no terminal do sensor.
   * A temperatura agora superou `22.0 °C`.
   * O **Gerenciador** detecta e envia `CMD|GERENC|0` para desligar o **`AQU_01`**.
   * O terminal do **`AQU_01`** exibirá: `[MUDANÇA ESTADO] Atuador AQU_01 no estado OFF (0)`.

---

