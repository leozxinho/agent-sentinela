---
name: cv-pipeline-architect
user-invocable: false
description: Projeta e implementa pipelines de visão computacional e inferência no backend (OpenCV, YOLO/Ultralytics, PyTorch, ONNX Runtime) com foco em desacoplamento, performance, memória e processamento assíncrono - modelo isolado em adaptador, pré-processamento eficiente, liberação de buffers, inferência fora da thread HTTP (filas/workers) e saída normalizada em entidades de domínio. Use ao criar ou revisar código de detecção, segmentação, classificação, OCR ou processamento de vídeo/câmeras.
argument-hint: "[feature ou caminho] [--review]"
---

# CV Pipeline Architect

Alvo: $ARGUMENTS. Com `--review`: só auditar o pipeline existente contra as regras, sem alterar código.

## 1. Regras de ouro
1. **Isolamento da inferência**: o modelo fica num adaptador (`infrastructure/inference/yolo_detector.py`) que implementa uma porta do domínio (`DetectorPort`). Trocar YOLO por ONNX, outro modelo ou serviço remoto não muda o caso de uso. Nome do modelo, caminho, device e thresholds vêm de configuração injetada.
2. **Carregar uma vez**: modelo carregado na inicialização do worker/processo (ou lazy com lock), nunca por requisição/frame. Warm-up com uma inferência fake no start.
3. **Pré-processamento eficiente**: resize/normalização vetorizados (`cv2.resize`, `cv2.dnn.blobFromImage`, operações numpy), sem loops Python por pixel. Constantes (média/desvio, tamanho de entrada, letterbox) calculadas fora do loop. Reutilize buffers pré-alocados em loop de vídeo.
4. **Memória e recursos**:
   - PyTorch: `torch.inference_mode()`, `model.eval()`, sem guardar tensores em listas globais; `.cpu()`/`.numpy()` só no fim; `del` de tensores grandes e `torch.cuda.empty_cache()` apenas quando houver pressão comprovada, não a cada frame.
   - OpenCV: `cap.release()` e `VideoWriter.release()` em `finally`/context manager; frames não acumulam sem limite (fila com `maxsize`, descarte do mais antigo).
   - ONNX Runtime: uma `InferenceSession` por processo, `providers` explícitos, `intra_op_num_threads` configurado; I/O binding se GPU.
   - Processos de ffmpeg/subprocess: argumentos em lista (nunca `shell=True` com URL), timeout e encerramento garantido.
5. **Nada pesado na thread HTTP**: inferência de vídeo, lote de imagens ou qualquer coisa acima de ~100 ms vai para fila (Celery, RQ, Dramatiq, RabbitMQ, Redis Streams, BullMQ) ou worker dedicado. A API responde `202` com id do job e rota de status/resultado. Inferência curta e síncrona só com `run_in_executor`/pool limitado, nunca bloqueando o event loop, e com timeout. Use a fila que o projeto já tem; não adicione broker novo sem perguntar.
6. **Contrato de saída padronizado**: logo após a inferência o adaptador converte para entidades de domínio puras, sem tensor/ndarray:
```python
@dataclass(frozen=True)
class BoundingBox:  # coordenadas normalizadas 0.0..1.0, origem no canto superior esquerdo
    x_min: float; y_min: float; x_max: float; y_max: float

@dataclass(frozen=True)
class Deteccao:
    classe: str
    confianca: float  # 0.0..1.0
    caixa: BoundingBox
    mascara_rle: str | None = None  # máscara serializada (RLE/polígono normalizado), nunca array cru
```
   Invariantes validadas na entidade (`0 <= x_min < x_max <= 1`, confiança em 0..1). Coordenadas desfeitas do letterbox antes de normalizar.
7. **Workers robustos**: tarefa idempotente (reentrega não duplica resultado), timeout e `max_retries` com backoff, erro de modelo/frame corrompido registrado sem derrubar o worker, concorrência por worker limitada à memória da GPU/CPU (ex.: `--concurrency=1` por GPU).
8. **Observabilidade**: medir latência de pré-processamento, inferência e pós-processamento separadamente, e FPS/fila em vídeo. Nunca logar frames, imagens ou URLs RTSP com credenciais.

## 2. Estrutura de referência
```
domain/deteccao.py                 # Deteccao, BoundingBox (puro)
application/ports.py               # DetectorPort, FrameSource, ResultadoRepository
application/usecases/analisar.py   # orquestra; não conhece YOLO/cv2
infrastructure/inference/yolo.py   # implementa DetectorPort
infrastructure/video/rtsp.py       # implementa FrameSource (OpenCV/ffmpeg)
infrastructure/queue/tasks.py      # worker Celery/RQ chamando o caso de uso
api/routes/analises.py             # POST -> 202 + job_id; GET status
```
Ajuste aos nomes do projeto; projeto pequeno pode ter só `inference.py` + `tasks.py` + porta, mantendo as regras 1, 5 e 6.

## 3. Implementação
1. Implemente o adaptador contra a porta já definida (não altere a porta para caber no modelo; se precisar, discuta).
2. Escreva o conversor de saída (modelo → `Deteccao`) como função pura testável com saída fixa do modelo.
3. Implemente o worker/tarefa chamando o caso de uso, com composição das dependências no start do worker.
4. Rota HTTP só enfileira e consulta status.

## 4. Verificação
- Teste unitário do conversor com saída sintética (inclui letterbox, caixa na borda, confiança fora de faixa descartada).
- Teste do caso de uso com `DetectorPort` fake.
- Teste de integração do adaptador com modelo minúsculo ou marcado `slow`/`skip` se o peso não estiver disponível (diga isso).
- Inspeção: `rg -n "YOLO\(|InferenceSession\(|torch.load|cv2.VideoCapture\(" ` para garantir que carregamento/captura não ocorre por requisição nem fora dos adaptadores.
- Rota HTTP não chama inferência diretamente (rg nos handlers).

Saída `--review`: tabela `Regra | Status | arquivo:linha | Problema | Correção`.
