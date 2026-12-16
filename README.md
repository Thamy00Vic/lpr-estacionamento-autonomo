# Sistema LPR — Controle de Acesso para Estacionamento Autônomo

Protótipo de Reconhecimento de Placas Veiculares (LPR) desenvolvido para automação de cancelas de entrada e saída, projetado com foco em **baixo consumo de memória e baixa latência** para execução em hardware enxuto.

## Arquitetura do Projeto

O sistema é estruturado em dois serviços desacoplados que se comunicam via HTTP/REST:

1. **Módulo de Visão Computacional (`vision-python/`):**
   - Pré-processamento com **OpenCV** (redimensionamento proporcional para largura padrão de `800px`, conversão para escala de cinza, filtro bilateral e detecção de bordas Canny).
   - Segmentação geométrica por contornos retangulares filtrados pela proporção padrão de placas veiculares (`2.0` a `4.5`).
   - Leitura óptica com **Tesseract OCR** e pós-processamento posicional via Regex (janela deslizante de 7 caracteres) para placas nos padrões Brasil (`AAA0000`) e Mercosul (`AAA0A00`), descartando ruídos de borda e corrigindo ambiguidades visuais (`0/O`, `1/I`, `2/Z`, `5/S`, `8/B`).

2. **API de Controle de Pátio (`api-node/`):**
   - Servidor REST em **Node.js + Express** (`http://localhost:3000`).
   - Valida o formato da placa recebida e gerencia o estado dos veículos no pátio: registra entrada (`201 Created`) na primeira leitura e calcula o tempo de permanência na saída (`200 OK`).

## Estrutura de Pastas

```text
lpr-estacionamento-autonomo/
├── api-node/
│   ├── src/
│   │   └── server.js
│   └── package.json
└── vision-python/
    ├── imagens_teste/
    │   └── carro_teste.jpg
    └── src/
        └── detector_placa.py

#Como Executar Localmente
Pré-requisitos
Node.js (v18+)

Python (3.10+)

Tesseract OCR instalado em C:\Program Files\Tesseract-OCR\tesseract.exe
